#include "Weapons/SPWeaponComponent.h"

#include "AI/SPBotController.h"
#include "Core/SPBodyAnim.h"
#include "Core/SPCharacter.h"
#include "Core/SPCollision.h"
#include "Core/SPGameState.h"
#include "Core/SPSettings.h"
#include "Data/SPDataAssets.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Weapons/SPTracer.h"

namespace
{
	constexpr float Range = 30000.f;
}

USPWeaponComponent::USPWeaponComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void USPWeaponComponent::BeginPlay()
{
	Super::BeginPlay();
	Holder = Cast<ASPCharacter>(GetOwner());
}

void USPWeaponComponent::GiveWeapons(USPWeaponData* Primary, USPWeaponData* Secondary)
{
	Holder = CastChecked<ASPCharacter>(GetOwner());
	USPWeaponData* Given[] = { Primary, Secondary };
	for (int32 Index = 0; Index < 2; ++Index)
	{
		Slots[Index].Data = Given[Index];
		Slots[Index].Magazine = Given[Index] ? Given[Index]->MagazineSize : 0;
		Slots[Index].Reserve = Given[Index] ? Given[Index]->ReserveAmmo : 0;
	}
	Current = Primary ? 0 : 1;
	OnWeaponChanged.Broadcast();
}

void USPWeaponComponent::Stop()
{
	bTrigger = false;
	bAiming = false;
	CancelReload();
}

void USPWeaponComponent::SetTrigger(bool bPulled)
{
	bTrigger = bPulled;
	bFiredThisPull = false;
}

void USPWeaponComponent::SetAiming(bool bAim)
{
	bAiming = bAim;
}

float USPWeaponComponent::GetSpread() const
{
	const USPWeaponData* Data = GetData();
	if (!Data)
	{
		return 0.f;
	}
	const float Base = FMath::Lerp(Data->Handling.HipSpread, Data->Handling.AimSpread, AimAlpha);
	const float Speed = GetOwner()->GetVelocity().Size2D();
	return Base * FMath::GetMappedRangeValueClamped(FVector2f(100.f, 600.f), FVector2f(1.f, 1.6f), Speed);
}

void USPWeaponComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction)
{
	Super::TickComponent(DeltaTime, TickType, TickFunction);

	const USPWeaponData* Data = GetData();
	if (!Data || !Holder || !Holder->IsAlive())
	{
		return;
	}

	AimAlpha = FMath::FInterpConstantTo(AimAlpha, IsAiming() ? 1.f : 0.f, DeltaTime, 1.f / FMath::Max(Data->Handling.AimTime, 0.01f));

	if (bReloading && GetWorld()->GetTimeSeconds() >= ReloadDoneTime)
	{
		FinishReload();
	}
	if (bTrigger)
	{
		TryFire();
	}
	RecoverRecoil(DeltaTime);
}

// ------------------------------------------------------------------ firing

void USPWeaponComponent::TryFire()
{
	const USPWeaponData* Data = GetData();
	const double Now = GetWorld()->GetTimeSeconds();
	const ASPGameState* Match = GetWorld()->GetGameState<ASPGameState>();
	if (!Data || Now < NextShotTime || (Match && !Match->IsFighting()))
	{
		return;
	}
	if (Data->FireMode != ESPFireMode::FullAuto && bFiredThisPull)
	{
		return;
	}
	if (IsMagazineEmpty())
	{
		if (!bFiredThisPull)
		{
			UGameplayStatics::PlaySoundAtLocation(this, Data->EmptySound.LoadSynchronous(), Holder->GetActorLocation());
			bFiredThisPull = true;
		}
		Reload();
		return;
	}
	if (bReloading)
	{
		if (Data->ReloadStyle != ESPReloadStyle::ShellByShell)
		{
			return;
		}
		CancelReload();                 // shells already loaded are kept
	}

	bFiredThisPull = true;
	NextShotTime = Now + 60.0 / Data->RoundsPerMinute;

	FVector Start, Target;
	Holder->GetAim(Start, Target);
	const float Spread = GetSpread();
	if (!Holder->HasAuthority())
	{
		--Slots[Current].Magazine;      // shown at once, the server's count follows
	}
	ServerFire(Start, (Target - Start).GetSafeNormal(), Spread);
	AddRecoil(*Data);
}

void USPWeaponComponent::ServerFire_Implementation(FVector_NetQuantize Start, FVector_NetQuantizeNormal Direction, float Spread)
{
	const USPWeaponData* Data = GetData();
	if (!Data || !Holder || !Holder->IsAlive() || Slots[Current].Magazine <= 0)
	{
		return;
	}
	// The client says where it stood. Accept that only if it is close to where the server has it.
	if (FVector::DistSquared(Start, Holder->GetPawnViewLocation()) > FMath::Square(200.f))
	{
		return;
	}
	--Slots[Current].Magazine;
	Holder->EndSpawnProtection();

	FCollisionQueryParams Params(SCENE_QUERY_STAT(SPShot), false, Holder);
	Params.bReturnPhysicalMaterial = true;
	const float Cone = FMath::DegreesToRadians(FMath::Clamp(Spread, Data->Handling.AimSpread, Data->Handling.HipSpread * 1.6f));

	struct FTotal { float Damage = 0.f; bool bHead = false; };
	TMap<ASPCharacter*, FTotal> Victims;
	TArray<FVector_NetQuantize> Ends;
	for (int32 Pellet = 0; Pellet < Data->Damage.PelletsPerShot; ++Pellet)
	{
		const FVector End = Start + FMath::VRandCone(Direction, Cone) * Range;
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_SPWeapon, Params))
		{
			Ends.Add(End);
			continue;
		}
		Ends.Add(Hit.ImpactPoint);
		if (ASPCharacter* Victim = Cast<ASPCharacter>(Hit.GetActor()))
		{
			const bool bHead = Victim->IsHeadHit(Hit);
			FTotal& Total = Victims.FindOrAdd(Victim);
			Total.Damage += Data->Damage.DamageAtDistance(Hit.Distance) * (bHead ? Data->Damage.HeadshotMultiplier : 1.f);
			Total.bHead |= bHead;
		}
	}
	MulticastShot(Ends);

	for (const TPair<ASPCharacter*, FTotal>& Entry : Victims)
	{
		Entry.Key->ReceiveShot(Entry.Value.Damage, Holder->GetController(), Data, Entry.Value.bHead, Direction);
	}

	for (TActorIterator<ASPBotController> Bot(GetWorld()); Bot; ++Bot)
	{
		Bot->HearShot(Holder, Data->NoiseRadius);
	}
}

void USPWeaponComponent::MulticastShot_Implementation(const TArray<FVector_NetQuantize>& Ends)
{
	const USPWeaponData* Data = GetData();
	if (!Data || !Holder || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (USPBodyAnim* Anim = Holder->GetBodyAnim())
	{
		Anim->PlayFire();
	}
	const FTransform Muzzle = Holder->GetMuzzle();
	UGameplayStatics::PlaySoundAtLocation(this, Data->FireSound.LoadSynchronous(), Muzzle.GetLocation(),
		1.f, FMath::FRandRange(0.96f, 1.04f));
	if (UNiagaraSystem* Flash = Data->MuzzleFX.LoadSynchronous())
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, Flash, Muzzle.GetLocation(), Muzzle.Rotator());
	}
	UNiagaraSystem* Impact = GetDefault<USPSettings>()->ImpactFX.LoadSynchronous();
	for (const FVector_NetQuantize& End : Ends)
	{
		ASPTracer::Spawn(GetWorld(), Muzzle.GetLocation(), End);
		if (Impact)
		{
			const FVector Back = (Muzzle.GetLocation() - End).GetSafeNormal();
			UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, Impact, End, Back.Rotation());
		}
	}
}

// ------------------------------------------------------------------ recoil

void USPWeaponComponent::AddRecoil(const USPWeaponData& Data)
{
	AController* Controller = Holder->GetController();
	if (!Controller || !Holder->IsPlayerControlled())
	{
		return;                         // bots have their own aim error
	}
	const float Climb = Data.Handling.RecoilPitch * FMath::Lerp(1.f, 0.75f, AimAlpha);
	FRotator View = Controller->GetControlRotation();
	View.Pitch += Climb;
	View.Yaw += FMath::FRandRange(-Data.Handling.RecoilYaw, Data.Handling.RecoilYaw);
	Controller->SetControlRotation(View);
	ClimbToRecover += Climb;
}

void USPWeaponComponent::RecoverRecoil(float DeltaTime)
{
	AController* Controller = Holder->GetController();
	const USPWeaponData* Data = GetData();
	if (ClimbToRecover <= 0.f || !Controller || GetWorld()->GetTimeSeconds() < NextShotTime)
	{
		return;
	}
	const float Step = FMath::Min(ClimbToRecover, Data->Handling.RecoilRecovery * DeltaTime);
	FRotator View = Controller->GetControlRotation();
	View.Pitch -= Step;
	Controller->SetControlRotation(View);
	ClimbToRecover -= Step;
}

// ------------------------------------------------------------------ reload and switch

void USPWeaponComponent::Reload()
{
	const FSPWeaponSlot& Slot = Slots[Current];
	if (!Slot.Data || bReloading || Slot.Reserve <= 0 || Slot.Magazine >= Slot.Data->MagazineSize)
	{
		return;
	}
	bReloading = true;
	ReloadDoneTime = GetWorld()->GetTimeSeconds() + Slot.Data->ReloadTime;
	UGameplayStatics::PlaySoundAtLocation(this, GetDefault<USPSettings>()->ReloadSound.LoadSynchronous(), Holder->GetActorLocation());
}

float USPWeaponComponent::GetReloadProgress() const
{
	const USPWeaponData* Data = GetData();
	const double Left = ReloadDoneTime - GetWorld()->GetTimeSeconds();
	return bReloading && Data ? FMath::Clamp(1.f - static_cast<float>(Left) / FMath::Max(Data->ReloadTime, 0.01f), 0.f, 1.f) : 1.f;
}

void USPWeaponComponent::FinishReload()
{
	FSPWeaponSlot& Slot = Slots[Current];
	bReloading = false;
	const bool bSingle = Slot.Data->ReloadStyle == ESPReloadStyle::ShellByShell;
	const int32 Wanted = bSingle ? 1 : Slot.Data->MagazineSize - Slot.Magazine;
	const int32 Moved = FMath::Min(Wanted, Slot.Reserve);
	Slot.Magazine += Moved;
	Slot.Reserve -= Moved;
	if (bSingle)
	{
		Reload();                       // next shell, stops by itself when full
	}
}

void USPWeaponComponent::CancelReload()
{
	bReloading = false;
}

void USPWeaponComponent::SwitchTo(int32 Slot)
{
	if (Slot < 0 || Slot > 1 || Slot == Current || !Slots[Slot].Data)
	{
		return;
	}
	CancelReload();
	bAiming = false;
	AimAlpha = 0.f;
	ClimbToRecover = 0.f;
	Current = Slot;
	bFiredThisPull = true;              // a held trigger does not carry over to a semi-automatic
	NextShotTime = GetWorld()->GetTimeSeconds() + SwitchTime;
	if (!GetOwner()->HasAuthority())
	{
		ServerSwitch(Slot);
	}
	OnWeaponChanged.Broadcast();
}

void USPWeaponComponent::ServerSwitch_Implementation(int32 Slot)
{
	SwitchTo(Slot);
}

void USPWeaponComponent::OnRep_Current()
{
	OnWeaponChanged.Broadcast();
}

void USPWeaponComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(USPWeaponComponent, Slots);
	DOREPLIFETIME_CONDITION(USPWeaponComponent, Current, COND_SkipOwner);
}

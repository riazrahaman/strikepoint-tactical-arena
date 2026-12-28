#include "Core/SPCharacter.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/SPBodyAnim.h"
#include "Core/SPCollision.h"
#include "Core/SPGameMode.h"
#include "Core/SPPlayerController.h"
#include "Core/SPPlayerState.h"
#include "Core/SPSettings.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Weapons/SPWeaponComponent.h"

namespace
{
	constexpr float WalkSpeed = 450.f;
	constexpr float SprintSpeed = 650.f;
	constexpr float AimSpeed = 280.f;
	constexpr float AimRange = 30000.f;

	// Camera behind the right shoulder. Heights are above the feet.
	constexpr float HipFOV = 85.f;
	constexpr float HipDistance = 280.f;
	constexpr float AimDistance = 130.f;
	constexpr float StandingCameraHeight = 160.f;
	constexpr float CrouchedCameraHeight = 115.f;
	const FVector HipShoulder(0.f, 60.f, 15.f);
	const FVector AimShoulder(0.f, 50.f, 8.f);
}

ASPCharacter::ASPCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	AIControllerClass = nullptr;
	bUseControllerRotationYaw = true;

	GetCapsuleComponent()->InitCapsuleSize(35.f, 90.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_SPWeapon, ECR_Block);

	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	BaseEyeHeight = 70.f;

	Boom = CreateDefaultSubobject<USpringArmComponent>(TEXT("Boom"));
	Boom->SetupAttachment(GetCapsuleComponent());
	Boom->SetRelativeLocation(FVector(0, 0, 70));
	Boom->TargetArmLength = HipDistance;
	Boom->SocketOffset = HipShoulder;
	Boom->bUsePawnControlRotation = true;

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Boom, USpringArmComponent::SocketName);
	Camera->SetFieldOfView(HipFOV);

	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -90), FRotator(0, -90, 0));
	GetMesh()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);

	BodyWeapon = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyWeapon"));
	BodyWeapon->SetupAttachment(GetMesh());
	BodyWeapon->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Weapons = CreateDefaultSubobject<USPWeaponComponent>(TEXT("Weapons"));

	UCharacterMovementComponent* Movement = GetCharacterMovement();
	Movement->MaxWalkSpeed = WalkSpeed;
	Movement->MaxWalkSpeedCrouched = 240.f;
	Movement->JumpZVelocity = 480.f;
	Movement->AirControl = 0.35f;
	Movement->BrakingDecelerationWalking = 2400.f;
	Movement->MaxAcceleration = 3000.f;
	Movement->GetNavAgentPropertiesRef().bCanCrouch = true;
	Movement->SetCrouchedHalfHeight(60.f);
	CrouchedEyeHeight = 45.f;
}

void ASPCharacter::BeginPlay()
{
	Super::BeginPlay();
	Weapons->OnWeaponChanged.AddUObject(this, &ASPCharacter::ShowWeapon);
}

void ASPCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	Equip();
}

void ASPCharacter::OnRep_PlayerState()
{
	Super::OnRep_PlayerState();
	Equip();
}

void ASPCharacter::Equip()
{
	const ASPPlayerState* State = GetPlayerState<ASPPlayerState>();
	if (!State || bEquipped)
	{
		return;
	}
	bEquipped = true;

	const USPSettings* Settings = GetDefault<USPSettings>();
	USkeletalMesh* Body = State->Operator ? State->Operator->BodyMesh.LoadSynchronous() : nullptr;
	if (!Body)
	{
		Body = Settings->FallbackBody.LoadSynchronous();
	}
	GetMesh()->SetSkeletalMeshAsset(Body);
	GetMesh()->SetAnimInstanceClass(USPBodyAnim::StaticClass());
	if (State->Operator && State->Operator->Skins.IsValidIndex(State->Skin))
	{
		for (const TPair<FName, TSoftObjectPtr<UMaterialInterface>>& Part : State->Operator->Skins[State->Skin].Materials)
		{
			const int32 Slot = GetMesh()->GetMaterialIndex(Part.Key);
			if (UMaterialInterface* Material = Slot == INDEX_NONE ? nullptr : Part.Value.LoadSynchronous())
			{
				GetMesh()->SetMaterial(Slot, Material);
			}
		}
	}

	// With a physics body, shots test the limbs. Without one, they test the capsule.
	if (Body && Body->GetPhysicsAsset())
	{
		GetMesh()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		GetMesh()->SetCollisionResponseToChannel(ECC_SPWeapon, ECR_Block);
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_SPWeapon, ECR_Ignore);
	}
	BodyWeapon->AttachToComponent(GetMesh(), FAttachmentTransformRules::SnapToTargetNotIncludingScale, Settings->HandSocket);
	BodyWeapon->SetRelativeTransform(Settings->HandGrip);

	if (HasAuthority())
	{
		const ASPGameMode* GameMode = GetWorld()->GetAuthGameMode<ASPGameMode>();
		ProtectedUntil = GetWorld()->GetTimeSeconds() + (GameMode ? GameMode->GetRules().SpawnProtection : 0.f);
		Weapons->GiveWeapons(State->Primary, State->Secondary);
	}
	ShowWeapon();
}

void ASPCharacter::ShowWeapon()
{
	const USPWeaponData* Data = Weapons->GetData();
	USkeletalMesh* WeaponMesh = Data ? Data->Mesh.LoadSynchronous() : nullptr;
	BodyWeapon->SetSkeletalMeshAsset(WeaponMesh);
	if (USPBodyAnim* Anim = GetBodyAnim())
	{
		Anim->PlaySwap(USPWeaponComponent::SwitchTime);
	}
}

FTransform ASPCharacter::GetMuzzle() const
{
	if (BodyWeapon->GetSkeletalMeshAsset() && BodyWeapon->GetBoneIndex(TEXT("Muzzle")) != INDEX_NONE)
	{
		return BodyWeapon->GetSocketTransform(TEXT("Muzzle"));
	}
	return FTransform(GetBaseAimRotation(), GetPawnViewLocation() + GetBaseAimRotation().Vector() * 60.f);
}

// ------------------------------------------------------------------ movement and view

bool ASPCharacter::IsSprinting() const
{
	return bWantsSprint && !Weapons->IsAiming() && !IsCrouched()
		&& FVector::DotProduct(GetVelocity().GetSafeNormal2D(), GetActorForwardVector()) > 0.5f;
}

void ASPCharacter::SetSprinting(bool bSprint)
{
	bWantsSprint = bSprint;
	if (!HasAuthority())
	{
		ServerSetSprinting(bSprint);
	}
}

void ASPCharacter::ServerSetSprinting_Implementation(bool bSprint)
{
	bWantsSprint = bSprint;
}

void ASPCharacter::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!IsAlive())
	{
		return;
	}
	GetCharacterMovement()->MaxWalkSpeed = Weapons->IsAiming() ? AimSpeed : IsSprinting() ? SprintSpeed : WalkSpeed;
	UpdateFootsteps(DeltaTime);

	if (IsLocallyControlled() && IsPlayerControlled())
	{
		UpdateCamera(DeltaTime);
	}
}

void ASPCharacter::UpdateCamera(float DeltaTime)
{
	CameraHeight = FMath::FInterpTo(CameraHeight, IsCrouched() ? CrouchedCameraHeight : StandingCameraHeight, DeltaTime, 10.f);
	Boom->SetRelativeLocation(FVector(0, 0, CameraHeight - GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()));

	const USPWeaponData* Data = Weapons->GetData();
	const float Aim = FMath::SmoothStep(0.f, 1.f, Weapons->GetAimAlpha());
	Boom->TargetArmLength = FMath::Lerp(HipDistance, AimDistance, Aim);
	Boom->SocketOffset = FMath::Lerp(HipShoulder, AimShoulder, Aim);
	Camera->SetFieldOfView(FMath::Lerp(HipFOV, Data ? Data->Handling.AimFOV : HipFOV, Aim));

	// With a wall at the back the camera ends up inside the head
	const bool bTooClose = FVector::Dist(Camera->GetComponentLocation(), GetPawnViewLocation()) < 70.f;
	GetMesh()->SetOwnerNoSee(bTooClose);
	BodyWeapon->SetOwnerNoSee(bTooClose);
}

void ASPCharacter::GetAim(FVector& Eyes, FVector& Target) const
{
	FRotator View;
	GetActorEyesViewPoint(Eyes, View);
	const APlayerController* Player = GetController<APlayerController>();
	if (!Player)
	{
		Target = Eyes + View.Vector() * AimRange;
		return;
	}
	FVector From;
	Player->GetPlayerViewPoint(From, View);
	const FVector Forward = View.Vector();
	From += Forward * FMath::Max(0.f, (Eyes - From) | Forward);        // skip what stands between camera and body
	Target = From + Forward * AimRange;
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(SPAim), false, this);
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, Target, ECC_SPWeapon, Params) && ((Hit.ImpactPoint - Eyes) | Forward) > 50.f)
	{
		Target = Hit.ImpactPoint;
	}
}

bool ASPCharacter::IsAimBlocked(FVector& Obstacle) const
{
	FVector Eyes, Target;
	GetAim(Eyes, Target);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(SPAim), false, this);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Target, ECC_SPWeapon, Params) || FVector::Dist(Hit.ImpactPoint, Target) < 40.f)
	{
		return false;
	}
	Obstacle = Hit.ImpactPoint;
	return true;
}

USPBodyAnim* ASPCharacter::GetBodyAnim() const
{
	return Cast<USPBodyAnim>(GetMesh()->GetAnimInstance());
}

void ASPCharacter::UpdateFootsteps(float DeltaTime)
{
	if (!GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}
	StepDistance += GetVelocity().Size2D() * DeltaTime;
	const float Stride = IsSprinting() ? 210.f : 165.f;
	if (StepDistance >= Stride)
	{
		StepDistance = 0.f;
		const float Volume = IsCrouched() ? 0.2f : IsSprinting() ? 0.9f : 0.55f;
		const UGameInstance* Game = GetGameInstance();
		const USPCatalogSubsystem* Catalog = Game ? Game->GetSubsystem<USPCatalogSubsystem>() : nullptr;
		const USPMapData* Map = Catalog ? Catalog->SelectedMap : nullptr;
		const TSoftObjectPtr<USoundBase>& Step = Map && !Map->FootstepSound.IsNull() ? Map->FootstepSound : GetDefault<USPSettings>()->FootstepSound;
		UGameplayStatics::PlaySoundAtLocation(this, Step.LoadSynchronous(),
			GetActorLocation() - FVector(0, 0, 85), Volume, FMath::FRandRange(0.9f, 1.1f));
	}
}

// ------------------------------------------------------------------ damage, death, water

bool ASPCharacter::IsHeadHit(const FHitResult& Hit) const
{
	if (Hit.GetComponent() == GetMesh())
	{
		return Hit.BoneName == TEXT("head") || Hit.BoneName == TEXT("neck_01") || Hit.BoneName == TEXT("neck_02");
	}
	const UCapsuleComponent* Capsule = GetCapsuleComponent();
	return Hit.ImpactPoint.Z > Capsule->GetComponentLocation().Z + Capsule->GetScaledCapsuleHalfHeight() - 28.f;
}

void ASPCharacter::ReceiveShot(float Damage, AController* Attacker, const USPWeaponData* Weapon, bool bHeadshot, const FVector& Direction)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !IsAlive() || Now < ProtectedUntil || Damage <= 0.f)
	{
		return;
	}
	Health = FMath::Max(0.f, Health - Damage);
	LastAttacker = Attacker;
	LastHurtTime = Now;

	if (ASPPlayerController* Shooter = Cast<ASPPlayerController>(Attacker))
	{
		Shooter->ClientHitConfirmed(bHeadshot);
	}
	if (ASPPlayerController* Hurt = GetController<ASPPlayerController>())
	{
		Hurt->ClientHurt(Direction);
	}
	MulticastFlinch((Direction | GetActorForwardVector()) > 0.f);
	if (Health <= 0.f)
	{
		Weapons->Stop();
		MulticastDie(Direction);
		if (ASPGameMode* GameMode = GetWorld()->GetAuthGameMode<ASPGameMode>())
		{
			GameMode->HandleKilled(this, Attacker, Weapon, bHeadshot);
		}
	}
}

AController* ASPCharacter::GetRecentAttacker(float Seconds) const
{
	const bool bRecent = Seconds > 0.f && GetWorld()->GetTimeSeconds() - LastHurtTime <= Seconds;
	return bRecent ? LastAttacker.Get() : nullptr;
}

void ASPCharacter::MulticastFlinch_Implementation(bool bFromBehind)
{
	if (USPBodyAnim* Anim = GetBodyAnim())
	{
		Anim->PlayFlinch(bFromBehind);
	}
}

void ASPCharacter::MulticastDie_Implementation(FVector_NetQuantizeNormal Push)
{
	Collapse(Push);
}

void ASPCharacter::Collapse(const FVector& Push)
{
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetCharacterMovement()->DisableMovement();

	USkeletalMeshComponent* Body = GetMesh();
	if (Body->GetPhysicsAsset())
	{
		Body->SetOwnerNoSee(false);
		BodyWeapon->SetOwnerNoSee(false);
		Body->SetCollisionProfileName(TEXT("Ragdoll"));
		Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		Body->SetSimulatePhysics(true);
		Body->AddImpulse(Push * 9000.f, TEXT("spine_03"));
	}
	else
	{
		Body->SetVisibility(false, true);
	}
}

void ASPCharacter::EnterWater()
{
	bFellIn = true;
	Weapons->Stop();
	MulticastSplash();
}

void ASPCharacter::MulticastSplash_Implementation()
{
	const USPSettings* Settings = GetDefault<USPSettings>();
	UGameplayStatics::PlaySoundAtLocation(this, Settings->SplashSound.LoadSynchronous(), GetActorLocation());
	if (UNiagaraSystem* Splash = Settings->SplashFX.LoadSynchronous())
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(this, Splash, GetActorLocation());
	}
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetCharacterMovement()->DisableMovement();
	SetActorHiddenInGame(true);
	if (ASPPlayerController* Player = GetController<ASPPlayerController>(); Player && Player->IsLocalController())
	{
		Player->ShowWaterFall();
	}
}

void ASPCharacter::FellOutOfWorld(const UDamageType& DamageType)
{
	// Safety net for a map without a water volume: treated as a fall, never as a vanished player.
	if (ASPGameMode* GameMode = GetWorld()->GetAuthGameMode<ASPGameMode>())
	{
		GameMode->HandleWaterFall(this);
	}
}

void ASPCharacter::Freeze()
{
	Weapons->Stop();
	GetCharacterMovement()->DisableMovement();
}

void ASPCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASPCharacter, Health);
	DOREPLIFETIME(ASPCharacter, bFellIn);
}

#include "Core/SPCharacter.h"

#include "Animation/AnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/SPCollision.h"
#include "Core/SPGameMode.h"
#include "Core/SPPlayerController.h"
#include "Core/SPPlayerState.h"
#include "Core/SPSettings.h"
#include "Data/SPDataAssets.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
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
	constexpr float HipFOV = 95.f;

	// Where the weapon sits in view, in camera space: forward, right, up
	const FVector HipPose(38.f, 14.f, -14.f);
	const FVector AimPose(30.f, 0.f, -12.f);
	const FVector SprintPose(30.f, 10.f, -24.f);
}

ASPCharacter::ASPCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	AIControllerClass = nullptr;
	bUseControllerRotationYaw = true;

	GetCapsuleComponent()->InitCapsuleSize(35.f, 90.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_SPWeapon, ECR_Block);

	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetCapsuleComponent());
	Camera->SetRelativeLocation(FVector(0, 0, 70));
	Camera->bUsePawnControlRotation = true;
	Camera->SetFieldOfView(HipFOV);

	HeldWeapon = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("HeldWeapon"));
	HeldWeapon->SetupAttachment(Camera);
	HeldWeapon->SetRelativeLocation(HipPose);
	HeldWeapon->SetOnlyOwnerSee(true);
	HeldWeapon->SetCastShadow(false);
	HeldWeapon->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Arms = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Arms"));
	Arms->SetupAttachment(HeldWeapon);
	Arms->SetOnlyOwnerSee(true);
	Arms->SetCastShadow(false);
	Arms->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	GetMesh()->SetOwnerNoSee(true);
	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -90), FRotator(0, -90, 0));

	BodyWeapon = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyWeapon"));
	BodyWeapon->SetupAttachment(GetMesh());
	BodyWeapon->SetOwnerNoSee(true);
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
	if (UClass* AnimClass = Settings->BodyAnimClass.LoadSynchronous())
	{
		GetMesh()->SetAnimInstanceClass(AnimClass);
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
	HeldWeapon->SetSkeletalMeshAsset(WeaponMesh);
	BodyWeapon->SetSkeletalMeshAsset(WeaponMesh);
	Arms->SetStaticMesh(Data ? Data->FirstPersonArms.LoadSynchronous() : nullptr);
	HeldWeapon->SetRelativeLocation(HipPose + FVector(0, 0, -25));     // comes up from below
}

FTransform ASPCharacter::GetMuzzle() const
{
	const USkeletalMeshComponent* Shown = IsLocallyControlled() && IsPlayerControlled() ? HeldWeapon : BodyWeapon;
	if (Shown->GetSkeletalMeshAsset() && Shown->GetBoneIndex(TEXT("Muzzle")) != INDEX_NONE)
	{
		return Shown->GetSocketTransform(TEXT("Muzzle"));
	}
	return FTransform(GetBaseAimRotation(), GetPawnViewLocation() + GetBaseAimRotation().Vector() * 60.f);
}

FVector ASPCharacter::GetPawnViewLocation() const
{
	return Camera->GetComponentLocation();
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

	const float EyeHeight = IsCrouched() ? 45.f : 70.f;
	FVector Eye = Camera->GetRelativeLocation();
	Eye.Z = FMath::FInterpTo(Eye.Z, EyeHeight, DeltaTime, 12.f);
	Camera->SetRelativeLocation(Eye);

	if (!IsLocallyControlled() || !IsPlayerControlled())
	{
		return;
	}
	const USPWeaponData* Data = Weapons->GetData();
	const float Aim = Weapons->GetAimAlpha();
	Camera->SetFieldOfView(FMath::Lerp(HipFOV, Data ? Data->Handling.AimFOV : HipFOV, Aim));

	const float Speed = GetVelocity().Size2D();
	SwayTime += DeltaTime * FMath::Max(Speed / 60.f, 1.5f);
	const float Sway = FMath::Lerp(0.15f, 0.7f, FMath::Min(Speed / SprintSpeed, 1.f)) * (1.f - Aim * 0.85f);
	FVector SightPose = AimPose;
	if (HeldWeapon->GetBoneIndex(TEXT("Sight")) != INDEX_NONE)
	{
		SightPose.Z = -HeldWeapon->GetSocketTransform(TEXT("Sight"), RTS_Component).GetLocation().Z;
	}
	FVector Pose = FMath::Lerp(IsSprinting() ? SprintPose : HipPose, SightPose, Aim);
	Pose += FVector(-5.f * Weapons->GetKick(), FMath::Sin(SwayTime) * Sway, FMath::Abs(FMath::Cos(SwayTime)) * Sway);
	if (Weapons->IsReloading())
	{
		Pose.Z -= 9.f;
	}
	const FRotator Turn(Weapons->GetKick() * 2.5f + (Weapons->IsReloading() ? -18.f : 0.f), IsSprinting() ? -25.f : 0.f, 0.f);
	HeldWeapon->SetRelativeLocation(FMath::VInterpTo(HeldWeapon->GetRelativeLocation(), Pose, DeltaTime, 16.f));
	HeldWeapon->SetRelativeRotation(FMath::RInterpTo(HeldWeapon->GetRelativeRotation(), Turn, DeltaTime, 16.f));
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
		UGameplayStatics::PlaySoundAtLocation(this, GetDefault<USPSettings>()->FootstepSound.LoadSynchronous(),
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

void ASPCharacter::MulticastDie_Implementation(FVector_NetQuantizeNormal Push)
{
	Collapse(Push);
}

void ASPCharacter::Collapse(const FVector& Push)
{
	GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetCharacterMovement()->DisableMovement();
	HeldWeapon->SetVisibility(false, true);

	USkeletalMeshComponent* Body = GetMesh();
	if (Body->GetPhysicsAsset())
	{
		Body->SetOwnerNoSee(false);
		Body->SetCollisionProfileName(TEXT("Ragdoll"));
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

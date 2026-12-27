#include "AI/SPBotController.h"

#include "Core/SPCharacter.h"
#include "Core/SPGameState.h"
#include "Data/SPDataAssets.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "NavigationSystem.h"
#include "Navigation/PathFollowingComponent.h"
#include "Weapons/SPWeaponComponent.h"

ASPBotController::ASPBotController()
{
	bWantsPlayerState = true;
	bSetControlRotationFromPawnOrientation = false;
	PrimaryActorTick.bCanEverTick = true;
}

void ASPBotController::OnPossess(APawn* NewPawn)
{
	Super::OnPossess(NewPawn);
	Body = Cast<ASPCharacter>(NewPawn);
	Target.Reset();
	bHasLead = false;
	StuckSince = GetWorld()->GetTimeSeconds();
	if (NewPawn)
	{
		SetControlRotation(NewPawn->GetActorRotation());
	}
}

void ASPBotController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const ASPGameState* Match = GetWorld()->GetGameState<ASPGameState>();
	if (!Body || !Body->IsAlive() || !Match || !Match->IsFighting())
	{
		StopMovement();
		return;
	}
	if (GetWorld()->GetTimeSeconds() >= NextThink)
	{
		NextThink = GetWorld()->GetTimeSeconds() + FMath::FRandRange(0.1, 0.16);
		Think();
	}
}

// ------------------------------------------------------------------ senses

bool ASPBotController::CanSee(const ASPCharacter* Other) const
{
	if (!Other || Other == Body || !Other->IsAlive())
	{
		return false;
	}
	const FVector Eyes = Body->GetPawnViewLocation();
	const FVector ToOther = Other->GetPawnViewLocation() - Eyes;
	if (ToOther.SizeSquared() > FMath::Square(ViewDistance))
	{
		return false;
	}
	// Someone already being fought, or very close, is noticed at any angle.
	const bool bAware = Target == Other || ToOther.SizeSquared() < FMath::Square(250.f);
	if (!bAware && FVector::DotProduct(ToOther.GetSafeNormal(), GetControlRotation().Vector()) < FMath::Cos(FMath::DegreesToRadians(ViewAngle)))
	{
		return false;
	}
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SPBotSight), false, Body);
	Params.AddIgnoredActor(Other);
	return !GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Other->GetPawnViewLocation(), ECC_Visibility, Params);
}

ASPCharacter* ASPBotController::FindTarget() const
{
	ASPCharacter* Best = nullptr;
	float BestDistance = MAX_flt;
	for (TActorIterator<ASPCharacter> Other(GetWorld()); Other; ++Other)
	{
		// The current target counts as closer, so the bot does not flick between two enemies.
		const float Distance = FVector::Dist(Body->GetActorLocation(), Other->GetActorLocation()) * (Target == *Other ? 0.6f : 1.f);
		if (Distance < BestDistance && CanSee(*Other))
		{
			Best = *Other;
			BestDistance = Distance;
		}
	}
	return Best;
}

void ASPBotController::HearShot(const ASPCharacter* Shooter, float NoiseRadius)
{
	if (!Body || Shooter == Body || Target.IsValid() || !Body->IsAlive())
	{
		return;
	}
	const float Distance = FVector::Dist(Body->GetActorLocation(), Shooter->GetActorLocation());
	if (Distance < NoiseRadius)
	{
		// The farther the shot, the vaguer the guess.
		LastKnown = Shooter->GetActorLocation() + FMath::VRand() * Distance * 0.15f;
		bHasLead = true;
	}
}

// ------------------------------------------------------------------ decisions

void ASPBotController::Think()
{
	const double Now = GetWorld()->GetTimeSeconds();
	ASPCharacter* Seen = FindTarget();
	if (Seen && Seen != Target)
	{
		SpottedTime = Now;
		NextErrorTime = 0.0;
	}
	if (Seen)
	{
		LastKnown = Seen->GetActorLocation();
		bHasLead = true;
	}
	else if (const AController* Attacker = Body->GetRecentAttacker(1.f); Attacker && Attacker->GetPawn() && !Target.IsValid())
	{
		LastKnown = Attacker->GetPawn()->GetActorLocation();
		bHasLead = true;
	}
	Target = Seen;

	if (Seen)
	{
		Fight();
		return;
	}
	Body->Weapons->SetTrigger(false);
	Body->Weapons->SetAiming(false);
	if (Body->Weapons->GetData() && Body->Weapons->GetSlot().Magazine < Body->Weapons->GetData()->MagazineSize / 2)
	{
		Body->Weapons->Reload();
	}
	bHasLead ? Search() : Patrol();
}

void ASPBotController::Fight()
{
	const double Now = GetWorld()->GetTimeSeconds();
	const float Distance = FVector::Dist(Body->GetActorLocation(), Target->GetActorLocation());
	USPWeaponComponent* Weapons = Body->Weapons;

	// Shotgun up close, carbine otherwise. Switching beats reloading in the open.
	const int32 Wanted = Distance < 900.f ? 1 : 0;
	if (Weapons->IsMagazineEmpty() && !Weapons->IsReloading())
	{
		Weapons->GetSlotIndex() == Wanted && Distance < 1500.f ? Weapons->SwitchNext() : Weapons->Reload();
	}
	else if (!Weapons->IsReloading() && Now - SpottedTime < 0.2)
	{
		Weapons->SwitchTo(Wanted);
	}

	Body->SetSprinting(false);
	Weapons->SetAiming(Distance > 1200.f);

	if (Now >= NextErrorTime)
	{
		const float Settled = FMath::GetMappedRangeValueClamped(FVector2f(0.f, 2.5f), FVector2f(1.f, 0.35f), static_cast<float>(Now - SpottedTime));
		Error = FRotator(FMath::FRandRange(-0.6f, 0.6f), FMath::FRandRange(-1.f, 1.f), 0.f) * (AimError * Settled);
		NextErrorTime = Now + FMath::FRandRange(0.25, 0.5);
	}

	const FVector ToTarget = (Target->GetActorLocation() - Body->GetPawnViewLocation()).GetSafeNormal();
	const bool bOnTarget = FVector::DotProduct(ToTarget, GetControlRotation().Vector()) > 0.985f;
	if (Now - SpottedTime < ReactionTime || !bOnTarget)
	{
		Weapons->SetTrigger(false);
	}
	else if (Now >= NextBurst)
	{
		BurstEnd = Now + FMath::FRandRange(0.25, 0.7);
		NextBurst = BurstEnd + FMath::FRandRange(0.2, 0.5);
		Weapons->SetTrigger(true);
	}
	else
	{
		// Semi-automatics need a fresh pull for every shot.
		const USPWeaponData* Data = Weapons->GetData();
		Weapons->SetTrigger(Now < BurstEnd && (!Data || Data->FireMode == ESPFireMode::FullAuto || FMath::RandBool()));
	}

	if (Now >= NextStrafe)
	{
		NextStrafe = Now + FMath::FRandRange(0.7, 1.6);
		const bool bCloseIn = Weapons->GetSlotIndex() == 1 && Distance > 700.f;
		MoveToRandomPoint(bCloseIn ? Target->GetActorLocation() : Body->GetActorLocation(), 450.f);
	}
}

void ASPBotController::Search()
{
	Body->SetSprinting(true);
	if (FVector::Dist2D(Body->GetActorLocation(), LastKnown) < 200.f)
	{
		bHasLead = false;
		return;
	}
	if (GetMoveStatus() == EPathFollowingStatus::Idle && !MoveToRandomPoint(LastKnown, 150.f))
	{
		bHasLead = false;
	}
}

void ASPBotController::Patrol()
{
	Body->SetSprinting(false);
	const double Now = GetWorld()->GetTimeSeconds();
	if (Body->GetVelocity().Size2D() > 50.f)
	{
		StuckSince = Now;
	}
	if (GetMoveStatus() == EPathFollowingStatus::Idle || Now - StuckSince > 1.5)
	{
		StuckSince = Now;
		MoveToRandomPoint(Body->GetActorLocation(), 4500.f);
	}
}

bool ASPBotController::MoveToRandomPoint(const FVector& Around, float Radius)
{
	const UNavigationSystemV1* Navigation = FNavigationSystem::GetCurrent<UNavigationSystemV1>(GetWorld());
	FNavLocation Point;
	if (!Navigation || !Navigation->GetRandomReachablePointInRadius(Around, Radius, Point))
	{
		return false;
	}
	return MoveToLocation(Point.Location, 60.f) != EPathFollowingRequestResult::Failed;
}

// ------------------------------------------------------------------ aim

void ASPBotController::UpdateControlRotation(float DeltaTime, bool bUpdatePawn)
{
	if (!Body || !Body->IsAlive())
	{
		return;
	}
	FRotator Wanted = GetControlRotation();
	if (Target.IsValid())
	{
		// Chest height, which leaves headshots to luck.
		Wanted = (Target->GetActorLocation() + FVector(0, 0, 25) - Body->GetPawnViewLocation()).Rotation() + Error;
	}
	else if (Body->GetVelocity().SizeSquared2D() > 2500.f)
	{
		Wanted = Body->GetVelocity().GetSafeNormal2D().Rotation();
	}
	SetControlRotation(FMath::RInterpTo(GetControlRotation(), Wanted, DeltaTime, TurnSpeed));
	if (bUpdatePawn)
	{
		Body->FaceRotation(GetControlRotation(), DeltaTime);
	}
}

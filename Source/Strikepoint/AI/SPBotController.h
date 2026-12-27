// A deathmatch bot: patrols, sees, hears, chases, fights and reloads. Moves only on the navigation mesh,
// which keeps it away from the open edges of the deck.
#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "SPBotController.generated.h"

class ASPCharacter;

UCLASS()
class STRIKEPOINT_API ASPBotController : public AAIController
{
	GENERATED_BODY()

public:
	ASPBotController();

	virtual void Tick(float DeltaTime) override;
	virtual void UpdateControlRotation(float DeltaTime, bool bUpdatePawn) override;

	/** Called for every shot. Ignored beyond the weapon's noise radius. */
	void HearShot(const ASPCharacter* Shooter, float NoiseRadius);

	// Difficulty. Set in DefaultGame.ini or on a Blueprint child.
	UPROPERTY(EditAnywhere, Category = "Skill", meta = (Units = "deg"))
	float ViewAngle = 65.f;

	UPROPERTY(EditAnywhere, Category = "Skill", meta = (Units = "cm"))
	float ViewDistance = 6000.f;

	UPROPERTY(EditAnywhere, Category = "Skill", meta = (Units = "s"))
	float ReactionTime = 0.6f;

	/** Average miss at the moment of spotting. Shrinks while the bot keeps its target in view. */
	UPROPERTY(EditAnywhere, Category = "Skill", meta = (Units = "deg"))
	float AimError = 7.f;

	UPROPERTY(EditAnywhere, Category = "Skill")
	float TurnSpeed = 7.f;

protected:
	virtual void OnPossess(APawn* NewPawn) override;

private:
	void Think();
	void Fight();
	void Search();
	void Patrol();
	bool CanSee(const ASPCharacter* Other) const;
	ASPCharacter* FindTarget() const;
	bool MoveToRandomPoint(const FVector& Around, float Radius);

	UPROPERTY()
	TObjectPtr<ASPCharacter> Body;

	TWeakObjectPtr<ASPCharacter> Target;
	FVector LastKnown = FVector::ZeroVector;
	bool bHasLead = false;
	double NextThink = 0.0;
	double SpottedTime = 0.0;
	double NextStrafe = 0.0;
	double BurstEnd = 0.0;
	double NextBurst = 0.0;
	double NextErrorTime = 0.0;
	double StuckSince = 0.0;
	FRotator Error = FRotator::ZeroRotator;
};

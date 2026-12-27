#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "SPGameState.generated.h"

class ASPPlayerState;
class USPMatchRules;

UENUM(BlueprintType)
enum class ESPMatchPhase : uint8
{
	Warmup,
	Playing,
	SuddenDeath,
	Ended
};

/** One line in the kill feed. Killer is empty when somebody simply fell in. */
USTRUCT(BlueprintType)
struct FSPKillEvent
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Kill")
	FString Killer;

	UPROPERTY(BlueprintReadOnly, Category = "Kill")
	FString Victim;

	UPROPERTY(BlueprintReadOnly, Category = "Kill")
	FText Weapon;

	UPROPERTY(BlueprintReadOnly, Category = "Kill")
	bool bHeadshot = false;

	UPROPERTY(BlueprintReadOnly, Category = "Kill")
	bool bWater = false;
};

DECLARE_MULTICAST_DELEGATE_OneParam(FSPOnKill, const FSPKillEvent&);

UCLASS()
class STRIKEPOINT_API ASPGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Match")
	ESPMatchPhase Phase = ESPMatchPhase::Warmup;

	/** Server time when the current phase runs out. 0 means no clock. */
	UPROPERTY(Replicated)
	double PhaseEndTime = 0.0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Match")
	TObjectPtr<USPMatchRules> Rules;

	/** Empty after a shared win. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Match")
	TObjectPtr<ASPPlayerState> Winner;

	FSPOnKill OnKill;

	bool IsFighting() const { return Phase == ESPMatchPhase::Playing || Phase == ESPMatchPhase::SuddenDeath; }

	/** Seconds left in this phase, or -1 without a clock. */
	float GetTimeLeft() const;

	/** Best player first. */
	TArray<ASPPlayerState*> GetRanking() const;

	UFUNCTION(NetMulticast, Reliable)
	void MulticastKill(const FSPKillEvent& Event);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
};

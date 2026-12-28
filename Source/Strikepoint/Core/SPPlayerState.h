#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "SPPlayerState.generated.h"

class USPOperatorData;
class USPWeaponData;

UCLASS()
class STRIKEPOINT_API ASPPlayerState : public APlayerState
{
	GENERATED_BODY()

public:
	ASPPlayerState();

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Score")
	int32 Kills = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Score")
	int32 Deaths = 0;

	/** Server time when Kills last changed. Settles ties: earlier is better. */
	UPROPERTY(Replicated)
	double ScoreTime = 0.0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Loadout")
	TObjectPtr<USPOperatorData> Operator;

	/** Which of the operator's skins. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Loadout")
	uint8 Skin = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Loadout")
	TObjectPtr<USPWeaponData> Primary;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Loadout")
	TObjectPtr<USPWeaponData> Secondary;

	/** Server only. Never goes below zero. */
	void AddKills(int32 Amount);

	/** Scoreboard order: most kills, then fewest deaths, then first to get there. */
	static bool RanksAbove(const ASPPlayerState& A, const ASPPlayerState& B);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
};

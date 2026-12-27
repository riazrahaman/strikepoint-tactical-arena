// Free-for-all deathmatch: loadouts, spawning, scoring, water falls and the end of the match.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SPGameMode.generated.h"

class ASPCharacter;
class ASPGameState;
class ASPPlayerState;
class USPCatalogSubsystem;
class USPMatchRules;
class USPWeaponData;

UCLASS()
class STRIKEPOINT_API ASPGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ASPGameMode();

	virtual void InitGameState() override;
	virtual void StartPlay() override;
	virtual void HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer) override;
	virtual AActor* ChoosePlayerStart_Implementation(AController* Player) override;
	virtual bool ShouldSpawnAtStartSpot(AController* Player) override { return false; }

	/** Called once by the character when its health reaches zero. */
	void HandleKilled(ASPCharacter* Victim, AController* Killer, const USPWeaponData* Weapon, bool bHeadshot);

	/** Called when a character touches the water. */
	void HandleWaterFall(ASPCharacter* Victim);

	const USPMatchRules& GetRules() const;

private:
	void GiveLoadout(AController* Player, bool bRandom);
	void SpawnBots();
	void Score(ASPCharacter* Victim, AController* Killer, const FText& WeaponName, bool bHeadshot, bool bWater);
	void QueueRespawn(AController* Player, float Delay);
	void Respawn(TWeakObjectPtr<AController> Player);
	void CheckClock();
	void HandleTimeUp();
	void EndMatch(ASPPlayerState* Winner);
	void LeaveMatch();

	/** Everyone who shares the top score. */
	TArray<ASPPlayerState*> GetLeaders() const;

	UPROPERTY()
	TObjectPtr<ASPGameState> MatchState;

	UPROPERTY()
	TObjectPtr<USPCatalogSubsystem> Catalog;

	/** Who was level when sudden death began. */
	UPROPERTY()
	TArray<TObjectPtr<ASPPlayerState>> TiedLeaders;

	FTimerHandle ClockTimer;
};

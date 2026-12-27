// Human input and the in-match HUD. Input actions are made in code, so there are no input assets to keep in sync.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "SPPlayerController.generated.h"

class ASPCharacter;
class SSPMatchHud;
class SSPPauseMenu;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

UCLASS()
class STRIKEPOINT_API ASPPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	virtual void OnPossess(APawn* NewPawn) override;
	virtual void SetPawn(APawn* NewPawn) override;

	UFUNCTION(Client, Unreliable)
	void ClientHitConfirmed(bool bHeadshot);

	UFUNCTION(Client, Reliable)
	void ClientKillConfirmed(const FString& VictimName);

	UFUNCTION(Client, Unreliable)
	void ClientHurt(FVector_NetQuantizeNormal Direction);

	void ShowWaterFall();

	/** Real time of the last event, for the HUD to fade from. */
	double LastHitTime = -100.0;
	double LastKillTime = -100.0;
	double LastHurtTime = -100.0;
	double WaterFallTime = -100.0;
	bool bLastHitHead = false;
	FString LastVictim;

	/** Opens or closes the Esc menu. Time stops only when nobody else is in the match. */
	void TogglePause();

	bool IsScoreboardHeld() const { return bScoreboard; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void SetupInputComponent() override;

private:
	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void Jump();
	void StopJump();
	void ToggleCrouch();
	void Fire(bool bPulled);
	void Aim(bool bAim);
	void Sprint(bool bSprint);
	void Reload();
	void SelectSlot(int32 Slot);
	void NextWeapon();
	void Scoreboard(bool bShow);

	ASPCharacter* GetFighter() const;
	UInputAction* MakeAction(FName Name, bool bAxis);

	UPROPERTY()
	TObjectPtr<UInputMappingContext> Mapping;

	UPROPERTY()
	TMap<FName, TObjectPtr<UInputAction>> Actions;

	TSharedPtr<SSPMatchHud> Hud;
	TSharedPtr<SSPPauseMenu> PauseMenu;
	bool bScoreboard = false;
};

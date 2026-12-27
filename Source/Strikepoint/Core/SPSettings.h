// Shared sounds, effects and tuning. Edit under Project Settings > Game > Strikepoint, or in DefaultGame.ini.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "SPSettings.generated.h"

class UAnimInstance;
class UNiagaraSystem;
class USkeletalMesh;
class USoundBase;
class UWorld;

UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Strikepoint"))
class STRIKEPOINT_API USPSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	/** Opened after a match. Empty: the same map starts again. */
	UPROPERTY(Config, EditAnywhere, Category = "Maps")
	TSoftObjectPtr<UWorld> LobbyMap;

	/** Used by operators whose data asset has no body mesh yet. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftObjectPtr<USkeletalMesh> FallbackBody;

	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftClassPtr<UAnimInstance> BodyAnimClass;

	/** Bone or socket on the body that holds the weapon others see. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	FName HandSocket = TEXT("hand_r");

	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<USoundBase> SplashSound;

	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<USoundBase> HitSound;

	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<USoundBase> KillSound;

	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<USoundBase> ReloadSound;

	UPROPERTY(Config, EditAnywhere, Category = "Sound")
	TSoftObjectPtr<USoundBase> FootstepSound;

	UPROPERTY(Config, EditAnywhere, Category = "Effects")
	TSoftObjectPtr<UNiagaraSystem> SplashFX;

	UPROPERTY(Config, EditAnywhere, Category = "Effects")
	TSoftObjectPtr<UNiagaraSystem> ImpactFX;
};

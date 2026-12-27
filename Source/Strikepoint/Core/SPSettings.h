// Shared sounds, effects and tuning. Edit under Project Settings > Game > Strikepoint, or in DefaultGame.ini.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "SPSettings.generated.h"

class UAnimInstance;
class UAnimSequence;
class UNiagaraSystem;
class USkeletalMesh;
class USoundBase;

UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "Strikepoint"))
class STRIKEPOINT_API USPSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	virtual FName GetCategoryName() const override { return TEXT("Game"); }

	/** OAuth client of type "Desktop app" from Google Cloud. Public by design. Empty hides Google sign-in. */
	UPROPERTY(Config, EditAnywhere, Category = "Sign-in")
	FString GoogleClientId;

	/** Only if Google insists on it. Never commit a value: set it on the PC that makes the build. */
	UPROPERTY(Config, EditAnywhere, Category = "Sign-in")
	FString GoogleClientSecret;

	/** Used by operators whose data asset has no body mesh yet. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftObjectPtr<USkeletalMesh> FallbackBody;

	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftClassPtr<UAnimInstance> BodyAnimClass;

	/** Bone or socket on the body that holds the weapon others see. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	FName HandSocket = TEXT("hand_r");

	/** How the weapon's grip sits in that hand. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	FTransform HandGrip;

	/** Looping pose for the operator on the home screen. */
	UPROPERTY(Config, EditAnywhere, Category = "Characters")
	TSoftObjectPtr<UAnimSequence> MenuIdle;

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

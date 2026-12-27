// Strikepoint: shared enums and structs used by the data assets.
#pragma once

#include "CoreMinimal.h"
#include "Engine/StaticMesh.h"
#include "SPTypes.generated.h"

UENUM(BlueprintType)
enum class ESPWeaponSlot : uint8
{
	Primary,
	Secondary
};

UENUM(BlueprintType)
enum class ESPFireMode : uint8
{
	SemiAuto,
	FullAuto,
	/** Bolt or pump: the player cycles the action between shots. */
	ManualCycle
};

UENUM(BlueprintType)
enum class ESPReloadStyle : uint8
{
	Magazine,
	/** One shell at a time, interruptible by firing. */
	ShellByShell,
	Belt
};

UENUM(BlueprintType)
enum class ESPShotType : uint8
{
	Hitscan,
	Projectile
};

/** What happens when the clock runs out and the top score is shared. */
UENUM(BlueprintType)
enum class ESPTieBreak : uint8
{
	/** Extra time, next kill by a tied leader wins. Falls back to FewestDeaths. */
	SuddenDeath,
	/** Fewest deaths wins. Still level: whoever reached the score first. */
	FewestDeaths,
	SharedWin
};

USTRUCT(BlueprintType)
struct FSPDamageModel
{
	GENERATED_BODY()

	/** Damage of one bullet or one pellet at close range. Players have 100 health. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "0"))
	float BaseDamage = 25.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "1"))
	float HeadshotMultiplier = 1.5f;

	/** More than 1 for shotguns. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "1"))
	int32 PelletsPerShot = 1;

	/** Full damage up to this distance. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "0", Units = "cm"))
	float FalloffStart = 3000.f;

	/** Damage reaches MinDamageScale here and stays there. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "0", Units = "cm"))
	float FalloffEnd = 7000.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Damage", meta = (ClampMin = "0", ClampMax = "1"))
	float MinDamageScale = 0.7f;

	/** Damage of one bullet or pellet at a distance, before the headshot multiplier. */
	float DamageAtDistance(float DistanceCm) const
	{
		if (FalloffEnd <= FalloffStart)
		{
			return BaseDamage;
		}
		const float Alpha = FMath::Clamp((DistanceCm - FalloffStart) / (FalloffEnd - FalloffStart), 0.f, 1.f);
		return BaseDamage * FMath::Lerp(1.f, MinDamageScale, Alpha);
	}
};

USTRUCT(BlueprintType)
struct FSPHandling
{
	GENERATED_BODY()

	/** Cone half-angle in degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0"))
	float HipSpread = 2.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0"))
	float AimSpread = 0.1f;

	/** Degrees of climb added per shot. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0"))
	float RecoilPitch = 0.45f;

	/** Random sideways kick in degrees, applied left or right. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0"))
	float RecoilYaw = 0.2f;

	/** Degrees per second the view settles back. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0"))
	float RecoilRecovery = 6.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "5", ClampMax = "120"))
	float AimFOV = 65.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Handling", meta = (ClampMin = "0", Units = "s"))
	float AimTime = 0.22f;
};

/** A prop bolted onto an operator: helmet, pack, radio, pouch. */
USTRUCT(BlueprintType)
struct FSPGearPiece
{
	GENERATED_BODY()

	/** Bone or socket on the shared skeleton. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Gear")
	FName Socket = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Gear")
	TSoftObjectPtr<UStaticMesh> Mesh;
};

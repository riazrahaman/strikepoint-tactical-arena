// Strikepoint: one data asset per operator, weapon, map and rule set.
// Add content by creating an asset in /Game/Strikepoint/Data, not by editing code.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "SPTypes.h"
#include "SPDataAssets.generated.h"

class UAnimInstance;
class UMaterialInterface;
class UNiagaraSystem;
class USkeletalMesh;
class USoundBase;
class UStaticMesh;
class UTexture2D;
class UWorld;

namespace SPAssetTypes
{
	// These names must match PrimaryAssetTypesToScan in DefaultGame.ini.
	STRIKEPOINT_API extern const FPrimaryAssetType Operator;
	STRIKEPOINT_API extern const FPrimaryAssetType Weapon;
	STRIKEPOINT_API extern const FPrimaryAssetType Map;
	STRIKEPOINT_API extern const FPrimaryAssetType MatchRules;
}

/** Fields every menu card needs. */
UCLASS(Abstract, BlueprintType)
class STRIKEPOINT_API USPDefinition : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Menu")
	FText DisplayName;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Menu", meta = (MultiLine = "true"))
	FText Description;

	/** Lower numbers come first in menus. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Menu")
	int32 SortOrder = 0;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Menu", meta = (AssetBundles = "Menu"))
	TSoftObjectPtr<UTexture2D> Thumbnail;

#if WITH_EDITOR
	virtual EDataValidationResult IsDataValid(class FDataValidationContext& Context) const override;
#endif
};

/** One look of an operator: other cloth and paint on the same body. */
USTRUCT(BlueprintType)
struct FSPOperatorSkin
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Skin")
	FText Name;

	/** Cloth and gear colour, for the button that picks this skin. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Skin")
	FLinearColor ClothColor = FLinearColor::Gray;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Skin")
	FLinearColor GearColor = FLinearColor::Gray;

	/** By material slot name. Slots that are not listed keep the material on the body. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Skin")
	TMap<FName, TSoftObjectPtr<UMaterialInterface>> Materials;

	/** The operator on the home screen in this skin, on a clear background. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Skin")
	TSoftObjectPtr<UTexture2D> Picture;
};

/** Operators are cosmetic: every one has the same health, speed and hitbox. */
UCLASS()
class STRIKEPOINT_API USPOperatorData : public USPDefinition
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator")
	FText RoleName;

	/** Full body, seen by other players and on the home screen. Must use the shared skeleton. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator", meta = (AssetBundles = "Menu,Match"))
	TSoftObjectPtr<USkeletalMesh> BodyMesh;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator")
	TArray<FSPGearPiece> Gear;

	/** The first one is worn until the player picks another. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator")
	TArray<FSPOperatorSkin> Skins;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator", meta = (AllowedTypes = "SPWeapon"))
	FPrimaryAssetId DefaultPrimary;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Operator", meta = (AllowedTypes = "SPWeapon"))
	FPrimaryAssetId DefaultSecondary;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;
};

UCLASS()
class STRIKEPOINT_API USPWeaponData : public USPDefinition
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon")
	ESPWeaponSlot Slot = ESPWeaponSlot::Primary;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon")
	ESPShotType ShotType = ESPShotType::Hitscan;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon")
	ESPFireMode FireMode = ESPFireMode::FullAuto;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "1"))
	float RoundsPerMinute = 750.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ShowOnlyInnerProperties))
	FSPDamageModel Damage;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ShowOnlyInnerProperties))
	FSPHandling Handling;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo")
	ESPReloadStyle ReloadStyle = ESPReloadStyle::Magazine;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo", meta = (ClampMin = "1"))
	int32 MagazineSize = 30;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo", meta = (ClampMin = "0"))
	int32 ReserveAmmo = 120;

	/** Whole reload, or the time per shell when ReloadStyle is ShellByShell. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Ammo", meta = (ClampMin = "0", Units = "s"))
	float ReloadTime = 2.2f;

	/** How far bots can hear a shot. Suppressed weapons get a smaller number. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Weapon", meta = (ClampMin = "0", Units = "cm"))
	float NoiseRadius = 4000.f;

	/** Expected sockets: Muzzle, LeftHandIK, OpticMount, ShellEject. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Assets", meta = (AssetBundles = "Menu,Match"))
	TSoftObjectPtr<USkeletalMesh> Mesh;

	/** Pose set for holding, aiming and reloading this weapon. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Assets", meta = (AssetBundles = "Match"))
	TSoftClassPtr<UAnimInstance> AnimLayer;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Assets", meta = (AssetBundles = "Match"))
	TSoftObjectPtr<USoundBase> FireSound;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Assets", meta = (AssetBundles = "Match"))
	TSoftObjectPtr<USoundBase> EmptySound;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Assets", meta = (AssetBundles = "Match"))
	TSoftObjectPtr<UNiagaraSystem> MuzzleFX;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;

#if WITH_EDITOR
	virtual EDataValidationResult IsDataValid(class FDataValidationContext& Context) const override;
#endif
};

UCLASS()
class STRIKEPOINT_API USPMapData : public USPDefinition
{
	GENERATED_BODY()

public:
	/** For the small map buttons on the home screen. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map")
	FText ShortName;

	/** Empty while a map is still being built. The menu then shows it as not available. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map")
	TSoftObjectPtr<UWorld> World;

	/** Small streamed level shown behind the operator on the home screen. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map")
	TSoftObjectPtr<UWorld> MenuBackdrop;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map", meta = (ClampMin = "2"))
	int32 MaxPlayers = 8;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map")
	bool bHasWaterHazard = false;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map", meta = (AssetBundles = "Match"))
	TSoftObjectPtr<USoundBase> AmbientLoop;

	/** Empty: the one in the project settings. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Map", meta = (AssetBundles = "Match"))
	TSoftObjectPtr<USoundBase> FootstepSound;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;

#if WITH_EDITOR
	virtual EDataValidationResult IsDataValid(class FDataValidationContext& Context) const override;
#endif
};

UCLASS()
class STRIKEPOINT_API USPMatchRules : public USPDefinition
{
	GENERATED_BODY()

public:
	/** 0 turns the kill limit off. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Win", meta = (ClampMin = "0"))
	int32 KillLimit = 25;

	/** 0 turns the clock off. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Win", meta = (ClampMin = "0", Units = "s"))
	float TimeLimit = 600.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Win")
	ESPTieBreak TieBreak = ESPTieBreak::SuddenDeath;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Win", meta = (ClampMin = "0", Units = "s"))
	float SuddenDeathTime = 60.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Water")
	bool bWaterFallCountsAsDeath = false;

	/** Kills removed from the player who falls in. 0 means no score penalty. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Water", meta = (ClampMin = "0"))
	int32 WaterFallKillPenalty = 0;

	/** Whoever damaged the player this recently gets the kill when they fall in. 0 turns it off. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Water", meta = (ClampMin = "0", Units = "s"))
	float KnockInCreditTime = 5.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Respawn", meta = (ClampMin = "0", Units = "s"))
	float RespawnDelay = 3.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Respawn", meta = (ClampMin = "0", Units = "s"))
	float WaterRespawnDelay = 1.5f;

	/** Ends early if the player fires. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Respawn", meta = (ClampMin = "0", Units = "s"))
	float SpawnProtection = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Bots", meta = (ClampMin = "0"))
	int32 BotCount = 5;

	virtual FPrimaryAssetId GetPrimaryAssetId() const override;

#if WITH_EDITOR
	virtual EDataValidationResult IsDataValid(class FDataValidationContext& Context) const override;
#endif
};

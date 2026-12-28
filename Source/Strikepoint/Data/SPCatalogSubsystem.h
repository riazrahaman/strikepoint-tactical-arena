// Strikepoint: finds every data asset at startup and remembers the player's choices.
// Lives on the game instance, so the choices survive the jump from lobby to match.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "SPCatalogSubsystem.generated.h"

class USPMapData;
class USPMatchRules;
class USPOperatorData;
class USPWeaponData;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FSPCatalogEvent);

UCLASS()
class STRIKEPOINT_API USPCatalogSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** Loads the lists now if they are not in yet. For matches started straight from a map. */
	void EnsureReady();

	/** Fires once when the lists are filled. Check bReady first: it may already have fired. */
	UPROPERTY(BlueprintAssignable, Category = "Strikepoint|Catalog")
	FSPCatalogEvent OnReady;

	/** Fires whenever a Select function changes something. */
	UPROPERTY(BlueprintAssignable, Category = "Strikepoint|Catalog")
	FSPCatalogEvent OnSelectionChanged;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Catalog")
	bool bReady = false;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Catalog")
	TArray<TObjectPtr<USPOperatorData>> Operators;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Catalog")
	TArray<TObjectPtr<USPWeaponData>> Weapons;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Catalog")
	TArray<TObjectPtr<USPMapData>> Maps;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Catalog")
	TArray<TObjectPtr<USPMatchRules>> RuleSets;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Selection")
	TObjectPtr<USPOperatorData> SelectedOperator;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Selection")
	TObjectPtr<USPWeaponData> SelectedPrimary;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Selection")
	TObjectPtr<USPWeaponData> SelectedSecondary;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Selection")
	TObjectPtr<USPMapData> SelectedMap;

	UPROPERTY(BlueprintReadOnly, Category = "Strikepoint|Selection")
	TObjectPtr<USPMatchRules> SelectedRules;

	/** Operators differ in looks only, so the weapons stay as they are. */
	UFUNCTION(BlueprintCallable, Category = "Strikepoint|Selection")
	void SelectOperator(USPOperatorData* Operator);

	/** Steps through the operators, round and round. */
	void StepOperator(int32 By);

	/** Which skin the selected operator wears. Each operator remembers its own. */
	int32 GetSelectedSkin() const;
	void SelectSkin(int32 Index);

	/** Goes into the weapon's own slot. */
	UFUNCTION(BlueprintCallable, Category = "Strikepoint|Selection")
	void SelectWeapon(USPWeaponData* Weapon);

	UFUNCTION(BlueprintCallable, Category = "Strikepoint|Selection")
	void SelectMap(USPMapData* Map);

	UFUNCTION(BlueprintCallable, Category = "Strikepoint|Selection")
	void SelectRules(USPMatchRules* Rules);

	/** Opens the selected map. Returns false if the selection is incomplete. */
	UFUNCTION(BlueprintCallable, Category = "Strikepoint|Selection")
	bool StartMatch();

private:
	void LoadDefinitions();
	void HandleDefinitionsLoaded();
	void LoadChoices();
	void SaveChoices() const;
	USPWeaponData* FindWeapon(const FPrimaryAssetId& Id) const;

	/** By operator asset name. */
	TMap<FName, int32> Skins;
};

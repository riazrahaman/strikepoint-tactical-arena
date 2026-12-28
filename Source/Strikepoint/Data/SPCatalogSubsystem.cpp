#include "SPCatalogSubsystem.h"

#include "Algo/Sort.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "SPDataAssets.h"

DEFINE_LOG_CATEGORY_STATIC(LogSPCatalog, Log, All);

namespace
{
	const TCHAR* ChoicesSection = TEXT("Strikepoint.Choices");

	template <typename T>
	void Gather(const UAssetManager& Manager, const FPrimaryAssetType& Type, TArray<TObjectPtr<T>>& Out)
	{
		TArray<UObject*> Objects;
		Manager.GetPrimaryAssetObjectList(Type, Objects);

		Out.Reset();
		for (UObject* Object : Objects)
		{
			if (T* Definition = Cast<T>(Object))
			{
				Out.Add(Definition);
			}
		}

		Algo::Sort(Out, [](const TObjectPtr<T>& A, const TObjectPtr<T>& B)
		{
			return A->SortOrder != B->SortOrder ? A->SortOrder < B->SortOrder : A->GetFName().LexicalLess(B->GetFName());
		});

		UE_LOG(LogSPCatalog, Log, TEXT("%s: %d found"), *Type.ToString(), Out.Num());
	}
}

void USPCatalogSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	// The asset scan can still be running at this point, so wait for it.
	UAssetManager::CallOrRegister_OnCompletedInitialScan(
		FSimpleMulticastDelegate::FDelegate::CreateUObject(this, &USPCatalogSubsystem::LoadDefinitions));
}

void USPCatalogSubsystem::LoadDefinitions()
{
	UAssetManager& Manager = UAssetManager::Get();

	TArray<FPrimaryAssetId> Ids;
	for (const FPrimaryAssetType& Type : { SPAssetTypes::Operator, SPAssetTypes::Weapon, SPAssetTypes::Map, SPAssetTypes::MatchRules })
	{
		TArray<FPrimaryAssetId> Found;
		Manager.GetPrimaryAssetIdList(Type, Found);
		Ids.Append(Found);
	}

	if (Ids.IsEmpty())
	{
		UE_LOG(LogSPCatalog, Error, TEXT("No data assets found. Check PrimaryAssetTypesToScan in DefaultGame.ini."));
		HandleDefinitionsLoaded();
		return;
	}

	// Loads the small definition assets only. Meshes and sounds stay soft references until something asks for them.
	Manager.LoadPrimaryAssets(Ids, TArray<FName>(),
		FStreamableDelegate::CreateUObject(this, &USPCatalogSubsystem::HandleDefinitionsLoaded));
}

void USPCatalogSubsystem::EnsureReady()
{
	if (bReady)
	{
		return;
	}
	UAssetManager& Manager = UAssetManager::Get();
	for (const FPrimaryAssetType& Type : { SPAssetTypes::Operator, SPAssetTypes::Weapon, SPAssetTypes::Map, SPAssetTypes::MatchRules })
	{
		if (const TSharedPtr<FStreamableHandle> Handle = Manager.LoadPrimaryAssetsWithType(Type))
		{
			Handle->WaitUntilComplete();
		}
	}
	HandleDefinitionsLoaded();
}

void USPCatalogSubsystem::HandleDefinitionsLoaded()
{
	if (bReady)
	{
		return;
	}

	const UAssetManager& Manager = UAssetManager::Get();
	Gather(Manager, SPAssetTypes::Operator, Operators);
	Gather(Manager, SPAssetTypes::Weapon, Weapons);
	Gather(Manager, SPAssetTypes::Map, Maps);
	Gather(Manager, SPAssetTypes::MatchRules, RuleSets);

	SelectedMap = Maps.IsEmpty() ? nullptr : Maps[0].Get();
	SelectedRules = RuleSets.IsEmpty() ? nullptr : RuleSets[0].Get();
	LoadChoices();

	bReady = true;
	OnReady.Broadcast();
}

void USPCatalogSubsystem::LoadChoices()
{
	SelectedOperator = Operators.IsEmpty() ? nullptr : Operators[0].Get();
	FString Name;
	GConfig->GetString(ChoicesSection, TEXT("Operator"), Name, GGameUserSettingsIni);
	for (USPOperatorData* Operator : Operators)
	{
		if (Operator->GetName() == Name)
		{
			SelectedOperator = Operator;
		}
		int32 Skin = 0;
		if (GConfig->GetInt(ChoicesSection, *(TEXT("Skin_") + Operator->GetName()), Skin, GGameUserSettingsIni) && Operator->Skins.IsValidIndex(Skin))
		{
			Skins.Add(Operator->GetFName(), Skin);
		}
	}
	if (SelectedOperator)
	{
		SelectedPrimary = FindWeapon(SelectedOperator->DefaultPrimary);
		SelectedSecondary = FindWeapon(SelectedOperator->DefaultSecondary);
	}
}

void USPCatalogSubsystem::SaveChoices() const
{
	if (!SelectedOperator)
	{
		return;
	}
	GConfig->SetString(ChoicesSection, TEXT("Operator"), *SelectedOperator->GetName(), GGameUserSettingsIni);
	GConfig->SetInt(ChoicesSection, *(TEXT("Skin_") + SelectedOperator->GetName()), GetSelectedSkin(), GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

void USPCatalogSubsystem::SelectOperator(USPOperatorData* Operator)
{
	SelectedOperator = Operator;
	SaveChoices();
	OnSelectionChanged.Broadcast();
}

void USPCatalogSubsystem::StepOperator(int32 By)
{
	if (!Operators.IsEmpty())
	{
		const int32 Here = Operators.IndexOfByKey(SelectedOperator);
		SelectOperator(Operators[(FMath::Max(Here, 0) + By + Operators.Num()) % Operators.Num()]);
	}
}

int32 USPCatalogSubsystem::GetSelectedSkin() const
{
	const int32* Skin = SelectedOperator ? Skins.Find(SelectedOperator->GetFName()) : nullptr;
	return Skin && SelectedOperator->Skins.IsValidIndex(*Skin) ? *Skin : 0;
}

void USPCatalogSubsystem::SelectSkin(int32 Index)
{
	if (SelectedOperator && SelectedOperator->Skins.IsValidIndex(Index))
	{
		Skins.Add(SelectedOperator->GetFName(), Index);
		SaveChoices();
		OnSelectionChanged.Broadcast();
	}
}

void USPCatalogSubsystem::SelectWeapon(USPWeaponData* Weapon)
{
	if (!Weapon)
	{
		return;
	}
	(Weapon->Slot == ESPWeaponSlot::Primary ? SelectedPrimary : SelectedSecondary) = Weapon;
	OnSelectionChanged.Broadcast();
}

void USPCatalogSubsystem::SelectMap(USPMapData* Map)
{
	SelectedMap = Map;
	OnSelectionChanged.Broadcast();
}

void USPCatalogSubsystem::SelectRules(USPMatchRules* Rules)
{
	SelectedRules = Rules;
	OnSelectionChanged.Broadcast();
}

bool USPCatalogSubsystem::StartMatch()
{
	if (!SelectedOperator || !SelectedPrimary || !SelectedRules || !SelectedMap || SelectedMap->World.IsNull())
	{
		UE_LOG(LogSPCatalog, Warning, TEXT("StartMatch: operator, primary weapon, rules and map must all be set."));
		return false;
	}
	UGameplayStatics::OpenLevelBySoftObjectPtr(this, SelectedMap->World);
	return true;
}

USPWeaponData* USPCatalogSubsystem::FindWeapon(const FPrimaryAssetId& Id) const
{
	for (const TObjectPtr<USPWeaponData>& Weapon : Weapons)
	{
		if (Weapon && Weapon->GetPrimaryAssetId() == Id)
		{
			return Weapon;
		}
	}
	return nullptr;
}

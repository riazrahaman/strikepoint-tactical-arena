#include "SPDataAssets.h"

#if WITH_EDITOR
#include "Misc/DataValidation.h"
#endif

#define LOCTEXT_NAMESPACE "SPDataAssets"

namespace SPAssetTypes
{
	const FPrimaryAssetType Operator(TEXT("SPOperator"));
	const FPrimaryAssetType Weapon(TEXT("SPWeapon"));
	const FPrimaryAssetType Map(TEXT("SPMap"));
	const FPrimaryAssetType MatchRules(TEXT("SPMatchRules"));
}

FPrimaryAssetId USPOperatorData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(SPAssetTypes::Operator, GetFName());
}

FPrimaryAssetId USPWeaponData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(SPAssetTypes::Weapon, GetFName());
}

FPrimaryAssetId USPMapData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(SPAssetTypes::Map, GetFName());
}

FPrimaryAssetId USPMatchRules::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(SPAssetTypes::MatchRules, GetFName());
}

#if WITH_EDITOR
EDataValidationResult USPDefinition::IsDataValid(FDataValidationContext& Context) const
{
	EDataValidationResult Result = Super::IsDataValid(Context);
	if (DisplayName.IsEmpty())
	{
		Context.AddError(LOCTEXT("NoName", "DisplayName is empty."));
		Result = EDataValidationResult::Invalid;
	}
	return Result;
}

EDataValidationResult USPWeaponData::IsDataValid(FDataValidationContext& Context) const
{
	EDataValidationResult Result = Super::IsDataValid(Context);
	if (Damage.FalloffEnd <= Damage.FalloffStart)
	{
		Context.AddError(LOCTEXT("BadFalloff", "FalloffEnd must be larger than FalloffStart."));
		Result = EDataValidationResult::Invalid;
	}
	if (Mesh.IsNull())
	{
		Context.AddWarning(LOCTEXT("NoWeaponMesh", "No weapon mesh yet."));
	}
	return Result;
}

EDataValidationResult USPMapData::IsDataValid(FDataValidationContext& Context) const
{
	EDataValidationResult Result = Super::IsDataValid(Context);
	if (World.IsNull())
	{
		Context.AddError(LOCTEXT("NoWorld", "World is not set, so this map cannot be started."));
		Result = EDataValidationResult::Invalid;
	}
	return Result;
}

EDataValidationResult USPMatchRules::IsDataValid(FDataValidationContext& Context) const
{
	EDataValidationResult Result = Super::IsDataValid(Context);
	if (KillLimit <= 0 && TimeLimit <= 0.f)
	{
		Context.AddError(LOCTEXT("NoEnd", "Set a kill limit or a time limit, otherwise the match never ends."));
		Result = EDataValidationResult::Invalid;
	}
	return Result;
}
#endif

#undef LOCTEXT_NAMESPACE

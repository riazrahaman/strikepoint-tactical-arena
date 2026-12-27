// Home screen, laid out after the Strikepoint menu sheet: tabs on top, PLAY and sections on the left,
// match card beside them, the operator and the ship on the right.
#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SCompoundWidget.h"

class ASPMenuOperator;
class SWidgetSwitcher;
class UTexture2D;
class USPAccountSubsystem;
class USPCatalogSubsystem;
class USPDefinition;

class SSPHomeScreen : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSPHomeScreen) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UWorld>, World)
		SLATE_ARGUMENT(TWeakObjectPtr<ASPMenuOperator>, Operator)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
		FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	enum EPage : int32 { Home, Operators, Weapons, Maps, BattlePass, Store, Leaderboards, Settings, PageCount };

	TSharedRef<SWidget> BuildTopBar();
	TSharedRef<SWidget> BuildAccountCard();
	TSharedRef<SWidget> BuildSections();
	TSharedRef<SWidget> BuildMatchCard();
	TSharedRef<SWidget> BuildSquad();
	TSharedRef<SWidget> BuildNews();
	TSharedRef<SWidget> BuildSignIn();

	TSharedRef<SWidget> BuildHome();
	TSharedRef<SWidget> BuildOperators();
	TSharedRef<SWidget> BuildWeapons();
	TSharedRef<SWidget> BuildMaps();
	TSharedRef<SWidget> BuildRecord();
	TSharedRef<SWidget> BuildSettings();
	TSharedRef<SWidget> BuildLater(const FText& Text);

	/** A page with a title over a wide panel. */
	TSharedRef<SWidget> Page(const FText& Title, const TSharedRef<SWidget>& Content);
	TSharedRef<SWidget> Tab(const FText& Name, EPage Target);
	TSharedRef<SWidget> SectionButton(const FText& Name, const TAttribute<FText>& Detail, EPage Target);
	TSharedRef<SWidget> MapPicture(float Height);
	TSharedRef<SWidget> ChoiceCard(const USPDefinition* Item, const FText& Detail, TFunction<bool()> IsChosen, TFunction<void()> Choose);

	void Go(EPage Target);
	FReply Start();
	bool CanStart() const;
	const FSlateBrush* GetMapBrush() const;

	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<USPCatalogSubsystem> Catalog;
	TWeakObjectPtr<USPAccountSubsystem> Account;
	TSharedPtr<SWidgetSwitcher> Pages;
	EPage Current = Home;
	bool bStarting = false;

	mutable TStrongObjectPtr<UTexture2D> MapTexture;
	mutable FSlateBrush MapBrush;
};

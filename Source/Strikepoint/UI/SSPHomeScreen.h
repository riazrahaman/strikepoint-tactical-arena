// Home screen, a live copy of the Strikepoint menu sheet. Every position is in the sheet's own pixels (1280 x 720).
#pragma once

#include "CoreMinimal.h"
#include "UObject/StrongObjectPtr.h"
#include "Widgets/SCompoundWidget.h"

class SConstraintCanvas;
class SWidgetSwitcher;
class UTexture2D;
class USPAccountSubsystem;
class USPCatalogSubsystem;
class USPDefinition;
class USPMapData;
struct FSPOperatorSkin;

class SSPHomeScreen : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSPHomeScreen) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UWorld>, World)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);

private:
	enum EPage : int32 { Home, Operators, Weapons, Maps, BattlePass, Store, Leaderboards, Settings, Friends, Inbox, PageCount };

	/** A picture kept in memory with the brush that draws it. */
	struct FPicture
	{
		TStrongObjectPtr<UTexture2D> Texture;
		FSlateBrush Brush;
	};

	// Parts of the sheet. Each adds itself to the canvas at its place.
	void AddTopBar(SConstraintCanvas& Canvas);
	void AddSections(SConstraintCanvas& Canvas);
	void AddMatchCard(SConstraintCanvas& Canvas);
	void AddSquad(SConstraintCanvas& Canvas);

	/** Arrows for the operator and a button for each skin, at the feet of the figure. Shown on every page. */
	void AddWardrobe(SConstraintCanvas& Canvas);
	const FSPOperatorSkin* GetSkin(int32 Index) const;
	const FSlateBrush* GetHeroBrush() const;
	void AddFooter(SConstraintCanvas& Canvas);

	void AddTab(SConstraintCanvas& Canvas, float X, float Width, const FText& Name, EPage Target);
	void AddSquareButton(SConstraintCanvas& Canvas, float X, const FString& Icon, const FText& Hint, EPage Target);

	TSharedRef<SWidget> BuildSignIn();
	TSharedRef<SWidget> BuildOperators();
	TSharedRef<SWidget> BuildWeapons();
	TSharedRef<SWidget> BuildMaps();
	TSharedRef<SWidget> BuildRecord();
	TSharedRef<SWidget> BuildSettings();
	TSharedRef<SWidget> BuildNote(const FText& Title, const FText& Text);

	/** A page with a title, in the space of the left button column and the match card. */
	TSharedRef<SWidget> Page(const FText& Title, const TSharedRef<SWidget>& Content);
	TSharedRef<SWidget> MapPicture();
	TSharedRef<SWidget> MapButton(int32 Place);
	TSharedRef<SWidget> ChoiceCard(const USPDefinition* Item, const FText& Detail, TFunction<bool()> IsChosen, TFunction<void()> Choose);

	void Go(EPage Target);
	FReply Start();
	bool CanStart() const;

	/** The maps that are not selected, in menu order. The card has a button for two of them. */
	USPMapData* GetOtherMap(int32 Place) const;

	const FSlateBrush* GetPicture(UTexture2D* Texture) const;
	const FSlateBrush* GetPicture(const TCHAR* Name) const;
	const FSlateBrush* GetMapBrush() const;

	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<USPCatalogSubsystem> Catalog;
	TWeakObjectPtr<USPAccountSubsystem> Account;
	TSharedPtr<SWidgetSwitcher> Pages;
	EPage Current = Home;
	bool bStarting = false;

	mutable TMap<UTexture2D*, TUniquePtr<FPicture>> Pictures;
};

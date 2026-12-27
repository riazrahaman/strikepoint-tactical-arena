#include "UI/SSPHomeScreen.h"

#include "Account/SPAccountSubsystem.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Lobby/SPMenuOperator.h"
#include "Rendering/DrawElements.h"
#include "UI/SPStyle.h"
#include "UI/SSPSettingsPanel.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "SPHome"

namespace
{
	// The sheet is 1280 x 720 and so are all sizes here. The scale box fits them to any window.
	constexpr float SheetWidth = 1280.f, SheetHeight = 720.f;
	constexpr float LeftWidth = 282.f, CardWidth = 330.f, Gap = 20.f;

	TSharedRef<STextBlock> Label(const TAttribute<FText>& Text, const FSlateFontInfo& Font, const TAttribute<FSlateColor>& Color = FSlateColor(SPStyle::Text))
	{
		return SNew(STextBlock).Text(Text).Font(Font).ColorAndOpacity(Color);
	}

	TSharedRef<STextBlock> Paragraph(const TAttribute<FText>& Text, int32 Size = 14, const FLinearColor& Color = SPStyle::Quiet)
	{
		return SNew(STextBlock).Text(Text).Font(SPStyle::Regular(Size)).ColorAndOpacity(Color).AutoWrapText(true);
	}

	TSharedRef<SWidget> Panel(const TSharedRef<SWidget>& Content, const FMargin& Padding = FMargin(16))
	{
		return SNew(SBorder).BorderImage(SPStyle::Card()).Padding(Padding)[Content];
	}

	TSharedRef<SWidget> Stat(const FText& Name, float Share)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(74)[Label(Name, SPStyle::Regular(12), FSlateColor(SPStyle::Quiet))]]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
			[
				SNew(SBox).HeightOverride(4)
				[
					SNew(SProgressBar).BackgroundImage(SPStyle::White()).FillImage(SPStyle::White())
					.BorderPadding(FVector2D::ZeroVector).Percent(FMath::Clamp(Share, 0.f, 1.f)).FillColorAndOpacity(SPStyle::Cyan)
				]
			];
	}
}

void SSPHomeScreen::Construct(const FArguments& Args)
{
	World = Args._World;
	UGameInstance* Game = World->GetGameInstance();
	Catalog = Game->GetSubsystem<USPCatalogSubsystem>();
	Account = Game->GetSubsystem<USPAccountSubsystem>();
	Catalog->EnsureReady();

	SAssignNew(Pages, SWidgetSwitcher);
	Pages->AddSlot(Home)[BuildHome()];
	Pages->AddSlot(Operators)[BuildOperators()];
	Pages->AddSlot(Weapons)[BuildWeapons()];
	Pages->AddSlot(Maps)[BuildMaps()];
	Pages->AddSlot(BattlePass)[BuildLater(LOCTEXT("PassLater", "The battle pass is not part of this version. Everything in the game is unlocked."))];
	Pages->AddSlot(Store)[BuildLater(LOCTEXT("StoreLater", "There is no store in this version, and nothing to buy."))];
	Pages->AddSlot(Leaderboards)[BuildRecord()];
	Pages->AddSlot(Settings)[BuildSettings()];

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()
		[
			// Off until someone is chosen, so the keyboard can't reach the menu behind the sign-in
			SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
			.IsEnabled_Lambda([this] { return Account.IsValid() && Account->IsReadyToPlay(); })
			[
				SNew(SBox).WidthOverride(SheetWidth).HeightOverride(SheetHeight)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(34, 28, 34, 0)[BuildTopBar()]
					+ SVerticalBox::Slot().FillHeight(1.f).Padding(34, 48, 34, 28)[Pages.ToSharedRef()]
				]
			]
		]
		+ SOverlay::Slot()[BuildSignIn()]
	];
}

int32 SSPHomeScreen::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
	FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	// Darkens the left side so text reads over the sea, and fades out towards the operator
	const FVector2D Size(Geometry.GetLocalSize());
	const FLinearColor Dark(0.004f, 0.009f, 0.013f, 0.62f);
	const TArray<FSlateGradientStop> Stops = {
		FSlateGradientStop(FVector2D::ZeroVector, Dark),
		FSlateGradientStop(FVector2D(Size.X * 0.42, 0), Dark),
		FSlateGradientStop(FVector2D(Size.X * 0.66, 0), Dark.CopyWithNewOpacity(0.f)),
		FSlateGradientStop(FVector2D(Size.X, 0), Dark.CopyWithNewOpacity(0.f)) };
	FSlateDrawElement::MakeGradient(Out, Layer, Geometry.ToPaintGeometry(), Stops, Orient_Vertical);
	return SCompoundWidget::OnPaint(Args, Geometry, Clip, Out, Layer + 1, Style, bEnabled);
}

void SSPHomeScreen::Go(EPage Target)
{
	Current = Target;
	Pages->SetActiveWidgetIndex(Target);
}

// ------------------------------------------------------------------ top bar

TSharedRef<SWidget> SSPHomeScreen::BuildTopBar()
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()
		[
			SNew(SBox).WidthOverride(286)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Label(LOCTEXT("Logo1", "STRIKEPOINT:"), SPStyle::Bold(23, 20))]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, -6, 0, 0)[Label(LOCTEXT("Logo2", "TACTICAL ARENA"), SPStyle::Bold(17, 20), FSlateColor(SPStyle::Cyan))]
			]
		]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabHome", "HOME"), Home)]
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabOps", "OPERATORS"), Operators)]
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabWeapons", "WEAPONS"), Weapons)]
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabMaps", "MAPS"), Maps)]
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabPass", "BATTLE PASS"), BattlePass)]
			+ SHorizontalBox::Slot().AutoWidth()[Tab(LOCTEXT("TabStore", "STORE"), Store)]
		]
		+ SHorizontalBox::Slot().FillWidth(1.f)[SNullWidget::NullWidget]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[BuildAccountCard()]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(8, 0, 0, 0)
		[
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(14, 9))
			.OnClicked_Lambda([this] { Go(Settings); return FReply::Handled(); })
			[Label(LOCTEXT("SettingsButton", "SETTINGS"), SPStyle::Bold(12))]
		];
}

TSharedRef<SWidget> SSPHomeScreen::Tab(const FText& Name, EPage Target)
{
	auto IsHere = [this, Target] { return Current == Target; };
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SButton).ButtonStyle(&SPStyle::TabButton()).ContentPadding(FMargin(12, 8))
			.OnClicked_Lambda([this, Target] { Go(Target); return FReply::Handled(); })
			[
				Label(Name, SPStyle::Bold(13), TAttribute<FSlateColor>::CreateLambda([IsHere] { return FSlateColor(IsHere() ? FLinearColor::White : SPStyle::Text * 0.7f); }))
			]
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBox).HeightOverride(2)
			[
				SNew(SImage).Image(SPStyle::White()).ColorAndOpacity_Lambda([IsHere] { return FSlateColor(IsHere() ? FLinearColor::White : FLinearColor::Transparent); })
			]
		];
}

TSharedRef<SWidget> SSPHomeScreen::BuildAccountCard()
{
	return SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(12, 4))
		.ToolTipText(LOCTEXT("SwitchPlayer", "Switch player"))
		.OnClicked_Lambda([this] { Account->SignOut(); return FReply::Handled(); })
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
				[Label(TAttribute<FText>::CreateLambda([this] { return FText::FromString(Account->DisplayName); }), SPStyle::Bold(13))]
			+ SVerticalBox::Slot().AutoHeight()
			[
				Label(TAttribute<FText>::CreateLambda([this]
				{
					return FText::Format(LOCTEXT("Record", "{0} {0}|plural(one=win,other=wins), {1} {1}|plural(one=kill,other=kills)"), Account->Wins, Account->Kills);
				}), SPStyle::Regular(11), FSlateColor(SPStyle::Quiet))
			]
		];
}

// ------------------------------------------------------------------ home page

TSharedRef<SWidget> SSPHomeScreen::BuildHome()
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()
		[
			SNew(SBox).WidthOverride(LeftWidth)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[BuildSections()]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 16, 0, 0)[BuildNews()]
			]
		]
		+ SHorizontalBox::Slot().AutoWidth().Padding(Gap, 0, 0, 0)
		[
			SNew(SBox).WidthOverride(CardWidth)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[BuildMatchCard()]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 16, 0, 0)[BuildSquad()]
			]
		];
}

TSharedRef<SWidget> SSPHomeScreen::BuildSections()
{
	const TWeakObjectPtr<USPCatalogSubsystem> List = Catalog;
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBox).HeightOverride(92)
			[
				SNew(SButton).ButtonStyle(&SPStyle::ActionButton()).HAlign(HAlign_Center).VAlign(VAlign_Center)
				.IsEnabled_Lambda([this] { return CanStart(); })
				.OnClicked(this, &SSPHomeScreen::Start)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Label(LOCTEXT("Play", "PLAY"), SPStyle::Bold(28, 20), FSlateColor(SPStyle::Ink))]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, -6, 0, 0)[Label(LOCTEXT("PlayDetail", "AGAINST BOTS"), SPStyle::Bold(13), FSlateColor(SPStyle::Ink))]
				]
			]
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
		[
			SectionButton(LOCTEXT("Operators", "OPERATORS"), TAttribute<FText>::CreateLambda([List]
			{
				return FText::Format(LOCTEXT("OperatorCount", "{0} ready"), List->Operators.Num());
			}), Operators)
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SectionButton(LOCTEXT("Loadout", "LOADOUT"), LOCTEXT("LoadoutDetail", "Weapons"), Weapons)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SectionButton(LOCTEXT("MapSelection", "MAP SELECTION"), FText::GetEmpty(), Maps)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SectionButton(LOCTEXT("Pass", "BATTLE PASS"), LOCTEXT("Later", "Later"), BattlePass)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SectionButton(LOCTEXT("Boards", "LEADERBOARDS"), LOCTEXT("YourRecord", "Your record"), Leaderboards)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)[SectionButton(LOCTEXT("StoreSection", "STORE"), LOCTEXT("Later", "Later"), Store)];
}

TSharedRef<SWidget> SSPHomeScreen::SectionButton(const FText& Name, const TAttribute<FText>& Detail, EPage Target)
{
	return SNew(SBox).HeightOverride(42)
		[
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).VAlign(VAlign_Center).ContentPadding(FMargin(16, 0))
			.OnClicked_Lambda([this, Target] { Go(Target); return FReply::Handled(); })
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)[Label(Name, SPStyle::Bold(15))]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(Detail, SPStyle::Regular(12), FSlateColor(SPStyle::Quiet))]
			]
		];
}

TSharedRef<SWidget> SSPHomeScreen::BuildMatchCard()
{
	const TSharedRef<SHorizontalBox> MapButtons = SNew(SHorizontalBox);
	for (int32 Index = 0; Index < Catalog->Maps.Num(); ++Index)
	{
		USPMapData* Map = Catalog->Maps[Index];
		const TWeakObjectPtr<USPCatalogSubsystem> List = Catalog;
		const TWeakObjectPtr<USPMapData> Item = Map;
		MapButtons->AddSlot().FillWidth(1.f).Padding(Index ? 6 : 0, 0, 0, 0)
		[
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).HAlign(HAlign_Center).ContentPadding(FMargin(2, 6))
			.IsEnabled(!Map->World.IsNull())
			.ToolTipText(Map->World.IsNull() ? LOCTEXT("MapLater", "This map is still being built") : FText::GetEmpty())
			.OnClicked_Lambda([List, Item] { List->SelectMap(Item.Get()); return FReply::Handled(); })
			[
				Label(Map->ShortName.ToUpper(), SPStyle::Bold(9), TAttribute<FSlateColor>::CreateLambda([List, Item]
				{
					return FSlateColor(List->SelectedMap == Item.Get() ? SPStyle::Amber : Item->World.IsNull() ? SPStyle::Quiet * 0.7f : SPStyle::Text);
				}))
			]
		];
	}

	return Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[Label(LOCTEXT("Next", "NEXT MATCH"), SPStyle::Bold(12), FSlateColor(SPStyle::Quiet))]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)[Label(LOCTEXT("Mode", "DEATHMATCH \u2022 FREE-FOR-ALL"), SPStyle::Bold(16))]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[Label(LOCTEXT("Rules", "FALL INTO WATER = RESPAWN  |  MOST KILLS WINS"), SPStyle::Bold(10), FSlateColor(SPStyle::Amber))]
		+ SVerticalBox::Slot().AutoHeight()[MapPicture(144)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8)[MapButtons]
		+ SVerticalBox::Slot().AutoHeight()
		[
			SNew(SBox).HeightOverride(66)
			[
				SNew(SButton).ButtonStyle(&SPStyle::ActionButton()).HAlign(HAlign_Center).VAlign(VAlign_Center)
				.IsEnabled_Lambda([this] { return CanStart(); })
				.OnClicked(this, &SSPHomeScreen::Start)
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Label(LOCTEXT("StartMatch", "START MATCH"), SPStyle::Bold(21, 10), FSlateColor(SPStyle::Ink))]
					+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, -4, 0, 0)
						[Label(TAttribute<FText>::CreateLambda([this] { return bStarting ? LOCTEXT("Loading", "LOADING") : LOCTEXT("Ready", "READY"); }), SPStyle::Bold(11), FSlateColor(SPStyle::Ink))]
				]
			]
		]);
}

TSharedRef<SWidget> SSPHomeScreen::MapPicture(float Height)
{
	return SNew(SBox).HeightOverride(Height)
		[
			SNew(SOverlay)
			+ SOverlay::Slot()
				[SNew(SScaleBox).Stretch(EStretch::ScaleToFill).Clipping(EWidgetClipping::ClipToBounds)[SNew(SImage).Image(this, &SSPHomeScreen::GetMapBrush)]]
			+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(10, 6)
			[
				SNew(STextBlock).Font(SPStyle::Bold(14)).ColorAndOpacity(SPStyle::Text)
				.ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.8f))
				.Text_Lambda([this] { return Catalog->SelectedMap ? Catalog->SelectedMap->DisplayName.ToUpper() : FText::GetEmpty(); })
			]
		];
}

const FSlateBrush* SSPHomeScreen::GetMapBrush() const
{
	UTexture2D* Wanted = Catalog.IsValid() && Catalog->SelectedMap ? Catalog->SelectedMap->Thumbnail.LoadSynchronous() : nullptr;
	if (!Wanted)
	{
		return SPStyle::Card();
	}
	if (MapTexture.Get() != Wanted)
	{
		MapTexture.Reset(Wanted);
		MapBrush.SetResourceObject(Wanted);
		MapBrush.ImageSize = FVector2f(Wanted->GetSizeX(), Wanted->GetSizeY());
	}
	return &MapBrush;
}

TSharedRef<SWidget> SSPHomeScreen::BuildSquad()
{
	return Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[Label(LOCTEXT("Squad", "SQUAD (1 / 4)"), SPStyle::Bold(14))]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
			[Paragraph(LOCTEXT("SquadLater", "Playing with friends comes with online play. Until then, five bots fill the match."), 12)]);
}

TSharedRef<SWidget> SSPHomeScreen::BuildNews()
{
	return Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[Label(LOCTEXT("News", "NEWS"), SPStyle::Bold(12), FSlateColor(SPStyle::Quiet))]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)[Label(LOCTEXT("NewsTitle", "CARGO SHIP ARENA IS OPEN"), SPStyle::Bold(13))]
		+ SVerticalBox::Slot().AutoHeight()[Paragraph(LOCTEXT("NewsText", "Shoot someone just before they fall in and the kill is yours."), 12)]);
}

// ------------------------------------------------------------------ other pages

TSharedRef<SWidget> SSPHomeScreen::Page(const FText& Title, const TSharedRef<SWidget>& Content)
{
	return SNew(SBox).WidthOverride(LeftWidth + Gap + CardWidth).HAlign(HAlign_Left)
		[
			SNew(SBox).WidthOverride(LeftWidth + Gap + CardWidth)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[Label(Title, SPStyle::Bold(26))]
				+ SVerticalBox::Slot().FillHeight(1.f)[SNew(SScrollBox) + SScrollBox::Slot()[Content]]
				+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 14, 0, 0)
				[
					SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(20, 8))
					.OnClicked_Lambda([this] { Go(Home); return FReply::Handled(); })
					[Label(LOCTEXT("Back", "BACK"), SPStyle::Bold(13))]
				]
			]
		];
}

TSharedRef<SWidget> SSPHomeScreen::ChoiceCard(const USPDefinition* Item, const FText& Detail, TFunction<bool()> IsChosen, TFunction<void()> Choose)
{
	return SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(16, 10))
		.OnClicked_Lambda([Choose] { Choose(); return FReply::Handled(); })
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Label(Item->DisplayName, SPStyle::Bold(17))]
				+ SVerticalBox::Slot().AutoHeight()[Label(Detail, SPStyle::Regular(13), FSlateColor(SPStyle::Quiet))]
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				Label(TAttribute<FText>::CreateLambda([IsChosen] { return IsChosen() ? LOCTEXT("Chosen", "EQUIPPED") : LOCTEXT("Choose", "CHOOSE"); }), SPStyle::Bold(12),
					TAttribute<FSlateColor>::CreateLambda([IsChosen] { return FSlateColor(IsChosen() ? SPStyle::Amber : SPStyle::Quiet); }))
			]
		];
}

TSharedRef<SWidget> SSPHomeScreen::BuildOperators()
{
	const TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	const TWeakObjectPtr<USPCatalogSubsystem> Choices = Catalog;
	for (USPOperatorData* Operator : Catalog->Operators)
	{
		const TWeakObjectPtr<USPOperatorData> Item = Operator;
		List->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
		[
			ChoiceCard(Operator, Operator->RoleName, [Choices, Item] { return Choices->SelectedOperator == Item.Get(); },
				[Choices, Item] { Choices->SelectOperator(Item.Get()); })
		];
	}
	List->AddSlot().AutoHeight().Padding(0, 6)
		[Paragraph(LOCTEXT("OperatorsNote", "Operators differ in looks only. Health, speed and size are the same for everyone."))];
	return Page(LOCTEXT("OperatorsTitle", "OPERATORS"), List);
}

TSharedRef<SWidget> SSPHomeScreen::BuildWeapons()
{
	const TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	const TWeakObjectPtr<USPCatalogSubsystem> Choices = Catalog;
	for (USPWeaponData* Weapon : Catalog->Weapons)
	{
		const TWeakObjectPtr<USPWeaponData> Item = Weapon;
		const FSPDamageModel& Damage = Weapon->Damage;
		const FText Detail = FText::Format(LOCTEXT("WeaponDetail", "{0} \u00b7 {1} rounds"),
			Weapon->Slot == ESPWeaponSlot::Primary ? LOCTEXT("Primary", "Primary") : LOCTEXT("Secondary", "Secondary"), Weapon->MagazineSize);
		List->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
		[
			ChoiceCard(Weapon, Detail, [Choices, Item] { return Choices->SelectedPrimary == Item.Get() || Choices->SelectedSecondary == Item.Get(); },
				[Choices, Item] { Choices->SelectWeapon(Item.Get()); })
		];
		List->AddSlot().AutoHeight().Padding(17, 2, 17, 14)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()[Stat(LOCTEXT("Damage", "Damage"), Damage.BaseDamage * Damage.PelletsPerShot / 120.f)]
			+ SVerticalBox::Slot().AutoHeight()[Stat(LOCTEXT("FireRate", "Fire rate"), Weapon->RoundsPerMinute / 900.f)]
			+ SVerticalBox::Slot().AutoHeight()[Stat(LOCTEXT("Range", "Range"), Damage.FalloffEnd / 8000.f)]
			+ SVerticalBox::Slot().AutoHeight()[Stat(LOCTEXT("Accuracy", "Accuracy"), 1.f - Weapon->Handling.AimSpread / 4.f)]
		];
	}
	return Page(LOCTEXT("WeaponsTitle", "LOADOUT"), List);
}

TSharedRef<SWidget> SSPHomeScreen::BuildMaps()
{
	const TSharedRef<SVerticalBox> List = SNew(SVerticalBox);
	List->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[MapPicture(220)];
	const TWeakObjectPtr<USPCatalogSubsystem> Choices = Catalog;
	for (USPMapData* Map : Catalog->Maps)
	{
		const TWeakObjectPtr<USPMapData> Item = Map;
		const bool bBuilt = !Map->World.IsNull();
		const TSharedRef<SWidget> Card = ChoiceCard(Map, bBuilt ? Map->Description : LOCTEXT("MapLater", "This map is still being built"),
			[Choices, Item] { return Choices->SelectedMap == Item.Get(); }, [Choices, Item] { Choices->SelectMap(Item.Get()); });
		Card->SetEnabled(bBuilt);
		List->AddSlot().AutoHeight().Padding(0, 0, 0, 8)[Card];
	}
	return Page(LOCTEXT("MapsTitle", "MAP SELECTION"), List);
}

TSharedRef<SWidget> SSPHomeScreen::BuildRecord()
{
	auto Line = [](const FText& Name, TFunction<FText()> Value) -> TSharedRef<SWidget>
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f)[Label(Name, SPStyle::Regular(16), FSlateColor(SPStyle::Quiet))]
			+ SHorizontalBox::Slot().AutoWidth()[Label(TAttribute<FText>::CreateLambda(Value), SPStyle::Bold(18))];
	};
	const TWeakObjectPtr<USPAccountSubsystem> Me = Account;
	return Page(LOCTEXT("RecordTitle", "YOUR RECORD"), Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)[Line(LOCTEXT("Matches", "Matches"), [Me] { return FText::AsNumber(Me->Matches); })]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)[Line(LOCTEXT("Wins", "Wins"), [Me] { return FText::AsNumber(Me->Wins); })]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)[Line(LOCTEXT("KillsTotal", "Kills"), [Me] { return FText::AsNumber(Me->Kills); })]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)
			[Paragraph(LOCTEXT("RecordNote", "Kept on this PC. Shared leaderboards need an online service and are not in this version."))]));
}

TSharedRef<SWidget> SSPHomeScreen::BuildSettings()
{
	return Page(LOCTEXT("SettingsTitle", "SETTINGS"), Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight()[SNew(SSPSettingsPanel).Account(Account)]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 20, 0, 0)
		[
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(20, 8))
			.OnClicked_Lambda([this]
			{
				UKismetSystemLibrary::QuitGame(World.Get(), World->GetFirstPlayerController(), EQuitPreference::Quit, false);
				return FReply::Handled();
			})
			[Label(LOCTEXT("Quit", "QUIT GAME"), SPStyle::Bold(13))]
		]));
}

TSharedRef<SWidget> SSPHomeScreen::BuildLater(const FText& Text)
{
	return Page(LOCTEXT("LaterTitle", "NOT YET"), Panel(Paragraph(Text, 16, SPStyle::Text)));
}

// ------------------------------------------------------------------ sign-in

TSharedRef<SWidget> SSPHomeScreen::BuildSignIn()
{
	auto IsBusy = [this] { return Account->State == ESPSignInState::WaitingForBrowser || Account->State == ESPSignInState::Finishing; };
	return SNew(SBorder).BorderImage(SPStyle::White()).BorderBackgroundColor(FLinearColor(0.003f, 0.007f, 0.01f, 0.86f))
		.HAlign(HAlign_Center).VAlign(VAlign_Center)
		.Visibility_Lambda([this] { return Account.IsValid() && !Account->IsReadyToPlay() ? EVisibility::Visible : EVisibility::Collapsed; })
		[
			SNew(SBox).WidthOverride(420)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight()[Label(LOCTEXT("Who", "Who is playing?"), SPStyle::Bold(30))]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 22)
				[
					Paragraph(TAttribute<FText>::CreateLambda([this]
					{
						switch (Account->State)
						{
						case ESPSignInState::WaitingForBrowser: return LOCTEXT("Waiting", "Finish signing in with Google in your browser, then come back here.");
						case ESPSignInState::Finishing: return LOCTEXT("Finishing", "Getting your name from Google.");
						case ESPSignInState::Failed: return Account->Problem;
						default: return LOCTEXT("Why", "Your first name is shown to other players. Your record stays on this PC either way.");
						}
					}), 16)
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SButton).ButtonStyle(&SPStyle::ActionButton()).HAlign(HAlign_Center).ContentPadding(FMargin(0, 13))
					.Visibility_Lambda([this, IsBusy] { return Account->HasGoogleSetup() && !IsBusy() ? EVisibility::Visible : EVisibility::Collapsed; })
					.OnClicked_Lambda([this] { Account->SignInWithGoogle(); return FReply::Handled(); })
					[Label(LOCTEXT("Google", "Sign in with Google"), SPStyle::Bold(17), FSlateColor(SPStyle::Ink))]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 0)
				[
					SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).HAlign(HAlign_Center).ContentPadding(FMargin(0, 13))
					.OnClicked_Lambda([this, IsBusy]
					{
						IsBusy() ? Account->CancelSignIn() : Account->PlayAsGuest();
						return FReply::Handled();
					})
					[Label(TAttribute<FText>::CreateLambda([IsBusy] { return IsBusy() ? LOCTEXT("Cancel", "Cancel") : LOCTEXT("Guest", "Play as guest"); }), SPStyle::Bold(17))]
				]
			]
		];
}

// ------------------------------------------------------------------ start

bool SSPHomeScreen::CanStart() const
{
	return !bStarting && Catalog.IsValid() && Catalog->SelectedMap && !Catalog->SelectedMap->World.IsNull();
}

FReply SSPHomeScreen::Start()
{
	bStarting = Catalog->StartMatch();
	return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE

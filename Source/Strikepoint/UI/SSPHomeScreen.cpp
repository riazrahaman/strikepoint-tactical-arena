#include "UI/SSPHomeScreen.h"

#include "Account/SPAccountSubsystem.h"
#include "Core/SPSettings.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Kismet/KismetSystemLibrary.h"
#include "UI/SPStyle.h"
#include "UI/SSPSettingsPanel.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SConstraintCanvas.h"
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
	// The sheet's size. The scale box fits it to any window.
	constexpr float SheetWidth = 1280.f, SheetHeight = 720.f;

	TSharedRef<STextBlock> Label(const TAttribute<FText>& Text, const FSlateFontInfo& Font, const TAttribute<FSlateColor>& Color = FSlateColor(SPStyle::Text))
	{
		return SNew(STextBlock).Text(Text).Font(Font).ColorAndOpacity(Color);
	}

	TSharedRef<STextBlock> Paragraph(const TAttribute<FText>& Text, float Size = 14.f, const FLinearColor& Color = SPStyle::Quiet)
	{
		return SNew(STextBlock).Text(Text).Font(SPStyle::Regular(Size)).ColorAndOpacity(Color).AutoWrapText(true);
	}

	TSharedRef<SWidget> Panel(const TSharedRef<SWidget>& Content, const FMargin& Padding = FMargin(16))
	{
		return SNew(SBorder).BorderImage(SPStyle::Card()).Padding(Padding)[Content];
	}

	TSharedRef<SWidget> Block(const FLinearColor& Color)
	{
		return SNew(SImage).Image(SPStyle::White()).ColorAndOpacity(Color);
	}

	TSharedRef<SWidget> IconImage(const FString& Name, const TAttribute<FSlateColor>& Color = FSlateColor(SPStyle::Text))
	{
		return SNew(SImage).Image(SPStyle::Icon(Name)).ColorAndOpacity(Color);
	}

	TSharedRef<SWidget> Stat(const FText& Name, float Share)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(74)[Label(Name, SPStyle::Regular(12), FSlateColor(SPStyle::Quiet))]]
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
			[
				SNew(SBox).HeightOverride(4)
				[
					SNew(SProgressBar).BackgroundImage(SPStyle::Card()).FillImage(SPStyle::White())
					.BorderPadding(FVector2D::ZeroVector).Percent(FMath::Clamp(Share, 0.f, 1.f)).FillColorAndOpacity(SPStyle::Cyan)
				]
			];
	}

	/** Puts a widget at a rectangle of the sheet. */
	void Put(SConstraintCanvas& Canvas, float X, float Y, float Width, float Height, const TSharedRef<SWidget>& Widget)
	{
		Canvas.AddSlot().Anchors(FAnchors(0.f)).Alignment(FVector2D::ZeroVector).Offset(FMargin(X, Y, Width, Height))[Widget];
	}

	/** Puts text with its middle line at Y. Side: 0 starts at X, 0.5 is centred on X, 1 ends at X. */
	void PutText(SConstraintCanvas& Canvas, float X, float Y, const TSharedRef<SWidget>& Text, float Side = 0.f)
	{
		Text->SetVisibility(EVisibility::HitTestInvisible);
		Canvas.AddSlot().Anchors(FAnchors(0.f)).Alignment(FVector2D(Side, 0.5)).Offset(FMargin(X, Y, 0, 0)).AutoSize(true)[Text];
	}

	/** The bright corner marks on the match and squad cards. */
	void PutCorners(SConstraintCanvas& Canvas, float X, float Y, float Width, float Height)
	{
		constexpr float Long = 12.f, Thin = 2.f;
		for (const float Left : { X, X + Width - Long })
		{
			for (const float Top : { Y, Y + Height - Thin })
			{
				Put(Canvas, Left, Top, Long, Thin, Block(SPStyle::Quiet));
			}
		}
		for (const float Left : { X, X + Width - Thin })
		{
			for (const float Top : { Y, Y + Height - Long })
			{
				Put(Canvas, Left, Top, Thin, Long, Block(SPStyle::Quiet));
			}
		}
	}
}

void SSPHomeScreen::Construct(const FArguments& Args)
{
	World = Args._World;
	UGameInstance* Game = World->GetGameInstance();
	Catalog = Game->GetSubsystem<USPCatalogSubsystem>();
	Account = Game->GetSubsystem<USPAccountSubsystem>();
	Catalog->EnsureReady();

	const TSharedRef<SConstraintCanvas> Sheet = SNew(SConstraintCanvas);
	AddSections(*Sheet);
	AddMatchCard(*Sheet);
	AddSquad(*Sheet);

	SAssignNew(Pages, SWidgetSwitcher);
	Pages->AddSlot(Home)[Sheet];
	Pages->AddSlot(Operators)[BuildOperators()];
	Pages->AddSlot(Weapons)[BuildWeapons()];
	Pages->AddSlot(Maps)[BuildMaps()];
	Pages->AddSlot(BattlePass)[BuildNote(LOCTEXT("PassTitle", "BATTLE PASS"), LOCTEXT("PassNote", "The battle pass has no rewards yet. Everything in the game is unlocked."))];
	Pages->AddSlot(Store)[BuildNote(LOCTEXT("StoreTitle", "STORE"), LOCTEXT("StoreNote", "The store is empty. You earn credits by playing, and nothing costs real money."))];
	Pages->AddSlot(Leaderboards)[BuildRecord()];
	Pages->AddSlot(Settings)[BuildSettings()];
	Pages->AddSlot(Friends)[BuildNote(LOCTEXT("SquadTitle", "SQUAD"), LOCTEXT("SquadNote", "Playing with friends needs online play, which is not in the game yet. Until then, five bots fill the match."))];
	Pages->AddSlot(Inbox)[BuildNote(LOCTEXT("InboxTitle", "MESSAGES"), LOCTEXT("InboxNote", "No messages."))];

	const TSharedRef<SConstraintCanvas> Frame = SNew(SConstraintCanvas);
	AddTopBar(*Frame);
	AddFooter(*Frame);
	AddWardrobe(*Frame);

	// The figure is part of the scene, so it grows with the backdrop and not with the menu
	const TSharedRef<SConstraintCanvas> Scene = SNew(SConstraintCanvas);
	Put(*Scene, 0, 0, SheetWidth, SheetHeight, SNew(SImage).Image(GetPicture(TEXT("T_Home_Backdrop"))));
	Put(*Scene, 668, 80, 560, 640, SNew(SImage).Image(this, &SSPHomeScreen::GetHeroBrush));

	ChildSlot
	[
		SNew(SOverlay)
		+ SOverlay::Slot()[SNew(SScaleBox).Stretch(EStretch::ScaleToFill)[SNew(SBox).WidthOverride(SheetWidth).HeightOverride(SheetHeight)[Scene]]]
		+ SOverlay::Slot()
		[
			// Off until someone is chosen, so the keyboard can't reach the menu behind the sign-in
			SNew(SScaleBox).Stretch(EStretch::ScaleToFit)
			.IsEnabled_Lambda([this] { return Account.IsValid() && Account->IsReadyToPlay(); })
			[
				SNew(SBox).WidthOverride(SheetWidth).HeightOverride(SheetHeight)
				[
					SNew(SOverlay)
					+ SOverlay::Slot()[Pages.ToSharedRef()]
					+ SOverlay::Slot()[Frame]
				]
			]
		]
		+ SOverlay::Slot()[BuildSignIn()]
	];
	Frame->SetVisibility(EVisibility::SelfHitTestInvisible);
}

void SSPHomeScreen::Go(EPage Target)
{
	Current = Target;
	Pages->SetActiveWidgetIndex(Target);
}

// ------------------------------------------------------------------ pictures

const FSlateBrush* SSPHomeScreen::GetPicture(UTexture2D* Texture) const
{
	if (!Texture)
	{
		return SPStyle::Card();
	}
	TUniquePtr<FPicture>& Picture = Pictures.FindOrAdd(Texture);
	if (!Picture)
	{
		Picture = MakeUnique<FPicture>();
		Picture->Texture.Reset(Texture);
		Picture->Brush.SetResourceObject(Texture);
		Picture->Brush.ImageSize = FVector2f(Texture->GetImportedSize());      // right even while the editor still builds the texture
	}
	return &Picture->Brush;
}

const FSlateBrush* SSPHomeScreen::GetPicture(const TCHAR* Name) const
{
	return GetPicture(LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/Strikepoint/UI/Menu/%s.%s"), Name, Name)));
}

const FSlateBrush* SSPHomeScreen::GetMapBrush() const
{
	return GetPicture(Catalog.IsValid() && Catalog->SelectedMap ? Catalog->SelectedMap->Thumbnail.LoadSynchronous() : nullptr);
}

// ------------------------------------------------------------------ top bar and footer

void SSPHomeScreen::AddTopBar(SConstraintCanvas& Canvas)
{
	const TWeakObjectPtr<USPAccountSubsystem> Me = Account;
	Put(Canvas, 30, 28, 60, 60, IconImage(TEXT("Emblem"), FSlateColor(SPStyle::Cyan)));
	PutText(Canvas, 95, 47, Label(LOCTEXT("Logo1", "STRIKEPOINT:"), SPStyle::Bold(23.5f), FSlateColor(SPStyle::Cyan)));
	PutText(Canvas, 95, 71, Label(LOCTEXT("Logo2", "TACTICAL ARENA"), SPStyle::Bold(18.1f), FSlateColor(SPStyle::Cyan)));
	PutText(Canvas, 95, 91, Label(LOCTEXT("Season", "SEASON 01: FIRST STRIKE"), SPStyle::Regular(9.5f), FSlateColor(SPStyle::Quiet)));

	AddTab(Canvas, 328, 65, LOCTEXT("TabHome", "HOME"), Home);
	AddTab(Canvas, 398, 101, LOCTEXT("TabOps", "OPERATORS"), Operators);
	AddTab(Canvas, 506, 89, LOCTEXT("TabWeapons", "WEAPONS"), Weapons);
	AddTab(Canvas, 602, 62, LOCTEXT("TabMaps", "MAPS"), Maps);
	AddTab(Canvas, 671, 110, LOCTEXT("TabPass", "BATTLE PASS"), BattlePass);
	AddTab(Canvas, 788, 66, LOCTEXT("TabStore", "STORE"), Store);

	// Player card
	Put(Canvas, 885, 37, 228, 38,
		SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ToolTipText(LOCTEXT("SwitchPlayer", "Switch player"))
		.OnClicked_Lambda([Me] { Me->SignOut(); return FReply::Handled(); })[SNullWidget::NullWidget]);
	const TSharedRef<SWidget> Face = SNew(SImage).Image(GetPicture(TEXT("T_Home_Avatar")));
	Face->SetVisibility(EVisibility::HitTestInvisible);
	Put(Canvas, 886, 38, 36, 36, Face);
	PutText(Canvas, 930, 48, Label(TAttribute<FText>::CreateLambda([Me]
	{
		return FText::Format(LOCTEXT("PlayerName", "[OP] {0}"), FText::FromString(Me->DisplayName.ToUpper()));
	}), SPStyle::Bold(9.6f)));
	PutText(Canvas, 930, 63, Label(TAttribute<FText>::CreateLambda([Me]
	{
		return FText::Format(LOCTEXT("Level", "LVL {0}"), Me->GetLevel());
	}), SPStyle::Regular(9.5f), FSlateColor(SPStyle::Quiet)));
	const TSharedRef<SWidget> Shield = IconImage(TEXT("Rank"), FSlateColor(SPStyle::Amber));
	Shield->SetVisibility(EVisibility::HitTestInvisible);
	Put(Canvas, 980, 57, 12, 12, Shield);
	PutText(Canvas, 996, 63, Label(TAttribute<FText>::CreateLambda([Me] { return Me->GetRank(); }), SPStyle::SemiBold(9.7f), FSlateColor(SPStyle::Amber)));

	const auto AddCoins = [&Canvas](float Y, const TAttribute<FText>& Count, const FLinearColor& Color)
	{
		PutText(Canvas, 1104, Y, SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)[SNew(SBox).WidthOverride(11).HeightOverride(11)[IconImage(TEXT("Coin"), FSlateColor(Color))]]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(Count, SPStyle::Bold(9.8f), FSlateColor(Color))], 1.f);
	};
	AddCoins(48, TAttribute<FText>::CreateLambda([Me] { return FText::AsNumber(Me->GetCredits()); }), SPStyle::Text);
	AddCoins(63, FText::AsNumber(0), SPStyle::Amber);

	AddSquareButton(Canvas, 1121, TEXT("Plus"), LOCTEXT("HintStore", "Store"), Store);
	AddSquareButton(Canvas, 1165, TEXT("Mail"), LOCTEXT("HintInbox", "Messages"), Inbox);
	AddSquareButton(Canvas, 1210, TEXT("Gear"), LOCTEXT("HintSettings", "Settings"), Settings);
}

void SSPHomeScreen::AddTab(SConstraintCanvas& Canvas, float X, float Width, const FText& Name, EPage Target)
{
	const auto IsHere = [this, Target] { return Current == Target; };
	const TSharedRef<SWidget> Lit = SNew(SImage).Image(SPStyle::White())
		.ColorAndOpacity_Lambda([IsHere] { return FSlateColor(FLinearColor(0.5f, 0.6f, 0.65f, IsHere() ? 0.22f : 0.f)); });
	Lit->SetVisibility(EVisibility::HitTestInvisible);
	Put(Canvas, X, 37, Width, 37, Lit);
	Put(Canvas, X, 73, Width, 2, SNew(SImage).Image(SPStyle::White())
		.ColorAndOpacity_Lambda([IsHere] { return FSlateColor(IsHere() ? FLinearColor::White : FLinearColor::Transparent); }));
	Put(Canvas, X, 37, Width, 36,
		SNew(SButton).ButtonStyle(&SPStyle::TabButton()).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0))
		.OnClicked_Lambda([this, Target] { Go(Target); return FReply::Handled(); })
		[
			Label(Name, SPStyle::Bold(12.2f), TAttribute<FSlateColor>::CreateLambda([IsHere] { return FSlateColor(IsHere() ? FLinearColor::White : SPStyle::Text * 0.72f); }))
		]);
}

void SSPHomeScreen::AddSquareButton(SConstraintCanvas& Canvas, float X, const FString& Icon, const FText& Hint, EPage Target)
{
	Put(Canvas, X, 37, 36, 38,
		SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0)).ToolTipText(Hint)
		.OnClicked_Lambda([this, Target] { Go(Target); return FReply::Handled(); })
		[SNew(SBox).WidthOverride(20).HeightOverride(20)[IconImage(Icon)]]);
}

void SSPHomeScreen::AddFooter(SConstraintCanvas& Canvas)
{
	const TWeakObjectPtr<USPAccountSubsystem> Me = Account;
	Put(Canvas, 33, 680, 282, 26, Panel(SNullWidget::NullWidget, FMargin(0)));
	Put(Canvas, 42, 686, 15, 15, IconImage(TEXT("Chat")));
	PutText(Canvas, 63, 693, SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Label(TAttribute<FText>::CreateLambda([Me]
		{
			return FText::Format(LOCTEXT("ChatName", "[SQUAD] {0}"), FText::FromString(Me->DisplayName));
		}), SPStyle::Regular(9.4f), FSlateColor(SPStyle::Green))]
		+ SHorizontalBox::Slot().AutoWidth()[Label(LOCTEXT("ChatText", ": Ready up!"), SPStyle::Regular(9.4f))]);

	PutText(Canvas, 1246, 693, SNew(SHorizontalBox)
		.Visibility_Lambda([] { return GetDefault<USPSettings>()->SeasonEnd > FDateTime::UtcNow() ? EVisibility::HitTestInvisible : EVisibility::Collapsed; })
		+ SHorizontalBox::Slot().AutoWidth()[Label(LOCTEXT("SeasonEnds", "SEASON 1 ENDS IN: "), SPStyle::SemiBold(10.8f), FSlateColor(SPStyle::Text * 0.7f))]
		+ SHorizontalBox::Slot().AutoWidth()[Label(TAttribute<FText>::CreateLambda([]
		{
			const FTimespan Left = GetDefault<USPSettings>()->SeasonEnd - FDateTime::UtcNow();
			return FText::FromString(FString::Printf(TEXT("%02dD %02dH %02dM"), Left.GetDays(), Left.GetHours(), Left.GetMinutes()));
		}), SPStyle::Bold(10.8f))], 1.f);
}

// ------------------------------------------------------------------ left column

void SSPHomeScreen::AddSections(SConstraintCanvas& Canvas)
{
	// PLAY: the picture carries 14 px of glow on every side
	Put(Canvas, 19, 134, 311, 120, SNew(SImage).Image(GetPicture(TEXT("T_Button_Play"))));
	Put(Canvas, 33, 148, 283, 92, SNew(SButton).ButtonStyle(&SPStyle::ClearButton())
		.IsEnabled_Lambda([this] { return CanStart(); }).OnClicked(this, &SSPHomeScreen::Start)[SNullWidget::NullWidget]);
	PutText(Canvas, 174, 185, Label(LOCTEXT("Play", "PLAY"), SPStyle::Bold(27), FSlateColor(SPStyle::Ink)), 0.5f);
	PutText(Canvas, 174, 212, Label(LOCTEXT("PlayDetail", "MATCHMAKING"), SPStyle::Bold(13.9f), FSlateColor(SPStyle::Ink)), 0.5f);

	struct FSection
	{
		const TCHAR* Icon;
		FText Name;
		TAttribute<FText> Detail;
		EPage Target;
	};
	const TWeakObjectPtr<USPCatalogSubsystem> List = Catalog;
	const TWeakObjectPtr<USPAccountSubsystem> Me = Account;
	const FSection Sections[] = {
		{ TEXT("Operators"), LOCTEXT("Operators", "OPERATORS"), TAttribute<FText>::CreateLambda([List]
			{
				return FText::Format(LOCTEXT("OperatorCount", "({0}/6 UNLOCKED)"), List->Operators.Num());
			}), Operators },
		{ TEXT("Loadout"), LOCTEXT("Loadout", "LOADOUT"), LOCTEXT("LoadoutDetail", "(WEAPONS & GEAR)"), Weapons },
		{ TEXT("Map"), LOCTEXT("MapSelection", "MAP SELECTION"), FText::GetEmpty(), Maps },
		{ TEXT("BattlePass"), LOCTEXT("Pass", "BATTLE PASS"), TAttribute<FText>::CreateLambda([Me] { return FText::Format(LOCTEXT("PassLevel", "(LVL {0})"), Me->GetLevel()); }), BattlePass },
		{ TEXT("Leaderboards"), LOCTEXT("Boards", "LEADERBOARDS"), FText::GetEmpty(), Leaderboards },
		{ TEXT("Store"), LOCTEXT("StoreSection", "STORE"), FText::GetEmpty(), Store } };

	float Y = 250.f;
	for (const FSection& Section : Sections)
	{
		const EPage Target = Section.Target;
		Put(Canvas, 33, Y, 282, 41,
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).VAlign(VAlign_Center).ContentPadding(FMargin(13, 0, 12, 0))
			.OnClicked_Lambda([this, Target] { Go(Target); return FReply::Handled(); })
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(25).HeightOverride(25)[IconImage(Section.Icon)]]
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center).Padding(11, 0, 0, 0)[Label(Section.Name, SPStyle::Bold(14.1f))]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Label(Section.Detail, SPStyle::Regular(10.8f), FSlateColor(SPStyle::Quiet))]
			]);
		Y += 48.25f;
	}

	// News
	Put(Canvas, 33, 549, 282, 87, Panel(SNew(SImage).Image(GetPicture(TEXT("T_Home_News"))), FMargin(1)));
	Put(Canvas, 34, 550, 46, 21, Block(SPStyle::Header));
	PutText(Canvas, 41, 561, Label(LOCTEXT("News", "NEWS"), SPStyle::Bold(10.3f)));
	PutText(Canvas, 45, 588, Label(LOCTEXT("News1", "SEASON EVENT: CARGO SHIP ARENA LIVE!"), SPStyle::Bold(10.5f)));
	PutText(Canvas, 45, 605, Label(LOCTEXT("News2", "WATER HAZARD: FALL IN WATER = RESPAWN"), SPStyle::Regular(9.3f)));
	PutText(Canvas, 45, 619, Label(LOCTEXT("News3", "OBJECTIVE: MOST KILLS WINS"), SPStyle::Regular(9.3f)));
}

// ------------------------------------------------------------------ match card and squad

void SSPHomeScreen::AddMatchCard(SConstraintCanvas& Canvas)
{
	Put(Canvas, 335, 150, 304, 382, Panel(SNullWidget::NullWidget, FMargin(0)));
	Put(Canvas, 336, 151, 302, 32, Block(SPStyle::Header));
	PutCorners(Canvas, 335, 150, 304, 382);
	PutText(Canvas, 352, 167, Label(LOCTEXT("Current", "CURRENT MATCHMAKING"), SPStyle::SemiBold(11), FSlateColor(SPStyle::Text * 0.62f)));
	PutText(Canvas, 352, 205, Label(LOCTEXT("Mode", "DEATHMATCH \u2022 FREE-FOR-ALL"), SPStyle::Bold(16.8f)));

	Put(Canvas, 352, 222, 271, 19,
		SNew(SBorder).BorderImage(SPStyle::Card()).BorderBackgroundColor(FLinearColor(3.f, 2.f, 1.f)).HAlign(HAlign_Center).VAlign(VAlign_Center).Padding(0)
		[Label(LOCTEXT("Rules", "FALL INTO WATER = RESPAWN  |  MOST KILLS WINS"), SPStyle::SemiBold(9.5f), FSlateColor(SPStyle::Amber))]);

	Put(Canvas, 352, 255, 271, 143, MapPicture());
	Put(Canvas, 352, 407, 132, 26, MapButton(0));
	Put(Canvas, 491, 407, 132, 26, MapButton(1));

	// START MATCH: 12 px of glow on every side
	Put(Canvas, 340, 438, 295, 90, SNew(SImage).Image(GetPicture(TEXT("T_Button_Start"))));
	Put(Canvas, 352, 450, 271, 66, SNew(SButton).ButtonStyle(&SPStyle::ClearButton())
		.IsEnabled_Lambda([this] { return CanStart(); }).OnClicked(this, &SSPHomeScreen::Start)[SNullWidget::NullWidget]);
	PutText(Canvas, 487, 475, Label(LOCTEXT("StartMatch", "START MATCH"), SPStyle::Bold(20.8f), FSlateColor(SPStyle::Ink)), 0.5f);

	// Both states are always there, as on the sheet. The current one is solid, the other one faint.
	const auto State = [this](const TCHAR* Icon, const FText& Name, bool bWhenStarting) -> TSharedRef<SWidget>
	{
		const TAttribute<FSlateColor> Color = TAttribute<FSlateColor>::CreateLambda([this, bWhenStarting]
		{
			return FSlateColor(SPStyle::Ink.CopyWithNewOpacity(bStarting == bWhenStarting ? 1.f : 0.45f));
		});
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(12).HeightOverride(12)[IconImage(Icon, Color)]]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(5, 0, 0, 0)[Label(Name, SPStyle::SemiBold(9.6f), Color)];
	};
	PutText(Canvas, 487, 497, SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[State(TEXT("Clock"), LOCTEXT("Searching", "SEARCHING"), true)]
		+ SHorizontalBox::Slot().AutoWidth().Padding(15, 0, 0, 0)[State(TEXT("Target"), LOCTEXT("Ready", "READY"), false)], 0.5f);
}

TSharedRef<SWidget> SSPHomeScreen::MapPicture()
{
	return Panel(
		SNew(SOverlay)
		+ SOverlay::Slot()
			[SNew(SScaleBox).Stretch(EStretch::ScaleToFill).Clipping(EWidgetClipping::ClipToBounds)[SNew(SImage).Image(this, &SSPHomeScreen::GetMapBrush)]]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(7)
		[
			SNew(SBorder).BorderImage(SPStyle::White()).BorderBackgroundColor(FLinearColor(0.02f, 0.035f, 0.045f, 0.8f)).Padding(FMargin(6, 1))
			[Label(LOCTEXT("Selector", "MAP SELECTOR"), SPStyle::Bold(9.7f))]
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(8, 4)
		[
			SNew(STextBlock).Font(SPStyle::Bold(10.9f)).ColorAndOpacity(FLinearColor::White)
			.ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.8f))
			.Text_Lambda([this] { return Catalog->SelectedMap ? Catalog->SelectedMap->DisplayName.ToUpper() : FText::GetEmpty(); })
		], FMargin(1));
}

USPMapData* SSPHomeScreen::GetOtherMap(int32 Place) const
{
	for (USPMapData* Map : Catalog->Maps)
	{
		if (Map != Catalog->SelectedMap && Place-- == 0)
		{
			return Map;
		}
	}
	return nullptr;
}

TSharedRef<SWidget> SSPHomeScreen::MapButton(int32 Place)
{
	return SNew(SButton).ButtonStyle(Place == 0 ? &SPStyle::SelectedButton() : &SPStyle::MenuButton())
		.HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0))
		.OnClicked_Lambda([this, Place]
		{
			// A map that is still being built opens the map page, which says so
			USPMapData* Map = GetOtherMap(Place);
			Map && !Map->World.IsNull() ? Catalog->SelectMap(Map) : Go(Maps);
			return FReply::Handled();
		})
		[
			Label(TAttribute<FText>::CreateLambda([this, Place]
			{
				const USPMapData* Map = GetOtherMap(Place);
				return Map ? Map->ShortName.ToUpper() : FText::GetEmpty();
			}), SPStyle::Bold(10.8f))
		];
}

void SSPHomeScreen::AddSquad(SConstraintCanvas& Canvas)
{
	Put(Canvas, 335, 549, 304, 87, Panel(SNullWidget::NullWidget, FMargin(0)));
	PutCorners(Canvas, 335, 549, 304, 87);
	PutText(Canvas, 352, 568, SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth()[Label(LOCTEXT("Squad", "SQUAD"), SPStyle::Bold(10.8f))]
		+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)[Label(LOCTEXT("SquadSize", "(1 / 4)"), SPStyle::Regular(10.8f), FSlateColor(SPStyle::Text * 0.7f))]);
	const auto Invite = [this] { Go(Friends); return FReply::Handled(); };
	for (const float X : { 352.f, 394.f, 436.f })
	{
		Put(Canvas, X, 586, 36, 36,
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0)).OnClicked_Lambda(Invite)
			[SNew(SBox).WidthOverride(20).HeightOverride(20)[IconImage(TEXT("Plus"), FSlateColor(SPStyle::Quiet))]]);
	}
	Put(Canvas, 479, 586, 144, 36,
		SNew(SButton).ButtonStyle(&SPStyle::SelectedButton()).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0)).OnClicked_Lambda(Invite)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(20).HeightOverride(20)[IconImage(TEXT("Invite"))]]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(6, 0, 0, 0)[Label(LOCTEXT("InviteFriends", "INVITE FRIENDS"), SPStyle::Bold(10.9f))]
		]);
}

// ------------------------------------------------------------------ operator and skin

const FSPOperatorSkin* SSPHomeScreen::GetSkin(int32 Index) const
{
	const USPOperatorData* Operator = Catalog.IsValid() ? Catalog->SelectedOperator.Get() : nullptr;
	return Operator && Operator->Skins.IsValidIndex(Index) ? &Operator->Skins[Index] : nullptr;
}

const FSlateBrush* SSPHomeScreen::GetHeroBrush() const
{
	const FSPOperatorSkin* Skin = GetSkin(Catalog.IsValid() ? Catalog->GetSelectedSkin() : 0);
	UTexture2D* Picture = Skin ? Skin->Picture.LoadSynchronous() : nullptr;
	return Picture ? GetPicture(Picture) : GetPicture(TEXT("T_Hero_OP01_Assault_0"));
}

void SSPHomeScreen::AddWardrobe(SConstraintCanvas& Canvas)
{
	constexpr float X = 802, Y = 590, Width = 292, Height = 78;
	constexpr int32 MostSkins = 4;
	Put(Canvas, X, Y, Width, Height, Panel(SNullWidget::NullWidget, FMargin(0)));
	PutCorners(Canvas, X, Y, Width, Height);

	const auto AddArrow = [this, &Canvas](float Left, const FText& Sign, const FText& Hint, int32 By)
	{
		Put(Canvas, Left, Y + 8, 34, 28,
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).HAlign(HAlign_Center).VAlign(VAlign_Center).ContentPadding(FMargin(0)).ToolTipText(Hint)
			.OnClicked_Lambda([this, By] { Catalog->StepOperator(By); return FReply::Handled(); })
			[Label(Sign, SPStyle::Bold(17))]);
	};
	AddArrow(X + 8, INVTEXT("<"), LOCTEXT("PreviousOperator", "Previous operator"), -1);
	AddArrow(X + Width - 42, INVTEXT(">"), LOCTEXT("NextOperator", "Next operator"), 1);
	PutText(Canvas, X + Width / 2, Y + 22, Label(TAttribute<FText>::CreateLambda([this]
	{
		const USPOperatorData* Operator = Catalog->SelectedOperator;
		return Operator ? FText::Format(LOCTEXT("OperatorLine", "{0} \u2022 {1}"), Operator->DisplayName, Operator->RoleName).ToUpper() : FText::GetEmpty();
	}), SPStyle::Bold(14.5f)), 0.5f);

	PutText(Canvas, X + 12, Y + 57, Label(LOCTEXT("Skin", "SKIN"), SPStyle::SemiBold(10.8f), FSlateColor(SPStyle::Quiet)));
	for (int32 Index = 0; Index < MostSkins; ++Index)
	{
		const auto Color = [this, Index](FLinearColor FSPOperatorSkin::* Which)
		{
			return TAttribute<FSlateColor>::CreateLambda([this, Index, Which]
			{
				const FSPOperatorSkin* Skin = GetSkin(Index);
				return FSlateColor(Skin ? Skin->*Which : FLinearColor::Transparent);
			});
		};
		const auto IsThere = [this, Index] { return GetSkin(Index) ? EVisibility::Visible : EVisibility::Collapsed; };
		const float Left = X + 48 + Index * 38;
		const TSharedRef<SWidget> Rim = SNew(SImage).Image(SPStyle::White())
			.ColorAndOpacity_Lambda([this, Index] { return FSlateColor(GetSkin(Index) && Catalog->GetSelectedSkin() == Index ? SPStyle::Amber : FLinearColor::Transparent); });
		Put(Canvas, Left - 2, Y + 44, 36, 26, SNew(SBox).Visibility(EVisibility::HitTestInvisible)[Rim]);
		Put(Canvas, Left, Y + 46, 32, 22,
			SNew(SOverlay).Visibility_Lambda(IsThere)
			+ SOverlay::Slot()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(0.62f)[SNew(SImage).Image(SPStyle::White()).ColorAndOpacity(Color(&FSPOperatorSkin::ClothColor))]
				+ SHorizontalBox::Slot().FillWidth(0.38f)[SNew(SImage).Image(SPStyle::White()).ColorAndOpacity(Color(&FSPOperatorSkin::GearColor))]
			]
			+ SOverlay::Slot()
			[
				SNew(SButton).ButtonStyle(&SPStyle::ClearButton())
				.ToolTipText_Lambda([this, Index] { const FSPOperatorSkin* Skin = GetSkin(Index); return Skin ? Skin->Name : FText::GetEmpty(); })
				.OnClicked_Lambda([this, Index] { Catalog->SelectSkin(Index); return FReply::Handled(); })[SNullWidget::NullWidget]
			]);
	}
	PutText(Canvas, X + Width - 12, Y + 57, Label(TAttribute<FText>::CreateLambda([this]
	{
		const FSPOperatorSkin* Skin = GetSkin(Catalog->GetSelectedSkin());
		return Skin ? Skin->Name.ToUpper() : FText::GetEmpty();
	}), SPStyle::Bold(11.5f), FSlateColor(SPStyle::Amber)), 1.f);
}

// ------------------------------------------------------------------ other pages

TSharedRef<SWidget> SSPHomeScreen::Page(const FText& Title, const TSharedRef<SWidget>& Content)
{
	const TSharedRef<SConstraintCanvas> Canvas = SNew(SConstraintCanvas);
	Put(*Canvas, 33, 150, 606, 486, Panel(
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)[Label(Title, SPStyle::Bold(24))]
		+ SVerticalBox::Slot().FillHeight(1.f)[SNew(SScrollBox) + SScrollBox::Slot()[Content]]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left).Padding(0, 14, 0, 0)
		[
			SNew(SButton).ButtonStyle(&SPStyle::MenuButton()).ContentPadding(FMargin(20, 6))
			.OnClicked_Lambda([this] { Go(Home); return FReply::Handled(); })
			[Label(LOCTEXT("Back", "BACK"), SPStyle::Bold(13))]
		], FMargin(22, 16)));
	PutCorners(*Canvas, 33, 150, 606, 486);
	return Canvas;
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
	List->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[SNew(SBox).HeightOverride(230)[MapPicture()]];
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
	return Page(LOCTEXT("RecordTitle", "LEADERBOARDS"), Panel(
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

TSharedRef<SWidget> SSPHomeScreen::BuildNote(const FText& Title, const FText& Text)
{
	return Page(Title, Paragraph(Text, 16, SPStyle::Text));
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

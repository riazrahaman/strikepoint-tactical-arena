#include "UI/SSPMatchHud.h"

#include "Core/SPCharacter.h"
#include "Core/SPPlayerController.h"
#include "Core/SPPlayerState.h"
#include "Data/SPDataAssets.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "UI/SPStyle.h"
#include "Weapons/SPWeaponComponent.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "SPMatchHud"

namespace
{
	constexpr double FeedTime = 6.0;

	TSharedRef<STextBlock> Label(const TAttribute<FText>& Text, const FSlateFontInfo& Font, const TAttribute<FSlateColor>& Color)
	{
		return SNew(STextBlock).Text(Text).Font(Font).ColorAndOpacity(Color)
			.ShadowOffset(FVector2D(1, 1)).ShadowColorAndOpacity(FLinearColor(0, 0, 0, 0.6f));
	}

	TSharedRef<SWidget> ScoreRow(const FText& Rank, const FText& Name, const FText& Kills, const FText& Deaths, const FLinearColor& Color, int32 Size)
	{
		const FSlateFontInfo Font = SPStyle::Bold(Size);
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(32)[Label(Rank, Font, FSlateColor(SPStyle::Quiet))]]
			+ SHorizontalBox::Slot().FillWidth(1.f)[Label(Name, Font, FSlateColor(Color))]
			+ SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(62).HAlign(HAlign_Right)[Label(Kills, Font, FSlateColor(Color))]]
			+ SHorizontalBox::Slot().AutoWidth()[SNew(SBox).WidthOverride(62).HAlign(HAlign_Right)[Label(Deaths, Font, FSlateColor(SPStyle::Quiet))]];
	}
}

void SSPMatchHud::Construct(const FArguments& Args)
{
	Player = Args._Player;
	SetVisibility(EVisibility::HitTestInvisible);

	ChildSlot
	[
		SNew(SOverlay)

		// Falling in: the screen floods, then the message sits on top.
		+ SOverlay::Slot()
		[
			SNew(SImage).Image(SPStyle::White()).ColorAndOpacity_Lambda([this]
			{
				const float Age = Player.IsValid() ? Since(Player->WaterFallTime) : 100.f;
				return FSlateColor(FLinearColor(0.004f, 0.05f, 0.075f, Age < 5.f ? FMath::Clamp(Age / 0.25f, 0.f, 0.94f) : 0.f));
			})
		]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(36)[BuildStatus()]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Bottom).Padding(36)[BuildAmmo()]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top).Padding(0, 24)[BuildClock()]
		+ SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(36, 28)
		[
			SNew(SBox).WidthOverride(250)[SAssignNew(TopThree, SVerticalBox)]
		]
		+ SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(36, 28)[SAssignNew(Feed, SVerticalBox)]
		+ SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[BuildCentre()]
	];
}

SSPMatchHud::~SSPMatchHud()
{
	if (BoundMatch.IsValid())
	{
		BoundMatch->OnKill.RemoveAll(this);
	}
}

// ------------------------------------------------------------------ pieces

TSharedRef<SWidget> SSPMatchHud::BuildStatus()
{
	auto HealthColor = [this]
	{
		const ASPCharacter* Fighter = GetFighter();
		return FSlateColor(Fighter && Fighter->Health > 35.f ? SPStyle::Text : SPStyle::Red);
	};
	return SNew(SVerticalBox)
		.Visibility_Lambda([this] { return GetFighter() ? EVisibility::HitTestInvisible : EVisibility::Hidden; })
		+ SVerticalBox::Slot().AutoHeight()
		[
			Label(TAttribute<FText>::CreateLambda([this]
			{
				const ASPCharacter* Fighter = GetFighter();
				return FText::AsNumber(Fighter ? FMath::CeilToInt(Fighter->Health) : 0);
			}), SPStyle::Bold(34), TAttribute<FSlateColor>::CreateLambda(HealthColor))
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
		[
			SNew(SBox).WidthOverride(220).HeightOverride(5)
			[
				SNew(SProgressBar)
				.BackgroundImage(SPStyle::White()).FillImage(SPStyle::White())
				.Percent_Lambda([this]
				{
					const ASPCharacter* Fighter = GetFighter();
					return TOptional<float>(Fighter ? Fighter->Health / ASPCharacter::MaxHealth : 0.f);
				})
				.FillColorAndOpacity_Lambda(HealthColor)
			]
		];
}

TSharedRef<SWidget> SSPMatchHud::BuildAmmo()
{
	auto Slot = [this]() -> const FSPWeaponSlot*
	{
		const ASPCharacter* Fighter = GetFighter();
		return Fighter && Fighter->Weapons->GetData() ? &Fighter->Weapons->GetSlot() : nullptr;
	};
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom)
			[
				Label(TAttribute<FText>::CreateLambda([Slot] { return Slot() ? FText::AsNumber(Slot()->Magazine) : FText::GetEmpty(); }),
					SPStyle::Bold(34), TAttribute<FSlateColor>::CreateLambda([Slot]
					{
						const bool bLow = Slot() && Slot()->Magazine <= Slot()->Data->MagazineSize / 4;
						return FSlateColor(bLow ? SPStyle::Amber : SPStyle::Text);
					}))
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Bottom).Padding(10, 0, 0, 6)
			[
				Label(TAttribute<FText>::CreateLambda([Slot] { return Slot() ? FText::AsNumber(Slot()->Reserve) : FText::GetEmpty(); }),
					SPStyle::Bold(16), FSlateColor(SPStyle::Quiet))
			]
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Right)
		[
			Label(TAttribute<FText>::CreateLambda([this, Slot]
			{
				if (!Slot())
				{
					return FText::GetEmpty();
				}
				return GetFighter()->Weapons->IsReloading() ? LOCTEXT("Reloading", "Reloading") : Slot()->Data->DisplayName;
			}), SPStyle::Regular(12), FSlateColor(SPStyle::Quiet))
		];
}

TSharedRef<SWidget> SSPMatchHud::BuildClock()
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			Label(TAttribute<FText>::CreateLambda([this]
			{
				const float Left = GetMatch() ? GetMatch()->GetTimeLeft() : -1.f;
				const int32 Seconds = FMath::CeilToInt(FMath::Max(Left, 0.f));
				return Left < 0.f ? FText::GetEmpty() : FText::FromString(FString::Printf(TEXT("%d:%02d"), Seconds / 60, Seconds % 60));
			}), SPStyle::Bold(22), TAttribute<FSlateColor>::CreateLambda([this]
			{
				const ASPGameState* Match = GetMatch();
				const bool bUrgent = Match && (Match->Phase == ESPMatchPhase::SuddenDeath || (Match->GetTimeLeft() >= 0.f && Match->GetTimeLeft() < 30.f));
				return FSlateColor(bUrgent ? SPStyle::Amber : SPStyle::Text);
			}))
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			Label(TAttribute<FText>::CreateLambda([this]
			{
				const ASPGameState* Match = GetMatch();
				if (Match && Match->Phase == ESPMatchPhase::SuddenDeath)
				{
					return LOCTEXT("SuddenDeath", "Sudden death: next kill by a tied leader wins");
				}
				return Match && Match->Rules && Match->Rules->KillLimit > 0
					? FText::Format(LOCTEXT("Limit", "First to {0}"), Match->Rules->KillLimit) : FText::GetEmpty();
			}), SPStyle::Regular(11), FSlateColor(SPStyle::Quiet))
		];
}

TSharedRef<SWidget> SSPMatchHud::BuildCentre()
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			Label(TAttribute<FText>::CreateSP(this, &SSPMatchHud::GetCentreText), SPStyle::Bold(30, 40), FSlateColor(SPStyle::Text))
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0, 6, 0, 18)
		[
			Label(TAttribute<FText>::CreateSP(this, &SSPMatchHud::GetCentreDetail), SPStyle::Regular(14), FSlateColor(SPStyle::Cyan))
		]
		+ SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)
		[
			SNew(SBorder).BorderImage(SPStyle::White()).BorderBackgroundColor(SPStyle::Panel).Padding(24)
			.Visibility_Lambda([this]
			{
				const bool bEnded = GetMatch() && GetMatch()->Phase == ESPMatchPhase::Ended;
				return bEnded || (Player.IsValid() && Player->IsScoreboardHeld()) ? EVisibility::HitTestInvisible : EVisibility::Collapsed;
			})
			[
				SNew(SBox).WidthOverride(560)[SAssignNew(Board, SVerticalBox)]
			]
		];
}

FText SSPMatchHud::GetCentreText() const
{
	const ASPGameState* Match = GetMatch();
	if (!Match || !Player.IsValid())
	{
		return FText::GetEmpty();
	}
	if (Match->Phase == ESPMatchPhase::Ended)
	{
		if (!Match->Winner)
		{
			return LOCTEXT("Shared", "SHARED WIN");
		}
		return Match->Winner == Player->PlayerState ? LOCTEXT("Victory", "VICTORY")
			: FText::Format(LOCTEXT("Defeat", "{0} WINS"), FText::FromString(Match->Winner->GetPlayerName().ToUpper()));
	}
	if (Since(Player->WaterFallTime) < 5.f)
	{
		return LOCTEXT("Water", "RESPAWNING \u2014 WATER HAZARD");
	}
	return GetFighter() ? FText::GetEmpty() : LOCTEXT("Down", "YOU ARE DOWN");
}

FText SSPMatchHud::GetCentreDetail() const
{
	const ASPGameState* Match = GetMatch();
	if (Match && Match->Phase == ESPMatchPhase::Ended)
	{
		return FText::Format(LOCTEXT("Next", "Back to the lobby in {0}"), FMath::CeilToInt(Match->GetTimeLeft()));
	}
	if (Player.IsValid() && Since(Player->LastKillTime) < 1.6f)
	{
		return FText::Format(LOCTEXT("Killed", "Eliminated {0}"), FText::FromString(Player->LastVictim));
	}
	return FText::GetEmpty();
}

// ------------------------------------------------------------------ lists

void SSPMatchHud::Tick(const FGeometry& Geometry, double Time, float DeltaTime)
{
	SCompoundWidget::Tick(Geometry, Time, DeltaTime);

	if (!BoundMatch.IsValid() && Player.IsValid())
	{
		if (ASPGameState* Match = Player->GetWorld()->GetGameState<ASPGameState>())
		{
			BoundMatch = Match;
			Match->OnKill.AddSP(this, &SSPMatchHud::AddKill);
		}
	}
	while (!FeedLines.IsEmpty() && Time - FeedLines[0].Key > FeedTime)
	{
		Feed->RemoveSlot(FeedLines[0].Value);
		FeedLines.RemoveAt(0);
	}
	if (Time >= NextRanking)
	{
		NextRanking = Time + 0.25;
		RefreshRanking();
	}
}

void SSPMatchHud::RefreshRanking()
{
	const ASPGameState* Match = GetMatch();
	if (!Match || !Player.IsValid())
	{
		return;
	}
	const TArray<ASPPlayerState*> Ranking = Match->GetRanking();
	TopThree->ClearChildren();
	Board->ClearChildren();
	Board->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
	[
		ScoreRow(FText::GetEmpty(), LOCTEXT("Player", "Player"), LOCTEXT("Kills", "Kills"), LOCTEXT("Deaths", "Deaths"), SPStyle::Quiet, 11)
	];
	for (int32 Index = 0; Index < Ranking.Num(); ++Index)
	{
		const ASPPlayerState* Entry = Ranking[Index];
		const bool bMe = Entry == Player->PlayerState;
		const FLinearColor Color = bMe ? SPStyle::Amber : SPStyle::Text;
		const FText Rank = FText::AsNumber(Index + 1);
		const FText Name = FText::FromString(Entry->GetPlayerName());
		// The best three, and always you.
		if (Index < 3 || bMe)
		{
			TopThree->AddSlot().AutoHeight().Padding(0, 1)
				[ScoreRow(Rank, Name, FText::AsNumber(Entry->Kills), FText::GetEmpty(), Color, 12)];
		}
		Board->AddSlot().AutoHeight().Padding(0, 4)
			[ScoreRow(Rank, Name, FText::AsNumber(Entry->Kills), FText::AsNumber(Entry->Deaths), Color, 15)];
	}
}

void SSPMatchHud::AddKill(const FSPKillEvent& Event)
{
	const FString Me = Player.IsValid() && Player->PlayerState ? Player->PlayerState->GetPlayerName() : FString();
	const bool bMine = !Me.IsEmpty() && (Event.Killer == Me || Event.Victim == Me);

	FText Line;
	const FText Killer = FText::FromString(Event.Killer), Victim = FText::FromString(Event.Victim);
	if (Event.bWater)
	{
		Line = Event.Killer.IsEmpty() ? FText::Format(LOCTEXT("FellIn", "{0} fell in the water"), Victim)
			: FText::Format(LOCTEXT("KnockedIn", "{0} knocked {1} into the water"), Killer, Victim);
	}
	else
	{
		Line = Event.bHeadshot ? FText::Format(LOCTEXT("Head", "{0} shot {1} in the head \u00b7 {2}"), Killer, Victim, Event.Weapon)
			: FText::Format(LOCTEXT("Shot", "{0} shot {1} \u00b7 {2}"), Killer, Victim, Event.Weapon);
	}

	const TSharedRef<SWidget> Row = SNew(SBorder).BorderImage(SPStyle::White()).BorderBackgroundColor(SPStyle::Panel).Padding(FMargin(12, 6))
		[Label(Line, SPStyle::Regular(12), FSlateColor(bMine ? SPStyle::Amber : SPStyle::Text))];
	Feed->AddSlot().AutoHeight().HAlign(HAlign_Right).Padding(0, 0, 0, 4)[Row];
	FeedLines.Emplace(FSlateApplication::Get().GetCurrentTime(), Row);
	if (FeedLines.Num() > 5)
	{
		Feed->RemoveSlot(FeedLines[0].Value);
		FeedLines.RemoveAt(0);
	}
}

// ------------------------------------------------------------------ crosshair and markers

int32 SSPMatchHud::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
	FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const
{
	Layer = SCompoundWidget::OnPaint(Args, Geometry, Clip, Out, Layer, Style, bEnabled);
	const ASPCharacter* Fighter = GetFighter();
	if (!Fighter || !Player.IsValid() || !Player->PlayerCameraManager)
	{
		return Layer;
	}

	const FVector2D Size(Geometry.GetLocalSize());
	const FVector2D Centre = Size / 2;
	auto Line = [&](const FVector2D& From, const FVector2D& To, const FLinearColor& Color, float Width)
	{
		const TArray<FVector2D> Points = { From, To };
		FSlateDrawElement::MakeLines(Out, Layer + 1, Geometry.ToPaintGeometry(), Points, ESlateDrawEffect::None, Color, true, Width);
	};

	// The gap is the real spread cone projected to the screen, so the crosshair never lies.
	const float HalfView = FMath::DegreesToRadians(Player->PlayerCameraManager->GetFOVAngle() / 2);
	const float Gap = 3.f + Size.X / 2 * FMath::Tan(FMath::DegreesToRadians(Fighter->Weapons->GetSpread())) / FMath::Tan(HalfView);
	const float Fade = 1.f - Fighter->Weapons->GetAimAlpha() * 0.6f;
	const FVector2D Directions[] = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } };
	for (const FVector2D& Direction : Directions)
	{
		Line(Centre + Direction * Gap, Centre + Direction * (Gap + 8), FLinearColor(1, 1, 1, 0.85f * Fade), 2.f);
	}

	// Close cover can stop a shot that the camera sees past. A red cross marks where it would land.
	FVector Obstacle;
	FVector2D Spot;
	if (Fighter->IsAimBlocked(Obstacle) && Player->ProjectWorldLocationToScreen(Obstacle, Spot, true))
	{
		Spot = FVector2D(Geometry.AbsoluteToLocal(Geometry.GetAbsolutePosition() + Spot));
		Line(Spot + FVector2D(-6, -6), Spot + FVector2D(6, 6), SPStyle::Red, 2.f);
		Line(Spot + FVector2D(-6, 6), Spot + FVector2D(6, -6), SPStyle::Red, 2.f);
	}

	const float HitAge = Since(Player->LastHitTime);
	if (HitAge < 0.25f)
	{
		const FLinearColor Color = (Player->bLastHitHead ? SPStyle::Amber : FLinearColor::White).CopyWithNewOpacity(1.f - HitAge / 0.25f);
		const FVector2D Corners[] = { { 1, 1 }, { -1, 1 }, { 1, -1 }, { -1, -1 } };
		for (const FVector2D& Corner : Corners)
		{
			Line(Centre + Corner * 7, Centre + Corner * 14, Color, 2.f);
		}
	}

	const float HurtAge = Since(Player->LastHurtTime);
	if (HurtAge < 0.5f)
	{
		const FLinearColor Color = SPStyle::Red.CopyWithNewOpacity(0.7f * (1.f - HurtAge / 0.5f));
		Line({ 0, 2 }, { Size.X, 2 }, Color, 5.f);
		Line({ 0, Size.Y - 2 }, { Size.X, Size.Y - 2 }, Color, 5.f);
		Line({ 2, 0 }, { 2, Size.Y }, Color, 5.f);
		Line({ Size.X - 2, 0 }, { Size.X - 2, Size.Y }, Color, 5.f);
	}
	return Layer + 1;
}

const ASPCharacter* SSPMatchHud::GetFighter() const
{
	const ASPCharacter* Fighter = Player.IsValid() ? Cast<ASPCharacter>(Player->GetPawn()) : nullptr;
	return Fighter && Fighter->IsAlive() ? Fighter : nullptr;
}

const ASPGameState* SSPMatchHud::GetMatch() const
{
	return Player.IsValid() && Player->GetWorld() ? Player->GetWorld()->GetGameState<ASPGameState>() : nullptr;
}

float SSPMatchHud::Since(double Moment) const
{
	return static_cast<float>(Player->GetWorld()->GetRealTimeSeconds() - Moment);
}

#undef LOCTEXT_NAMESPACE

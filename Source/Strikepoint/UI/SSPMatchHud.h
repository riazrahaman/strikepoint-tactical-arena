// In-match HUD: crosshair, hit marker, health, ammo, clock, top three, kill feed, scoreboard, water overlay.
#pragma once

#include "CoreMinimal.h"
#include "Core/SPGameState.h"
#include "Widgets/SCompoundWidget.h"

class ASPCharacter;
class ASPPlayerController;
class SVerticalBox;

class SSPMatchHud : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSPMatchHud) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ASPPlayerController>, Player)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual ~SSPMatchHud() override;

	virtual void Tick(const FGeometry& Geometry, double Time, float DeltaTime) override;
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& Clip,
		FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool bEnabled) const override;

private:
	TSharedRef<SWidget> BuildStatus();
	TSharedRef<SWidget> BuildAmmo();
	TSharedRef<SWidget> BuildClock();
	TSharedRef<SWidget> BuildCentre();
	void RefreshRanking();
	void AddKill(const FSPKillEvent& Event);

	const ASPCharacter* GetFighter() const;
	const ASPGameState* GetMatch() const;
	FText GetCentreText() const;
	FText GetCentreDetail() const;

	/** Seconds since a moment stored by the controller. */
	float Since(double Moment) const;

	TWeakObjectPtr<ASPPlayerController> Player;
	TWeakObjectPtr<ASPGameState> BoundMatch;
	TSharedPtr<SVerticalBox> Feed;
	TSharedPtr<SVerticalBox> TopThree;
	TSharedPtr<SVerticalBox> Board;
	TArray<TPair<double, TSharedRef<SWidget>>> FeedLines;
	double NextRanking = 0.0;
};

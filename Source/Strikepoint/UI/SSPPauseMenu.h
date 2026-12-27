// Shown in a match after Esc: resume, settings, leave.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class ASPPlayerController;

class SSPPauseMenu : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSPPauseMenu) {}
		SLATE_ARGUMENT(TWeakObjectPtr<ASPPlayerController>, Player)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;

private:
	TWeakObjectPtr<ASPPlayerController> Player;
};

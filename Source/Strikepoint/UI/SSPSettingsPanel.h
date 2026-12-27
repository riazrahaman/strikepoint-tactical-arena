// Mouse, graphics and window settings. Used by the home screen and the in-match menu.
#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class USPAccountSubsystem;

class SSPSettingsPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SSPSettingsPanel) {}
		SLATE_ARGUMENT(TWeakObjectPtr<USPAccountSubsystem>, Account)
	SLATE_END_ARGS()

	void Construct(const FArguments& Args);
};

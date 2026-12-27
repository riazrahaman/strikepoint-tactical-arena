#include "UI/SSPPauseMenu.h"

#include "Account/SPAccountSubsystem.h"
#include "Core/SPPlayerController.h"
#include "Engine/GameInstance.h"
#include "Lobby/SPLobbyGameMode.h"
#include "UI/SPStyle.h"
#include "UI/SSPSettingsPanel.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "SPPause"

void SSPPauseMenu::Construct(const FArguments& Args)
{
	Player = Args._Player;
	auto Button = [](const FText& Name, const FButtonStyle& Style, const FLinearColor& Color, TFunction<void()> Press)
	{
		return SNew(SButton).ButtonStyle(&Style).ContentPadding(FMargin(26, 10))
			.OnClicked_Lambda([Press] { Press(); return FReply::Handled(); })
			[SNew(STextBlock).Text(Name).Font(SPStyle::Bold(16)).ColorAndOpacity(Color)];
	};
	const TWeakObjectPtr<ASPPlayerController> Me = Player;

	ChildSlot
	[
		SNew(SBorder).BorderImage(SPStyle::White()).BorderBackgroundColor(FLinearColor(0.003f, 0.007f, 0.01f, 0.8f))
		.HAlign(HAlign_Center).VAlign(VAlign_Center)
		[
			SNew(SBox).WidthOverride(620)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)
					[SNew(STextBlock).Text(LOCTEXT("Title", "Paused")).Font(SPStyle::Bold(32)).ColorAndOpacity(SPStyle::Text)]
				+ SVerticalBox::Slot().AutoHeight()
					[SNew(SSPSettingsPanel).Account(Me->GetGameInstance()->GetSubsystem<USPAccountSubsystem>())]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 26, 0, 0)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth()
						[Button(LOCTEXT("Resume", "Resume"), SPStyle::ActionButton(), SPStyle::Ink, [Me] { Me->TogglePause(); })]
					+ SHorizontalBox::Slot().AutoWidth().Padding(10, 0, 0, 0)
						[Button(LOCTEXT("Leave", "Leave match"), SPStyle::MenuButton(), SPStyle::Text, [Me] { Me->TogglePause(); ASPLobbyGameMode::Open(Me.Get()); })]
				]
			]
		]
	];
}

FReply SSPPauseMenu::OnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	if (Event.GetKey() == EKeys::Escape || Event.GetKey() == EKeys::P)
	{
		Player->TogglePause();
		return FReply::Handled();
	}
	return SCompoundWidget::OnKeyDown(Geometry, Event);
}

#undef LOCTEXT_NAMESPACE

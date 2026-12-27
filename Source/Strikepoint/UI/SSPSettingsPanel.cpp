#include "UI/SSPSettingsPanel.h"

#include "Account/SPAccountSubsystem.h"
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "UI/SPStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "SPSettingsPanel"

namespace
{
	constexpr float LowestSpeed = 0.2f, HighestSpeed = 3.f;

	TSharedRef<SWidget> Row(const FText& Name, const TSharedRef<SWidget>& Control)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
				[SNew(STextBlock).Text(Name).Font(SPStyle::Regular(15)).ColorAndOpacity(SPStyle::Text)]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
				[SNew(SBox).WidthOverride(360)[Control]];
	}

	TSharedRef<SWidget> Choice(const FText& Name, TFunction<bool()> IsOn, TFunction<void()> Pick)
	{
		return SNew(SButton).HAlign(HAlign_Center).ContentPadding(FMargin(0, 7))
			.ButtonStyle(&SPStyle::MenuButton())
			.OnClicked_Lambda([Pick] { Pick(); return FReply::Handled(); })
			[
				SNew(STextBlock).Text(Name).Font(SPStyle::Bold(13))
				.ColorAndOpacity_Lambda([IsOn] { return FSlateColor(IsOn() ? SPStyle::Amber : SPStyle::Quiet); })
			];
	}

	void Apply(UGameUserSettings* Settings)
	{
		Settings->ApplySettings(false);
		Settings->SaveSettings();
	}
}

void SSPSettingsPanel::Construct(const FArguments& Args)
{
	const TWeakObjectPtr<USPAccountSubsystem> Account = Args._Account;
	const TWeakObjectPtr<UGameUserSettings> Game = GEngine->GetGameUserSettings();

	const TSharedRef<SHorizontalBox> Quality = SNew(SHorizontalBox);
	const FText Levels[] = { LOCTEXT("Low", "Low"), LOCTEXT("Medium", "Medium"), LOCTEXT("High", "High"), LOCTEXT("Epic", "Epic") };
	for (int32 Level = 0; Level < UE_ARRAY_COUNT(Levels); ++Level)
	{
		Quality->AddSlot().FillWidth(1.f).Padding(Level ? 6 : 0, 0, 0, 0)
		[
			Choice(Levels[Level],
				[Game, Level] { return Game.IsValid() && Game->GetOverallScalabilityLevel() == Level; },
				[Game, Level] { Game->SetOverallScalabilityLevel(Level); Apply(Game.Get()); })
		];
	}

	auto WindowMode = [Game](EWindowMode::Type Mode, const FText& Name)
	{
		return Choice(Name, [Game, Mode] { return Game.IsValid() && Game->GetFullscreenMode() == Mode; }, [Game, Mode]
		{
			Game->SetFullscreenMode(Mode);
			Game->SetScreenResolution(Mode == EWindowMode::Windowed ? FIntPoint(1280, 720) : Game->GetDesktopResolution());
			Apply(Game.Get());
		});
	};

	ChildSlot
	[
		SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8)
		[
			Row(LOCTEXT("Mouse", "Mouse sensitivity"),
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f).VAlign(VAlign_Center)
				[
					SNew(SSlider).Style(&SPStyle::Slider()).MinValue(LowestSpeed).MaxValue(HighestSpeed)
					.Value_Lambda([Account] { return Account.IsValid() ? Account->MouseSensitivity : 1.f; })
					.OnValueChanged_Lambda([Account](float Value) { Account->MouseSensitivity = Value; })
					.OnMouseCaptureEnd_Lambda([Account] { Account->SavePreferences(); })
				]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(14, 0, 0, 0)
				[
					SNew(SBox).WidthOverride(36)
					[
						SNew(STextBlock).Font(SPStyle::Bold(14)).ColorAndOpacity(SPStyle::Text)
						.Text_Lambda([Account] { return FText::FromString(FString::Printf(TEXT("%.2f"), Account.IsValid() ? Account->MouseSensitivity : 1.f)); })
					]
				])
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8)[Row(LOCTEXT("Quality", "Graphics"), Quality)]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 8)
		[
			Row(LOCTEXT("Window", "Window"),
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.f)[WindowMode(EWindowMode::WindowedFullscreen, LOCTEXT("Full", "Full screen"))]
				+ SHorizontalBox::Slot().FillWidth(1.f).Padding(6, 0, 0, 0)[WindowMode(EWindowMode::Windowed, LOCTEXT("Windowed", "Windowed"))])
		]
	];
}

#undef LOCTEXT_NAMESPACE

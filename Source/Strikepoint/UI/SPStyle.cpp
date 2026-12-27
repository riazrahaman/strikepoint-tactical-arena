#include "UI/SPStyle.h"

#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Fonts/CompositeFont.h"
#include "Misc/Paths.h"
#include "Styling/CoreStyle.h"

namespace
{
	TSharedRef<const FCompositeFont> LoadFont(const TCHAR* File)
	{
		const FString Path = FPaths::ProjectContentDir() / TEXT("Strikepoint/UI/Fonts") / File;
		return MakeShared<FStandaloneCompositeFont>(NAME_None, Path, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}

	FButtonStyle MakeButton(const FLinearColor& Fill, const FLinearColor& Edge, const FLinearColor& HoverFill,
		const FLinearColor& HoverEdge, const FLinearColor& Ink)
	{
		constexpr float Radius = 2.f, Width = 1.f;
		return FButtonStyle()
			.SetNormal(FSlateRoundedBoxBrush(Fill, Radius, Edge, Width))
			.SetHovered(FSlateRoundedBoxBrush(HoverFill, Radius, HoverEdge, Width))
			.SetPressed(FSlateRoundedBoxBrush(HoverFill * 0.8f, Radius, HoverEdge, Width))
			.SetDisabled(FSlateRoundedBoxBrush(FLinearColor(0.01f, 0.014f, 0.018f, 0.5f), Radius, Edge * 0.6f, Width))
			.SetNormalForeground(Ink).SetHoveredForeground(Ink).SetPressedForeground(Ink)
			.SetDisabledForeground(SPStyle::Quiet)
			.SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0, 1, 0, 0));
	}
}

namespace SPStyle
{
	FSlateFontInfo Regular(int32 Size)
	{
		static const TSharedRef<const FCompositeFont> Font = LoadFont(TEXT("BarlowSemiCondensed-Medium.ttf"));
		return FSlateFontInfo(Font, Size);
	}

	FSlateFontInfo Bold(int32 Size, int32 Tracking)
	{
		static const TSharedRef<const FCompositeFont> Font = LoadFont(TEXT("BarlowSemiCondensed-Bold.ttf"));
		FSlateFontInfo Info(Font, Size);
		Info.LetterSpacing = Tracking;
		return Info;
	}

	const FSlateBrush* White()
	{
		return FCoreStyle::Get().GetBrush("WhiteBrush");
	}

	const FSlateBrush* Card()
	{
		static const FSlateRoundedBoxBrush Brush(Panel, 2.f, Line, 1.f);
		return &Brush;
	}

	const FButtonStyle& MenuButton()
	{
		static const FButtonStyle Style = MakeButton(Panel, Line, FLinearColor(0.03f, 0.05f, 0.06f, 0.92f), Cyan * 0.7f, Text);
		return Style;
	}

	const FButtonStyle& SelectedButton()
	{
		static const FButtonStyle Style = MakeButton(FLinearColor(0.04f, 0.075f, 0.09f, 0.95f), Cyan, FLinearColor(0.05f, 0.09f, 0.105f, 0.95f), Cyan, Text);
		return Style;
	}

	const FButtonStyle& ActionButton()
	{
		static const FButtonStyle Style = MakeButton(Amber, FLinearColor(1.f, 0.78f, 0.38f), FLinearColor(1.f, 0.60f, 0.16f), FLinearColor::White, Ink);
		return Style;
	}

	const FButtonStyle& TabButton()
	{
		static const FButtonStyle Style = MakeButton(FLinearColor::Transparent, FLinearColor::Transparent,
			FLinearColor(1, 1, 1, 0.05f), FLinearColor::Transparent, Text);
		return Style;
	}

	const FSliderStyle& Slider()
	{
		static const FSliderStyle Style = FSliderStyle()
			.SetNormalBarImage(FSlateColorBrush(Line)).SetHoveredBarImage(FSlateColorBrush(Line))
			.SetNormalThumbImage(FSlateRoundedBoxBrush(Text, 2.f, FVector2D(10, 18)))
			.SetHoveredThumbImage(FSlateRoundedBoxBrush(Cyan, 2.f, FVector2D(10, 18)))
			.SetBarThickness(3.f);
		return Style;
	}
}

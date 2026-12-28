#include "UI/SPStyle.h"

#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateImageBrush.h"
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
		constexpr float Radius = 0.f, Width = 1.f;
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
	FSlateFontInfo Regular(float Size)
	{
		static const TSharedRef<const FCompositeFont> Font = LoadFont(TEXT("Rajdhani-Medium.ttf"));
		return FSlateFontInfo(Font, Size);
	}

	FSlateFontInfo SemiBold(float Size)
	{
		static const TSharedRef<const FCompositeFont> Font = LoadFont(TEXT("Rajdhani-SemiBold.ttf"));
		return FSlateFontInfo(Font, Size);
	}

	FSlateFontInfo Bold(float Size, int32 Tracking)
	{
		static const TSharedRef<const FCompositeFont> Font = LoadFont(TEXT("Rajdhani-Bold.ttf"));
		FSlateFontInfo Info(Font, Size);
		Info.LetterSpacing = Tracking;
		return Info;
	}

	const FSlateBrush* Icon(const FString& Name)
	{
		static TMap<FString, TUniquePtr<FSlateVectorImageBrush>> Icons;
		TUniquePtr<FSlateVectorImageBrush>& Brush = Icons.FindOrAdd(Name);
		if (!Brush)
		{
			Brush = MakeUnique<FSlateVectorImageBrush>(FPaths::ProjectContentDir() / TEXT("Strikepoint/UI/Icons") / Name + TEXT(".svg"), FVector2f(24.f, 24.f));
		}
		return Brush.Get();
	}

	const FSlateBrush* White()
	{
		return FCoreStyle::Get().GetBrush("WhiteBrush");
	}

	const FSlateBrush* Card()
	{
		static const FSlateRoundedBoxBrush Brush(Panel, 0.f, Line, 1.f);
		return &Brush;
	}

	const FButtonStyle& MenuButton()
	{
		static const FButtonStyle Style = MakeButton(Panel, Line, FLinearColor(0.035f, 0.055f, 0.068f, 0.92f), Quiet, Text);
		return Style;
	}

	const FButtonStyle& SelectedButton()
	{
		static const FButtonStyle Style = MakeButton(FLinearColor(0.046f, 0.070f, 0.083f, 0.95f), Quiet, FLinearColor(0.06f, 0.09f, 0.105f, 0.95f), Text, Text);
		return Style;
	}

	const FButtonStyle& ActionButton()
	{
		static const FButtonStyle Style = MakeButton(Amber, FLinearColor(1.f, 0.75f, 0.36f), FLinearColor(0.95f, 0.58f, 0.17f), FLinearColor::White, Ink);
		return Style;
	}

	const FButtonStyle& TabButton()
	{
		static const FButtonStyle Style = MakeButton(FLinearColor::Transparent, FLinearColor::Transparent,
			FLinearColor(1, 1, 1, 0.05f), FLinearColor::Transparent, Text);
		return Style;
	}

	const FButtonStyle& ClearButton()
	{
		static const FButtonStyle Style = MakeButton(FLinearColor::Transparent, FLinearColor::Transparent,
			FLinearColor(1, 1, 1, 0.13f), FLinearColor(1, 1, 1, 0.8f), Ink);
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

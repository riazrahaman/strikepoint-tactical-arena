// Colours, type and buttons shared by the menu and the HUD: dark slate, amber for action, cyan for information.
#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateTypes.h"

namespace SPStyle
{
	// Linear values of the colours on the menu sheet
	inline const FLinearColor Panel(0.011f, 0.0185f, 0.0242f, 0.84f);
	inline const FLinearColor Header(0.034f, 0.050f, 0.061f, 0.9f);
	inline const FLinearColor Line(0.061f, 0.093f, 0.112f, 1.f);
	inline const FLinearColor Text(0.78f, 0.83f, 0.855f);
	inline const FLinearColor Quiet(0.35f, 0.40f, 0.43f);
	inline const FLinearColor Amber(0.855f, 0.485f, 0.102f);
	inline const FLinearColor Cyan(0.515f, 0.775f, 0.807f);
	inline const FLinearColor Green(0.209f, 0.515f, 0.089f);
	inline const FLinearColor Red(0.9f, 0.12f, 0.07f);
	inline const FLinearColor Ink(0.0685f, 0.030f, 0.0045f);     // text on amber

	FSlateFontInfo Regular(float Size);
	FSlateFontInfo SemiBold(float Size);

	/** Tracking is in 1/1000 em. */
	FSlateFontInfo Bold(float Size, int32 Tracking = 0);

	/** A white icon from Content/Strikepoint/UI/Icons, by file name. */
	const FSlateBrush* Icon(const FString& Name);

	const FSlateBrush* White();

	/** Panel with a hairline border. */
	const FSlateBrush* Card();

	const FButtonStyle& MenuButton();           // dark, thin border
	const FButtonStyle& SelectedButton();       // same, lit border
	const FButtonStyle& ActionButton();         // amber
	const FButtonStyle& TabButton();            // text only
	const FButtonStyle& ClearButton();          // invisible, lights up over a picture
	const FSliderStyle& Slider();
}

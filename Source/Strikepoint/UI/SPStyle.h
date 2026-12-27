// Colours, type and buttons shared by the menu and the HUD: dark slate, amber for action, cyan for information.
#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateTypes.h"

namespace SPStyle
{
	inline const FLinearColor Panel(0.012f, 0.018f, 0.024f, 0.78f);
	inline const FLinearColor Solid(0.010f, 0.016f, 0.021f, 0.95f);
	inline const FLinearColor Line(0.09f, 0.13f, 0.155f, 0.9f);
	inline const FLinearColor Text(0.88f, 0.91f, 0.92f);
	inline const FLinearColor Quiet(0.36f, 0.43f, 0.46f);
	inline const FLinearColor Amber(1.f, 0.50f, 0.07f);
	inline const FLinearColor Cyan(0.22f, 0.76f, 0.84f);
	inline const FLinearColor Red(0.9f, 0.12f, 0.07f);
	inline const FLinearColor Ink(0.035f, 0.02f, 0.004f);        // text on amber

	FSlateFontInfo Regular(int32 Size);

	/** Tracking is in 1/1000 em. */
	FSlateFontInfo Bold(int32 Size, int32 Tracking = 0);

	const FSlateBrush* White();

	/** Panel with a hairline border. */
	const FSlateBrush* Card();

	const FButtonStyle& MenuButton();           // dark, thin border
	const FButtonStyle& SelectedButton();       // same, lit border
	const FButtonStyle& ActionButton();         // amber
	const FButtonStyle& TabButton();            // text only
	const FSliderStyle& Slider();
}

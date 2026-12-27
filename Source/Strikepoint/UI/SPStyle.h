// Colours and type shared by the menu and the HUD: dark slate, amber for action, cyan for information.
#pragma once

#include "CoreMinimal.h"
#include "Styling/CoreStyle.h"

namespace SPStyle
{
	inline const FLinearColor Panel(0.012f, 0.018f, 0.024f, 0.78f);
	inline const FLinearColor Line(0.16f, 0.22f, 0.26f, 0.9f);
	inline const FLinearColor Text(0.88f, 0.91f, 0.92f);
	inline const FLinearColor Quiet(0.46f, 0.53f, 0.56f);
	inline const FLinearColor Amber(1.f, 0.56f, 0.09f);
	inline const FLinearColor Cyan(0.22f, 0.76f, 0.84f);
	inline const FLinearColor Red(0.9f, 0.12f, 0.07f);

	inline FSlateFontInfo Regular(int32 Size) { return FCoreStyle::GetDefaultFontStyle("Regular", Size); }

	/** Tracking is in 1/1000 em. Small caps labels read better with some air. */
	inline FSlateFontInfo Bold(int32 Size, int32 Tracking = 0)
	{
		FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", Size);
		Font.LetterSpacing = Tracking;
		return Font;
	}
}

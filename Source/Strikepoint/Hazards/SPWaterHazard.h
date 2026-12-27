// The sea, as far as the rules are concerned. Independent of whatever draws the water.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SPWaterHazard.generated.h"

class UBoxComponent;

UCLASS()
class STRIKEPOINT_API ASPWaterHazard : public AActor
{
	GENERATED_BODY()

public:
	ASPWaterHazard();

	/** Full size in cm. The top face is the water surface. */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Water")
	FVector Size = FVector(60000, 60000, 1000);

	virtual void OnConstruction(const FTransform& Transform) override;

private:
	UFUNCTION()
	void HandleOverlap(UPrimitiveComponent* Component, AActor* Other, UPrimitiveComponent* OtherComponent,
		int32 BodyIndex, bool bFromSweep, const FHitResult& Sweep);

	UPROPERTY(VisibleAnywhere, Category = "Water")
	TObjectPtr<UBoxComponent> Box;
};

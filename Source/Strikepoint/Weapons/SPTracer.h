// A streak from the muzzle to the hit point that fades in a few frames.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SPTracer.generated.h"

class UStaticMeshComponent;

UCLASS()
class STRIKEPOINT_API ASPTracer : public AActor
{
	GENERATED_BODY()

public:
	ASPTracer();

	static void Spawn(UWorld* World, const FVector& From, const FVector& To);
	virtual void Tick(float DeltaTime) override;

private:
	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> Streak;

	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	float Travelled = 0.f;
};

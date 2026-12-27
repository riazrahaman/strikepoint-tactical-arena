// The operator on the home screen, holding the chosen primary weapon.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SPMenuOperator.generated.h"

class USkeletalMeshComponent;

UCLASS()
class STRIKEPOINT_API ASPMenuOperator : public AActor
{
	GENERATED_BODY()

public:
	ASPMenuOperator();

	/** Shows the current choices from the catalog. */
	UFUNCTION()
	void Refresh();

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY()
	TObjectPtr<USkeletalMeshComponent> Body;

	UPROPERTY()
	TObjectPtr<USkeletalMeshComponent> Weapon;
};

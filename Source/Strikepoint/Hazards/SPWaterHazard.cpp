#include "Hazards/SPWaterHazard.h"

#include "Components/BoxComponent.h"
#include "Core/SPCharacter.h"
#include "Core/SPGameMode.h"
#include "Engine/World.h"

ASPWaterHazard::ASPWaterHazard()
{
	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	SetRootComponent(Box);
	Box->SetBoxExtent(Size / 2);
	Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Box->SetCollisionResponseToAllChannels(ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	Box->SetCanEverAffectNavigation(false);
	Box->OnComponentBeginOverlap.AddDynamic(this, &ASPWaterHazard::HandleOverlap);
}

void ASPWaterHazard::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Box->SetBoxExtent(Size / 2);
}

void ASPWaterHazard::HandleOverlap(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, int32, bool, const FHitResult&)
{
	ASPGameMode* GameMode = GetWorld()->GetAuthGameMode<ASPGameMode>();
	if (ASPCharacter* Character = Cast<ASPCharacter>(Other); Character && GameMode)
	{
		GameMode->HandleWaterFall(Character);
	}
}

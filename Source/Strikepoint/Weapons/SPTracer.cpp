#include "Weapons/SPTracer.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float TracerSpeed = 40000.f;    // cm per second, slow enough to see
	constexpr float TracerLength = 350.f;
}

ASPTracer::ASPTracer()
{
	PrimaryActorTick.bCanEverTick = true;
	Streak = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Streak"));
	SetRootComponent(Streak);
	Streak->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Streak->SetCastShadow(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	Streak->SetStaticMesh(Cube.Object);
	static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> Glow(TEXT("/Game/Strikepoint/Materials/Masters/M_Tracer.M_Tracer"));
	if (Glow.Succeeded())
	{
		Streak->SetMaterial(0, Glow.Get());
	}
}

void ASPTracer::Spawn(UWorld* World, const FVector& From, const FVector& To)
{
	const FVector Path = To - From;
	if (Path.SizeSquared() < FMath::Square(TracerLength))
	{
		return;                         // too short to see
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ASPTracer* Tracer = World->SpawnActor<ASPTracer>(From, Path.Rotation(), Params))
	{
		Tracer->Start = From;
		Tracer->End = To;
		Tracer->SetActorScale3D(FVector(TracerLength / 100.f, 0.015f, 0.015f));
		Tracer->SetLifeSpan(1.f);
	}
}

void ASPTracer::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Travelled += TracerSpeed * DeltaTime;
	const float Total = FVector::Dist(Start, End);
	if (Travelled >= Total)
	{
		Destroy();
		return;
	}
	SetActorLocation(FMath::Lerp(Start, End, Travelled / Total));
}

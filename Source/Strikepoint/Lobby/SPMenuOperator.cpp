#include "Lobby/SPMenuOperator.h"

#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/SPSettings.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/SkeletalMesh.h"

ASPMenuOperator::ASPMenuOperator()
{
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(RootComponent);
	Body->SetRelativeRotation(FRotator(0, -90, 0));
	Weapon = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Weapon"));
	Weapon->SetupAttachment(Body);
}

void ASPMenuOperator::BeginPlay()
{
	Super::BeginPlay();
	USPCatalogSubsystem* Catalog = GetGameInstance()->GetSubsystem<USPCatalogSubsystem>();
	Catalog->EnsureReady();
	Catalog->OnSelectionChanged.AddUniqueDynamic(this, &ASPMenuOperator::Refresh);
	Refresh();
}

void ASPMenuOperator::Refresh()
{
	const USPCatalogSubsystem* Catalog = GetGameInstance()->GetSubsystem<USPCatalogSubsystem>();
	const USPSettings* Settings = GetDefault<USPSettings>();
	USkeletalMesh* Mesh = Catalog->SelectedOperator ? Catalog->SelectedOperator->BodyMesh.LoadSynchronous() : nullptr;
	Body->SetSkeletalMeshAsset(Mesh ? Mesh : Settings->FallbackBody.LoadSynchronous());
	if (UAnimSequence* Idle = Settings->MenuIdle.LoadSynchronous())
	{
		Body->PlayAnimation(Idle, true);
	}
	Weapon->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Settings->HandSocket);
	Weapon->SetRelativeTransform(Settings->HandGrip);
	Weapon->SetSkeletalMeshAsset(Catalog->SelectedPrimary ? Catalog->SelectedPrimary->Mesh.LoadSynchronous() : nullptr);
	Weapon->SetVisibility(Body->GetSkeletalMeshAsset() != nullptr);
}

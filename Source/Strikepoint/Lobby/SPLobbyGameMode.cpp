#include "Lobby/SPLobbyGameMode.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameMapsSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Lobby/SPMenuOperator.h"
#include "Misc/PackageName.h"
#include "UI/SSPHomeScreen.h"

namespace
{
	// Low over the water off the port side. The ship and the operator fill the right half; panels cover the left.
	const FVector CameraPlace(10900.f, -15000.f, -480.f);
	const FRotator CameraTurn(1.5f, 110.f, 0.f);
	const FVector OperatorOffset(250.f, 78.f, -108.f);     // from the camera: forward, right, up to the feet
}

ASPLobbyGameMode::ASPLobbyGameMode()
{
	DefaultPawnClass = nullptr;
	PlayerControllerClass = ASPLobbyController::StaticClass();
}

void ASPLobbyGameMode::Open(const UObject* Context)
{
	UGameplayStatics::OpenLevel(Context, FName(*FPackageName::ObjectPathToPackageName(UGameMapsSettings::GetGameDefaultMap())), true,
		TEXT("game=") + StaticClass()->GetPathName());
}

void ASPLobbyController::BeginPlay()
{
	Super::BeginPlay();
	if (!IsLocalController())
	{
		return;
	}
	ACameraActor* View = GetWorld()->SpawnActor<ACameraActor>(CameraPlace, CameraTurn);
	View->GetCameraComponent()->SetFieldOfView(58.f);
	View->GetCameraComponent()->SetConstraintAspectRatio(false);
	SetViewTarget(View);

	const FTransform Eye(CameraTurn, CameraPlace);
	Operator = GetWorld()->SpawnActor<ASPMenuOperator>(Eye.TransformPosition(OperatorOffset), FRotator(0, CameraTurn.Yaw + 170, 0));

	SetShowMouseCursor(true);
	SetInputMode(FInputModeUIOnly());
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport())
	{
		SAssignNew(Screen, SSPHomeScreen).World(GetWorld()).Operator(Operator);
		Viewport->AddViewportWidgetContent(Screen.ToSharedRef(), 10);
	}
}

void ASPLobbyController::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport(); Viewport && Screen)
	{
		Viewport->RemoveViewportWidgetContent(Screen.ToSharedRef());
	}
	Screen.Reset();
	Super::EndPlay(Reason);
}

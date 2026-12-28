#include "Lobby/SPLobbyGameMode.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameMapsSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "UI/SSPHomeScreen.h"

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
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	if (!IsLocalController() || !Viewport)
	{
		return;
	}
	SetShowMouseCursor(true);
	SetInputMode(FInputModeUIOnly());
	SAssignNew(Screen, SSPHomeScreen).World(GetWorld());
	Viewport->AddViewportWidgetContent(Screen.ToSharedRef(), 10);
	Viewport->bDisableWorldRendering = true;
}

void ASPLobbyController::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport(); Viewport && Screen)
	{
		Viewport->bDisableWorldRendering = false;
		Viewport->RemoveViewportWidgetContent(Screen.ToSharedRef());
	}
	Screen.Reset();
	Super::EndPlay(Reason);
}

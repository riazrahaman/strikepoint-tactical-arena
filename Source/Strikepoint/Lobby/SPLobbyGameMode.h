// The home screen. It covers the whole window, so the level behind it is not drawn.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "SPLobbyGameMode.generated.h"

class SSPHomeScreen;

UCLASS()
class STRIKEPOINT_API ASPLobbyGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ASPLobbyGameMode();

	/** Goes to the home screen from anywhere. */
	static void Open(const UObject* Context);
};

UCLASS()
class STRIKEPOINT_API ASPLobbyController : public APlayerController
{
	GENERATED_BODY()

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	TSharedPtr<SSPHomeScreen> Screen;
};

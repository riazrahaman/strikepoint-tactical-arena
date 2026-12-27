// The home screen. Runs on the Cargo Ship level with a fixed camera, so the real map is the backdrop.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/PlayerController.h"
#include "SPLobbyGameMode.generated.h"

class ASPMenuOperator;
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
	UPROPERTY()
	TObjectPtr<ASPMenuOperator> Operator;

	TSharedPtr<SSPHomeScreen> Screen;
};

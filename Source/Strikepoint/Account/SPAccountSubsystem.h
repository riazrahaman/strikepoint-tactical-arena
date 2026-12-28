// Who is playing: a guest or a Google account, plus their record and preferences on this PC.
// There is no game server, so signing in only supplies a name. The game never asks for the email address.
#pragma once

#include "CoreMinimal.h"
#include "HttpResultCallback.h"
#include "HttpRouteHandle.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "SPAccountSubsystem.generated.h"

class IHttpRouter;
struct FHttpServerRequest;

UENUM()
enum class ESPSignInState : uint8
{
	SignedOut,
	WaitingForBrowser,
	Finishing,
	Guest,
	Google,
	Failed
};

UCLASS()
class STRIKEPOINT_API USPAccountSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** Opens Google's page in the player's own browser. The game never sees the password. */
	void SignInWithGoogle();
	void CancelSignIn();
	void PlayAsGuest();
	void SignOut();

	bool HasGoogleSetup() const;
	bool IsReadyToPlay() const { return State == ESPSignInState::Guest || State == ESPSignInState::Google; }

	ESPSignInState State = ESPSignInState::SignedOut;
	FString DisplayName;
	FText Problem;

	// Record on this PC
	int32 Matches = 0;
	int32 Wins = 0;
	int32 Kills = 0;
	int32 GetLevel() const { return 1 + Kills / 10; }
	int32 GetCredits() const { return Kills * 10 + Wins * 100; }

	/** Bronze IV up to Gold I. One step for every three wins. */
	FText GetRank() const;
	void AddMatch(bool bWon, int32 MatchKills);

	// Preferences
	float MouseSensitivity = 1.f;
	void SavePreferences();

private:
	bool StartListener();
	void StopListener();
	bool HandleRedirect(const FHttpServerRequest& Request, const FHttpResultCallback& Respond);
	void ExchangeCode(const FString& Code);
	void FetchName(const FString& AccessToken);
	void Finish(const FString& Name);
	void Fail(const FText& Reason);
	void Save() const;

	TSharedPtr<IHttpRouter> Router;
	FHttpRouteHandle Route;
	FTimerHandle Timeout;
	uint32 Port = 0;
	FString Verifier;
	FString StateToken;
};

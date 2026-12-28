#include "Account/SPAccountSubsystem.h"

#include "Core/SPSettings.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "GenericPlatform/GenericPlatformHttp.h"
#include "HAL/PlatformProcess.h"
#include "HttpModule.h"
#include "HttpPath.h"
#include "HttpServerModule.h"
#include "HttpServerRequest.h"
#include "HttpServerResponse.h"
#include "IHttpRouter.h"
#include "Interfaces/IHttpRequest.h"
#include "Interfaces/IHttpResponse.h"
#include "Misc/Base64.h"
#include "Misc/ConfigCacheIni.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "TimerManager.h"

// OpenSSL has a type named UI, which clashes with the engine's UI namespace.
#define UI UI_ST
THIRD_PARTY_INCLUDES_START
#include <openssl/rand.h>
#include <openssl/sha.h>
THIRD_PARTY_INCLUDES_END
#undef UI

#define LOCTEXT_NAMESPACE "SPAccount"

DEFINE_LOG_CATEGORY_STATIC(LogSPAccount, Log, All);

namespace
{
	const TCHAR* Section = TEXT("Strikepoint.Account");
	const TCHAR* RedirectPath = TEXT("/callback");
	constexpr float BrowserTimeout = 300.f;

	/** URL-safe random text from the system's secure generator. */
	FString MakeToken()
	{
		uint8 Bytes[32];
		verify(RAND_bytes(Bytes, sizeof(Bytes)) == 1);
		FString Token = FBase64::Encode(Bytes, sizeof(Bytes), EBase64Mode::UrlSafe);
		Token.ReplaceInline(TEXT("="), TEXT(""));
		return Token;
	}

	FString MakeChallenge(const FString& Verifier)
	{
		const FTCHARToUTF8 Text(*Verifier);
		uint8 Hash[SHA256_DIGEST_LENGTH];
		SHA256(reinterpret_cast<const uint8*>(Text.Get()), Text.Length(), Hash);
		FString Challenge = FBase64::Encode(Hash, sizeof(Hash), EBase64Mode::UrlSafe);
		Challenge.ReplaceInline(TEXT("="), TEXT(""));
		return Challenge;
	}

	FString MakeQuery(const TArray<TPair<FString, FString>>& Fields)
	{
		TArray<FString> Parts;
		for (const TPair<FString, FString>& Field : Fields)
		{
			Parts.Add(Field.Key + TEXT("=") + FGenericPlatformHttp::UrlEncode(Field.Value));
		}
		return FString::Join(Parts, TEXT("&"));
	}

	TSharedPtr<FJsonObject> ReadJson(FHttpResponsePtr Response, bool bOk)
	{
		TSharedPtr<FJsonObject> Json;
		if (bOk && Response.IsValid())
		{
			FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Response->GetContentAsString()), Json);
		}
		return Json;
	}
}

void USPAccountSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Kind;
	GConfig->GetString(Section, TEXT("Kind"), Kind, GGameUserSettingsIni);
	GConfig->GetString(Section, TEXT("Name"), DisplayName, GGameUserSettingsIni);
	GConfig->GetInt(Section, TEXT("Matches"), Matches, GGameUserSettingsIni);
	GConfig->GetInt(Section, TEXT("Wins"), Wins, GGameUserSettingsIni);
	GConfig->GetInt(Section, TEXT("Kills"), Kills, GGameUserSettingsIni);
	GConfig->GetFloat(Section, TEXT("MouseSensitivity"), MouseSensitivity, GGameUserSettingsIni);
	State = Kind == TEXT("Google") ? ESPSignInState::Google : Kind == TEXT("Guest") ? ESPSignInState::Guest : ESPSignInState::SignedOut;
}

void USPAccountSubsystem::Deinitialize()
{
	StopListener();
	Super::Deinitialize();
}

bool USPAccountSubsystem::HasGoogleSetup() const
{
	return !GetDefault<USPSettings>()->GoogleClientId.IsEmpty();
}

// ------------------------------------------------------------------ sign-in
// Google's flow for installed apps: the browser comes back to a listener on this PC, and the
// verifier (PKCE) proves that the program finishing the sign-in is the one that started it.
// https://developers.google.com/identity/protocols/oauth2/native-app

void USPAccountSubsystem::SignInWithGoogle()
{
	if (State == ESPSignInState::WaitingForBrowser || State == ESPSignInState::Finishing)
	{
		return;
	}
	if (!HasGoogleSetup() || !StartListener())
	{
		Fail(LOCTEXT("NoListener", "Google sign-in could not start on this PC. You can play as a guest."));
		return;
	}
	Verifier = MakeToken();
	StateToken = MakeToken();
	State = ESPSignInState::WaitingForBrowser;

	const FString Url = TEXT("https://accounts.google.com/o/oauth2/v2/auth?") + MakeQuery({
		{ TEXT("client_id"), GetDefault<USPSettings>()->GoogleClientId },
		{ TEXT("redirect_uri"), FString::Printf(TEXT("http://127.0.0.1:%u%s"), Port, RedirectPath) },
		{ TEXT("response_type"), TEXT("code") },
		{ TEXT("scope"), TEXT("openid profile") },
		{ TEXT("code_challenge"), MakeChallenge(Verifier) },
		{ TEXT("code_challenge_method"), TEXT("S256") },
		{ TEXT("state"), StateToken } });
	FString Error;
	FPlatformProcess::LaunchURL(*Url, nullptr, &Error);
	if (!Error.IsEmpty())
	{
		Fail(LOCTEXT("NoBrowser", "Your browser could not be opened. You can play as a guest."));
		return;
	}
	GetGameInstance()->GetTimerManager().SetTimer(Timeout, FTimerDelegate::CreateWeakLambda(this, [this]
	{
		Fail(LOCTEXT("TimedOut", "Sign-in took too long. Please try again."));
	}), BrowserTimeout, false);
}

bool USPAccountSubsystem::StartListener()
{
	StopListener();
	for (int32 Try = 0; Try < 8 && !Router; ++Try)
	{
		Port = FMath::RandRange(49200, 65000);
		Router = FHttpServerModule::Get().GetHttpRouter(Port, /* bFailOnBindFailure */ true);
	}
	if (!Router)
	{
		return false;
	}
	Route = Router->BindRoute(FHttpPath(RedirectPath), EHttpServerRequestVerbs::VERB_GET,
		FHttpRequestHandler::CreateUObject(this, &USPAccountSubsystem::HandleRedirect));
	FHttpServerModule::Get().StartAllListeners();
	return Route.IsValid();
}

void USPAccountSubsystem::StopListener()
{
	if (Router && Route)
	{
		Router->UnbindRoute(Route);
		FHttpServerModule::Get().StopAllListeners();
	}
	Route.Reset();
	Router.Reset();
}

bool USPAccountSubsystem::HandleRedirect(const FHttpServerRequest& Request, const FHttpResultCallback& Respond)
{
	const FString* Code = Request.QueryParams.Find(TEXT("code"));
	const FString* Returned = Request.QueryParams.Find(TEXT("state"));
	const bool bOurs = State == ESPSignInState::WaitingForBrowser && Returned && *Returned == StateToken;
	const bool bAccepted = bOurs && Code;

	const FString Message = bAccepted ? TEXT("Signed in. You can close this tab and go back to the game.")
		: TEXT("Sign-in was not completed. You can close this tab and go back to the game.");
	Respond(FHttpServerResponse::Create(FString::Printf(
		TEXT("<!doctype html><meta charset=utf-8><title>Strikepoint</title>")
		TEXT("<body style=\"background:#0b1216;color:#e4e9ea;font:20px system-ui;display:grid;place-items:center;height:90vh\">%s"),
		*Message), TEXT("text/html")));

	if (!bOurs)
	{
		return true;                    // a stray or forged request changes nothing
	}
	// The listener can't be closed from inside its own callback, so continue on the next tick.
	const FString CodeText = Code ? *Code : FString();
	State = ESPSignInState::Finishing;
	FTimerHandle Unused;
	GetGameInstance()->GetTimerManager().SetTimer(Unused, FTimerDelegate::CreateWeakLambda(this, [this, CodeText]
	{
		StopListener();
		if (CodeText.IsEmpty())
		{
			Fail(LOCTEXT("Declined", "Google sign-in was cancelled."));
			return;
		}
		ExchangeCode(CodeText);
	}), 0.5f, false);
	return true;
}

void USPAccountSubsystem::ExchangeCode(const FString& Code)
{
	const USPSettings* Settings = GetDefault<USPSettings>();
	TArray<TPair<FString, FString>> Fields = {
		{ TEXT("client_id"), Settings->GoogleClientId },
		{ TEXT("code"), Code },
		{ TEXT("code_verifier"), Verifier },
		{ TEXT("grant_type"), TEXT("authorization_code") },
		{ TEXT("redirect_uri"), FString::Printf(TEXT("http://127.0.0.1:%u%s"), Port, RedirectPath) } };
	if (!Settings->GoogleClientSecret.IsEmpty())
	{
		Fields.Emplace(TEXT("client_secret"), Settings->GoogleClientSecret);
	}

	const TSharedRef<IHttpRequest> Request = FHttpModule::Get().CreateRequest();
	Request->SetURL(TEXT("https://oauth2.googleapis.com/token"));
	Request->SetVerb(TEXT("POST"));
	Request->SetHeader(TEXT("Content-Type"), TEXT("application/x-www-form-urlencoded"));
	Request->SetContentAsString(MakeQuery(Fields));
	Request->OnProcessRequestComplete().BindWeakLambda(this, [this](FHttpRequestPtr, FHttpResponsePtr Response, bool bOk)
	{
		const TSharedPtr<FJsonObject> Json = ReadJson(Response, bOk);
		FString Token, Error;
		if (Json && Json->TryGetStringField(TEXT("access_token"), Token))
		{
			FetchName(Token);
			return;
		}
		if (Json)
		{
			Json->TryGetStringField(TEXT("error_description"), Error);
		}
		UE_LOG(LogSPAccount, Warning, TEXT("Google refused the sign-in: %s"), Error.IsEmpty() ? TEXT("no answer") : *Error);
		Fail(LOCTEXT("Refused", "Google did not accept the sign-in. Please try again or play as a guest."));
	});
	Request->ProcessRequest();
}

void USPAccountSubsystem::FetchName(const FString& AccessToken)
{
	const TSharedRef<IHttpRequest> Request = FHttpModule::Get().CreateRequest();
	Request->SetURL(TEXT("https://openidconnect.googleapis.com/v1/userinfo"));
	Request->SetVerb(TEXT("GET"));
	Request->SetHeader(TEXT("Authorization"), TEXT("Bearer ") + AccessToken);
	Request->OnProcessRequestComplete().BindWeakLambda(this, [this](FHttpRequestPtr, FHttpResponsePtr Response, bool bOk)
	{
		const TSharedPtr<FJsonObject> Json = ReadJson(Response, bOk);
		FString Name;
		// First name only: other players see it, so the full name stays out of the match.
		if (!Json || !(Json->TryGetStringField(TEXT("given_name"), Name) || Json->TryGetStringField(TEXT("name"), Name)))
		{
			Fail(LOCTEXT("NoName", "Google answered without a name. Please try again or play as a guest."));
			return;
		}
		Finish(Name);
	});
	Request->ProcessRequest();
}

void USPAccountSubsystem::Finish(const FString& Name)
{
	if (State != ESPSignInState::Finishing)
	{
		return;                         // cancelled meanwhile
	}
	GetGameInstance()->GetTimerManager().ClearTimer(Timeout);
	DisplayName = Name.Left(20);
	State = ESPSignInState::Google;
	Problem = FText::GetEmpty();
	Save();
}

void USPAccountSubsystem::Fail(const FText& Reason)
{
	GetGameInstance()->GetTimerManager().ClearTimer(Timeout);
	StopListener();
	State = ESPSignInState::Failed;
	Problem = Reason;
}

void USPAccountSubsystem::CancelSignIn()
{
	GetGameInstance()->GetTimerManager().ClearTimer(Timeout);
	StopListener();
	State = ESPSignInState::SignedOut;
}

void USPAccountSubsystem::PlayAsGuest()
{
	CancelSignIn();
	DisplayName = FString::Printf(TEXT("Guest %d"), FMath::RandRange(100, 999));
	State = ESPSignInState::Guest;
	Problem = FText::GetEmpty();
	Save();
}

void USPAccountSubsystem::SignOut()
{
	CancelSignIn();
	DisplayName.Reset();
	Save();
}

// ------------------------------------------------------------------ record

void USPAccountSubsystem::AddMatch(bool bWon, int32 MatchKills)
{
	++Matches;
	Wins += bWon ? 1 : 0;
	Kills += FMath::Max(MatchKills, 0);
	Save();
}

FText USPAccountSubsystem::GetRank() const
{
	const FText Metals[] = { LOCTEXT("Bronze", "BRONZE"), LOCTEXT("Silver", "SILVER"), LOCTEXT("Gold", "GOLD") };
	const TCHAR* Steps[] = { TEXT("IV"), TEXT("III"), TEXT("II"), TEXT("I") };
	const int32 Step = FMath::Min(Wins / 3, 11);
	return FText::Format(INVTEXT("{0} {1}"), Metals[Step / 4], FText::FromString(Steps[Step % 4]));
}

void USPAccountSubsystem::SavePreferences()
{
	Save();
}

void USPAccountSubsystem::Save() const
{
	const TCHAR* Kind = State == ESPSignInState::Google ? TEXT("Google") : State == ESPSignInState::Guest ? TEXT("Guest") : TEXT("");
	GConfig->SetString(Section, TEXT("Kind"), Kind, GGameUserSettingsIni);
	GConfig->SetString(Section, TEXT("Name"), *DisplayName, GGameUserSettingsIni);
	GConfig->SetInt(Section, TEXT("Matches"), Matches, GGameUserSettingsIni);
	GConfig->SetInt(Section, TEXT("Wins"), Wins, GGameUserSettingsIni);
	GConfig->SetInt(Section, TEXT("Kills"), Kills, GGameUserSettingsIni);
	GConfig->SetFloat(Section, TEXT("MouseSensitivity"), MouseSensitivity, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}

#undef LOCTEXT_NAMESPACE

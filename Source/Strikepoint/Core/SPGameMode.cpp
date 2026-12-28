#include "Core/SPGameMode.h"

#include "Account/SPAccountSubsystem.h"
#include "AI/SPBotController.h"
#include "Core/SPCharacter.h"
#include "Core/SPGameState.h"
#include "Core/SPPlayerController.h"
#include "Core/SPPlayerState.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "Lobby/SPLobbyGameMode.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogSPMatch, Log, All);

namespace
{
	constexpr float ResultsTime = 12.f;
	const TCHAR* BotNames[] = { TEXT("Harrow"), TEXT("Kestrel"), TEXT("Dune"), TEXT("Moss"), TEXT("Tarn"),
		TEXT("Quill"), TEXT("Ember"), TEXT("Slate"), TEXT("Wren"), TEXT("Flint") };
}

ASPGameMode::ASPGameMode()
{
	GameStateClass = ASPGameState::StaticClass();
	PlayerStateClass = ASPPlayerState::StaticClass();
	PlayerControllerClass = ASPPlayerController::StaticClass();
	DefaultPawnClass = ASPCharacter::StaticClass();
}

void ASPGameMode::InitGameState()
{
	Super::InitGameState();

	Catalog = GetGameInstance()->GetSubsystem<USPCatalogSubsystem>();
	Catalog->EnsureReady();

	MatchState = GetGameState<ASPGameState>();
	MatchState->Rules = Catalog->SelectedRules ? Catalog->SelectedRules.Get() : GetMutableDefault<USPMatchRules>();
}

const USPMatchRules& ASPGameMode::GetRules() const
{
	return *MatchState->Rules;
}

void ASPGameMode::StartPlay()
{
	Super::StartPlay();

	SpawnBots();
	MatchState->Phase = ESPMatchPhase::Playing;
	MatchState->PhaseEndTime = GetRules().TimeLimit > 0.f ? GetWorld()->GetTimeSeconds() + GetRules().TimeLimit : 0.0;
	GetWorldTimerManager().SetTimer(ClockTimer, this, &ASPGameMode::CheckClock, 0.25f, true);
}

void ASPGameMode::HandleStartingNewPlayer_Implementation(APlayerController* NewPlayer)
{
	GiveLoadout(NewPlayer, false);
	const USPAccountSubsystem* Account = GetGameInstance()->GetSubsystem<USPAccountSubsystem>();
	if (NewPlayer->IsLocalController() && NewPlayer->PlayerState && !Account->DisplayName.IsEmpty())
	{
		NewPlayer->PlayerState->SetPlayerName(Account->DisplayName);
	}
	Super::HandleStartingNewPlayer_Implementation(NewPlayer);
}

void ASPGameMode::GiveLoadout(AController* Player, bool bRandom)
{
	ASPPlayerState* State = Player->GetPlayerState<ASPPlayerState>();
	if (!State)
	{
		return;
	}

	State->Operator = Catalog->SelectedOperator;
	State->Skin = static_cast<uint8>(Catalog->GetSelectedSkin());
	State->Primary = Catalog->SelectedPrimary;
	State->Secondary = Catalog->SelectedSecondary;
	if (bRandom && !Catalog->Operators.IsEmpty())
	{
		State->Operator = Catalog->Operators[FMath::RandHelper(Catalog->Operators.Num())];
		State->Skin = static_cast<uint8>(FMath::RandHelper(State->Operator->Skins.Num()));
	}
	if (bRandom)
	{
		// Bots bring what they like, except the sniper rifle: it is no fun to be on the other end of it
		for (const ESPWeaponSlot Slot : { ESPWeaponSlot::Primary, ESPWeaponSlot::Secondary })
		{
			TArray<USPWeaponData*> Choices;
			for (USPWeaponData* Weapon : Catalog->Weapons)
			{
				if (Weapon && Weapon->Slot == Slot && Weapon->FireMode != ESPFireMode::ManualCycle && !Weapon->Mesh.IsNull())
				{
					Choices.Add(Weapon);
				}
			}
			if (!Choices.IsEmpty())
			{
				(Slot == ESPWeaponSlot::Primary ? State->Primary : State->Secondary) = Choices[FMath::RandHelper(Choices.Num())];
			}
		}
	}
}

void ASPGameMode::SpawnBots()
{
	const int32 Offset = FMath::RandHelper(UE_ARRAY_COUNT(BotNames));
	for (int32 Index = 0; Index < GetRules().BotCount; ++Index)
	{
		ASPBotController* Bot = GetWorld()->SpawnActor<ASPBotController>();
		if (!Bot)
		{
			continue;
		}
		if (Bot->PlayerState)
		{
			Bot->PlayerState->SetPlayerName(BotNames[(Offset + Index) % UE_ARRAY_COUNT(BotNames)]);
		}
		GiveLoadout(Bot, true);
		RestartPlayer(Bot);
		UE_LOG(LogSPMatch, Log, TEXT("Bot %s: %s"), Bot->PlayerState ? *Bot->PlayerState->GetPlayerName() : TEXT("?"),
			Bot->GetPawn() ? *Bot->GetPawn()->GetActorLocation().ToCompactString() : TEXT("no body"));
	}
}

// ------------------------------------------------------------------ spawning

AActor* ASPGameMode::ChoosePlayerStart_Implementation(AController* Player)
{
	TArray<TPair<float, APlayerStart*>> Options;

	for (TActorIterator<APlayerStart> Start(GetWorld()); Start; ++Start)
	{
		const FVector Eyes = Start->GetActorLocation() + FVector(0, 0, 60);
		float Safety = 10000.f;

		for (TActorIterator<ASPCharacter> Other(GetWorld()); Other; ++Other)
		{
			if (!Other->IsAlive() || Other->GetController() == Player)
			{
				continue;
			}
			const float Distance = FVector::Dist(Eyes, Other->GetActorLocation());
			Safety = FMath::Min(Safety, Distance);
			if (Distance < 150.f)
			{
				Safety = -20000.f;       // somebody is standing on it
				break;
			}

			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(SPSpawnSight), false, *Other);
			if (!GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Other->GetPawnViewLocation(), ECC_Visibility, Params))
			{
				Safety -= 5000.f;        // an enemy would see the spawn
			}
		}
		Options.Emplace(Safety, *Start);
	}

	if (Options.IsEmpty())
	{
		return Super::ChoosePlayerStart_Implementation(Player);
	}

	Options.Sort([](const TPair<float, APlayerStart*>& A, const TPair<float, APlayerStart*>& B) { return A.Key > B.Key; });

	// Pick among the best three, but only those nearly as safe as the best, so spawns stay unpredictable.
	int32 Good = 1;
	while (Good < FMath::Min(3, Options.Num()) && Options[Good].Key > Options[0].Key - 1500.f)
	{
		++Good;
	}
	return Options[FMath::RandHelper(Good)].Value;
}

void ASPGameMode::QueueRespawn(AController* Player, float Delay)
{
	if (!Player)
	{
		return;
	}
	FTimerHandle Unused;
	GetWorldTimerManager().SetTimer(Unused,
		FTimerDelegate::CreateUObject(this, &ASPGameMode::Respawn, TWeakObjectPtr<AController>(Player)),
		FMath::Max(Delay, 0.05f), false);
}

void ASPGameMode::Respawn(TWeakObjectPtr<AController> Player)
{
	if (!Player.IsValid() || !MatchState->IsFighting())
	{
		return;
	}
	if (APawn* Old = Player->GetPawn())
	{
		Player->UnPossess();
		Old->SetLifeSpan(6.f);
	}
	RestartPlayer(Player.Get());
}

// ------------------------------------------------------------------ scoring

void ASPGameMode::HandleKilled(ASPCharacter* Victim, AController* Killer, const USPWeaponData* Weapon, bool bHeadshot)
{
	Score(Victim, Killer, Weapon ? Weapon->DisplayName : FText::GetEmpty(), bHeadshot, false);
	QueueRespawn(Victim->GetController(), GetRules().RespawnDelay);
}

void ASPGameMode::HandleWaterFall(ASPCharacter* Victim)
{
	if (!Victim || Victim->HasFallenIn())
	{
		return;
	}
	const bool bWasAlive = Victim->IsAlive();
	AController* Killer = Victim->GetRecentAttacker(GetRules().KnockInCreditTime);
	Victim->EnterWater();
	if (!bWasAlive)
	{
		return;                         // shot first, already scored and waiting to respawn
	}

	Score(Victim, Killer, FText::GetEmpty(), false, true);
	QueueRespawn(Victim->GetController(), GetRules().WaterRespawnDelay);
}

void ASPGameMode::Score(ASPCharacter* Victim, AController* Killer, const FText& WeaponName, bool bHeadshot, bool bWater)
{
	if (!MatchState->IsFighting())
	{
		return;
	}
	const USPMatchRules& Rules = GetRules();
	ASPPlayerState* VictimState = Victim->GetPlayerState<ASPPlayerState>();
	ASPPlayerState* KillerState = Killer ? Killer->GetPlayerState<ASPPlayerState>() : nullptr;
	if (KillerState == VictimState)
	{
		KillerState = nullptr;
	}

	if (VictimState)
	{
		if (!bWater || KillerState || Rules.bWaterFallCountsAsDeath)
		{
			++VictimState->Deaths;
		}
		if (bWater && Rules.WaterFallKillPenalty > 0)
		{
			VictimState->AddKills(-Rules.WaterFallKillPenalty);
		}
	}
	if (KillerState)
	{
		KillerState->AddKills(1);
		if (ASPPlayerController* Human = Cast<ASPPlayerController>(Killer))
		{
			Human->ClientKillConfirmed(VictimState ? VictimState->GetPlayerName() : FString());
		}
	}

	FSPKillEvent Event;
	Event.Killer = KillerState ? KillerState->GetPlayerName() : FString();
	Event.Victim = VictimState ? VictimState->GetPlayerName() : FString();
	Event.Weapon = WeaponName;
	Event.bHeadshot = bHeadshot;
	Event.bWater = bWater;
	MatchState->MulticastKill(Event);
	UE_LOG(LogSPMatch, Log, TEXT("%s: %s by %s with %s%s"), bWater ? TEXT("Water") : TEXT("Kill"), *Event.Victim,
		Event.Killer.IsEmpty() ? TEXT("nobody") : *Event.Killer, *WeaponName.ToString(), bHeadshot ? TEXT(", head") : TEXT(""));

	if (!KillerState)
	{
		return;
	}
	const bool bWonSuddenDeath = MatchState->Phase == ESPMatchPhase::SuddenDeath && TiedLeaders.Contains(KillerState);
	const bool bReachedLimit = Rules.KillLimit > 0 && KillerState->Kills >= Rules.KillLimit;
	if (bWonSuddenDeath || bReachedLimit)
	{
		EndMatch(KillerState);
	}
}

// ------------------------------------------------------------------ clock and result

TArray<ASPPlayerState*> ASPGameMode::GetLeaders() const
{
	TArray<ASPPlayerState*> Ranking = MatchState->GetRanking();
	return Ranking.FilterByPredicate([&Ranking](const ASPPlayerState* Entry) { return Entry->Kills == Ranking[0]->Kills; });
}

void ASPGameMode::CheckClock()
{
	if (MatchState->IsFighting() && MatchState->PhaseEndTime > 0.0 && GetWorld()->GetTimeSeconds() >= MatchState->PhaseEndTime)
	{
		HandleTimeUp();
	}
}

void ASPGameMode::HandleTimeUp()
{
	const TArray<ASPPlayerState*> Leaders = GetLeaders();
	const USPMatchRules& Rules = GetRules();
	if (Leaders.IsEmpty())
	{
		EndMatch(nullptr);
	}
	else if (Leaders.Num() == 1)
	{
		EndMatch(Leaders[0]);
	}
	else if (Rules.TieBreak == ESPTieBreak::SharedWin)
	{
		EndMatch(nullptr);
	}
	else if (Rules.TieBreak == ESPTieBreak::SuddenDeath && MatchState->Phase == ESPMatchPhase::Playing && Rules.SuddenDeathTime > 0.f)
	{
		TiedLeaders.Reset();
		for (ASPPlayerState* Leader : Leaders)
		{
			TiedLeaders.Add(Leader);
		}
		MatchState->Phase = ESPMatchPhase::SuddenDeath;
		MatchState->PhaseEndTime = GetWorld()->GetTimeSeconds() + Rules.SuddenDeathTime;
	}
	else
	{
		EndMatch(Leaders[0]);           // ranking already puts fewest deaths first
	}
}

void ASPGameMode::EndMatch(ASPPlayerState* Winner)
{
	if (MatchState->Phase == ESPMatchPhase::Ended)
	{
		return;
	}
	MatchState->Winner = Winner;
	MatchState->Phase = ESPMatchPhase::Ended;
	MatchState->PhaseEndTime = GetWorld()->GetTimeSeconds() + ResultsTime;
	GetWorldTimerManager().ClearTimer(ClockTimer);

	for (TActorIterator<ASPCharacter> Character(GetWorld()); Character; ++Character)
	{
		Character->Freeze();
	}
	if (const APlayerController* Local = GetWorld()->GetFirstPlayerController())
	{
		if (const ASPPlayerState* Me = Local->GetPlayerState<ASPPlayerState>())
		{
			GetGameInstance()->GetSubsystem<USPAccountSubsystem>()->AddMatch(Me == Winner, Me->Kills);
		}
	}
	FTimerHandle Unused;
	GetWorldTimerManager().SetTimer(Unused, this, &ASPGameMode::LeaveMatch, ResultsTime, false);
}

void ASPGameMode::LeaveMatch()
{
	ASPLobbyGameMode::Open(this);
}

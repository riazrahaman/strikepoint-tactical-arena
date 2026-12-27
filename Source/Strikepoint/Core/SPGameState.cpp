#include "Core/SPGameState.h"

#include "Algo/Sort.h"
#include "Core/SPPlayerState.h"
#include "Data/SPDataAssets.h"
#include "Net/UnrealNetwork.h"

float ASPGameState::GetTimeLeft() const
{
	return PhaseEndTime > 0.0 ? static_cast<float>(FMath::Max(0.0, PhaseEndTime - GetServerWorldTimeSeconds())) : -1.f;
}

TArray<ASPPlayerState*> ASPGameState::GetRanking() const
{
	TArray<ASPPlayerState*> Ranking;
	for (APlayerState* Player : PlayerArray)
	{
		if (ASPPlayerState* Entry = Cast<ASPPlayerState>(Player))
		{
			Ranking.Add(Entry);
		}
	}
	Algo::Sort(Ranking, [](const ASPPlayerState* A, const ASPPlayerState* B)
	{
		return ASPPlayerState::RanksAbove(*A, *B);
	});
	return Ranking;
}

void ASPGameState::MulticastKill_Implementation(const FSPKillEvent& Event)
{
	OnKill.Broadcast(Event);
}

void ASPGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASPGameState, Phase);
	DOREPLIFETIME(ASPGameState, PhaseEndTime);
	DOREPLIFETIME(ASPGameState, Rules);
	DOREPLIFETIME(ASPGameState, Winner);
}

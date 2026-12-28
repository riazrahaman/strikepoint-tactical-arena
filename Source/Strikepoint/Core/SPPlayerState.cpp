#include "Core/SPPlayerState.h"

#include "Data/SPDataAssets.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"

ASPPlayerState::ASPPlayerState()
{
	SetNetUpdateFrequency(10.f);
}

void ASPPlayerState::AddKills(int32 Amount)
{
	Kills = FMath::Max(0, Kills + Amount);
	ScoreTime = GetWorld()->GetTimeSeconds();
}

bool ASPPlayerState::RanksAbove(const ASPPlayerState& A, const ASPPlayerState& B)
{
	if (A.Kills != B.Kills)
	{
		return A.Kills > B.Kills;
	}
	if (A.Deaths != B.Deaths)
	{
		return A.Deaths < B.Deaths;
	}
	return A.ScoreTime < B.ScoreTime;
}

void ASPPlayerState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASPPlayerState, Kills);
	DOREPLIFETIME(ASPPlayerState, Deaths);
	DOREPLIFETIME(ASPPlayerState, ScoreTime);
	DOREPLIFETIME(ASPPlayerState, Operator);
	DOREPLIFETIME(ASPPlayerState, Skin);
	DOREPLIFETIME(ASPPlayerState, Primary);
	DOREPLIFETIME(ASPPlayerState, Secondary);
}

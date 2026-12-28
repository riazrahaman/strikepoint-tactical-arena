// Two weapon slots and everything they do: fire, spread, recoil, reload, switch, aim.
// All numbers come from USPWeaponData. The owner decides when, the server decides what was hit.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "SPWeaponComponent.generated.h"

class ASPCharacter;
class USPWeaponData;

USTRUCT(BlueprintType, meta = (ScriptName = "SPWeaponSlotState"))
struct FSPWeaponSlot
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Weapon")
	TObjectPtr<USPWeaponData> Data;

	UPROPERTY(BlueprintReadOnly, Category = "Weapon")
	int32 Magazine = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Weapon")
	int32 Reserve = 0;
};

DECLARE_MULTICAST_DELEGATE(FSPWeaponChanged);

UCLASS()
class STRIKEPOINT_API USPWeaponComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	/** Seconds before a weapon just taken out can fire. */
	static constexpr float SwitchTime = 0.45f;

	USPWeaponComponent();

	/** Fills both slots to the brim. Called on every spawn. */
	void GiveWeapons(USPWeaponData* Primary, USPWeaponData* Secondary);

	void SetTrigger(bool bPulled);
	void SetAiming(bool bAim);
	void Reload();
	void SwitchTo(int32 Slot);
	void SwitchNext() { SwitchTo(1 - Current); }

	/** Lets go of everything. Used on death and at the end of the match. */
	void Stop();

	const FSPWeaponSlot& GetSlot() const { return Slots[Current]; }
	const USPWeaponData* GetData() const { return Slots[Current].Data; }
	int32 GetSlotIndex() const { return Current; }
	bool IsReloading() const { return bReloading; }

	/** 0 when a reload starts, 1 when it is done. Counts each shell on its own. */
	float GetReloadProgress() const;

	bool IsAiming() const { return bAiming && !bReloading; }
	bool IsMagazineEmpty() const { return Slots[Current].Magazine <= 0; }

	/** 0 at the hip, 1 fully aimed. Drives the camera and the weapon pose. */
	float GetAimAlpha() const { return AimAlpha; }

	/** Cone half-angle in degrees right now, including movement. */
	float GetSpread() const;

	FSPWeaponChanged OnWeaponChanged;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* TickFunction) override;
	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	void TryFire();
	void FinishReload();
	void CancelReload();
	void AddRecoil(const USPWeaponData& Data);
	void RecoverRecoil(float DeltaTime);

	UFUNCTION(Server, Reliable)
	void ServerFire(FVector_NetQuantize Start, FVector_NetQuantizeNormal Direction, float Spread);

	UFUNCTION(Server, Reliable)
	void ServerSwitch(int32 Slot);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastShot(const TArray<FVector_NetQuantize>& Ends);

	UFUNCTION()
	void OnRep_Current();

	UPROPERTY(Replicated)
	FSPWeaponSlot Slots[2];

	UPROPERTY(ReplicatedUsing = OnRep_Current)
	int32 Current = 0;

	UPROPERTY()
	TObjectPtr<ASPCharacter> Holder;

	bool bTrigger = false;
	bool bFiredThisPull = false;
	bool bAiming = false;
	bool bReloading = false;
	double NextShotTime = 0.0;
	double ReloadDoneTime = 0.0;
	float AimAlpha = 0.f;

	/** Recoil that has not settled yet, in degrees of pitch. */
	float ClimbToRecover = 0.f;
};

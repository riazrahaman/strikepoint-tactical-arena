// The body every player and bot uses: health, movement, first-person view, death and falling in.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "SPCharacter.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USPWeaponComponent;
class USPWeaponData;

UCLASS()
class STRIKEPOINT_API ASPCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ASPCharacter();

	static constexpr float MaxHealth = 100.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Health")
	float Health = MaxHealth;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Weapon")
	TObjectPtr<USPWeaponComponent> Weapons;

	bool IsAlive() const { return Health > 0.f && !bFellIn; }
	bool HasFallenIn() const { return bFellIn; }
	bool IsHeadHit(const FHitResult& Hit) const;

	/** Server only. */
	void ReceiveShot(float Damage, AController* Attacker, const USPWeaponData* Weapon, bool bHeadshot, const FVector& Direction);
	void EnterWater();
	void EndSpawnProtection() { ProtectedUntil = 0.0; }

	/** Whoever last hurt this character within the given time, or nobody. */
	AController* GetRecentAttacker(float Seconds) const;

	void SetSprinting(bool bSprint);
	bool IsSprinting() const;

	/** Match over: stops moving and shooting. */
	void Freeze();

	FTransform GetMuzzle() const;

	virtual void Tick(float DeltaTime) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void FellOutOfWorld(const UDamageType& DamageType) override;
	virtual FVector GetPawnViewLocation() const override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;

private:
	void Equip();
	void ShowWeapon();
	void Collapse(const FVector& Push);
	void UpdateFootsteps(float DeltaTime);

	UFUNCTION(NetMulticast, Reliable)
	void MulticastDie(FVector_NetQuantizeNormal Push);

	UFUNCTION(NetMulticast, Reliable)
	void MulticastSplash();

	UFUNCTION(Server, Reliable)
	void ServerSetSprinting(bool bSprint);

	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<UCameraComponent> Camera;

	/** Seen only by the owner. */
	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<USkeletalMeshComponent> HeldWeapon;

	/** Hands on that weapon. Moves with it. */
	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<UStaticMeshComponent> Arms;

	/** Seen only by everyone else. */
	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<USkeletalMeshComponent> BodyWeapon;

	UPROPERTY(Replicated)
	bool bFellIn = false;

	bool bWantsSprint = false;
	bool bEquipped = false;
	double ProtectedUntil = 0.0;
	double LastHurtTime = -1000.0;
	float StepDistance = 0.f;
	float SwayTime = 0.f;
	TWeakObjectPtr<AController> LastAttacker;
};

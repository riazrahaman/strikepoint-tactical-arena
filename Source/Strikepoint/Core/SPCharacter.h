// The body every player and bot uses: health, movement, the camera over the shoulder, death and falling in.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "SPCharacter.generated.h"

class UCameraComponent;
class USkeletalMeshComponent;
class USPBodyAnim;
class USpringArmComponent;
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

	/** Where a shot starts and where it is meant to land: from the eyes to whatever is under the crosshair. */
	void GetAim(FVector& Eyes, FVector& Target) const;

	/** True if something close to the body stops the shot before it gets to the crosshair. */
	bool IsAimBlocked(FVector& Obstacle) const;

	USPBodyAnim* GetBodyAnim() const;

	virtual void Tick(float DeltaTime) override;
	virtual void PossessedBy(AController* NewController) override;
	virtual void OnRep_PlayerState() override;
	virtual void FellOutOfWorld(const UDamageType& DamageType) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;

private:
	void Equip();
	void ShowWeapon();
	void Collapse(const FVector& Push);
	void UpdateFootsteps(float DeltaTime);
	void UpdateCamera(float DeltaTime);

	UFUNCTION(NetMulticast, Reliable)
	void MulticastDie(FVector_NetQuantizeNormal Push);

	UFUNCTION(NetMulticast, Unreliable)
	void MulticastFlinch(bool bFromBehind);

	UFUNCTION(NetMulticast, Reliable)
	void MulticastSplash();

	UFUNCTION(Server, Reliable)
	void ServerSetSprinting(bool bSprint);

	/** Holds the camera behind the shoulder and pulls it in at walls. */
	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<USpringArmComponent> Boom;

	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<UCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, Category = "View")
	TObjectPtr<USkeletalMeshComponent> BodyWeapon;

	UPROPERTY(Replicated)
	bool bFellIn = false;

	bool bWantsSprint = false;
	bool bEquipped = false;
	double ProtectedUntil = 0.0;
	double LastHurtTime = -1000.0;
	float StepDistance = 0.f;
	float CameraHeight = 160.f;         // above the feet
	TWeakObjectPtr<AController> LastAttacker;
};

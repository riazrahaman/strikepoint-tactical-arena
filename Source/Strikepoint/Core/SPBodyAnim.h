// Moves the body everyone sees: legs follow the real speed and direction, the upper body aims, fires,
// reloads, swaps weapon and flinches. Plays Epic's rifle clips from code, so there is no graph to maintain.
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "SPBodyAnim.generated.h"

class UAnimSequence;

/** A clip playing at a moment, with its share of the pose. */
struct FSPClip
{
	const UAnimSequence* Clip = nullptr;
	float Time = 0.f;
	float Weight = 0.f;
};

/** Everything the pose needs, worked out on the game thread. */
struct FSPBodyPose
{
	FSPClip Idle;
	FSPClip Steps[4];
	FSPClip Air;
	FSPClip Action;
	FSPClip Aim;
	FSPClip Fire;
	FSPClip Flinch;
	FSPClip Landing;
	float MoveWeight = 0.f;
	float UpperWeight = 1.f;
	float CrouchWeight = 0.f;
	FVector LeftHand = FVector::ZeroVector; // how far the left hand moves to reach this gun's grip, along the gun
	FQuat Gun = FQuat::Identity;            // the gun in the right hand
};

struct FSPBodyAnimProxy : public FAnimInstanceProxy
{
	explicit FSPBodyAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;

private:
	FSPBodyPose Now;
};

UCLASS(Transient)
class STRIKEPOINT_API USPBodyAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	void PlayFire() { FireTime = 0.f; }
	void PlaySwap(float Seconds);
	void PlayFlinch(bool bFromBehind);

	const FSPBodyPose& Advance(float DeltaSeconds);

	virtual void NativeInitializeAnimation() override;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FSPBodyAnimProxy(this); }

private:
	void AdvanceLegs(const FVector& LocalVelocity, float DeltaSeconds);

	// Eight directions each, clockwise from forward
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Walk;
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Jog;
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> FlinchFront;
	UPROPERTY() TObjectPtr<UAnimSequence> FlinchBack;
	UPROPERTY() TObjectPtr<UAnimSequence> Idle;
	UPROPERTY() TObjectPtr<UAnimSequence> AimUp;
	UPROPERTY() TObjectPtr<UAnimSequence> AimDown;
	UPROPERTY() TObjectPtr<UAnimSequence> Fire;
	UPROPERTY() TObjectPtr<UAnimSequence> Reload;
	UPROPERTY() TObjectPtr<UAnimSequence> Swap;
	UPROPERTY() TObjectPtr<UAnimSequence> Fall;
	UPROPERTY() TObjectPtr<UAnimSequence> Land;

	FSPBodyPose Pose;
	FVector2D Velocity = FVector2D::ZeroVector;
	float StepPhase = 0.f;
	float FireTime = 10.f;
	float LandTime = 10.f;
	float FlinchTime = 10.f;
	float SwapTime = 10.f;
	float SwapLength = 0.45f;
	float ReloadProgress = 0.f;
	bool bWasFalling = false;
};

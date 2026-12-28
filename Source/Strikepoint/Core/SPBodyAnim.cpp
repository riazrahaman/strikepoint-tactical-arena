#include "Core/SPBodyAnim.h"

#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/Skeleton.h"
#include "AnimationRuntime.h"
#include "Core/SPCharacter.h"
#include "Core/SPSettings.h"
#include "Data/SPDataAssets.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "TwoBoneIK.h"
#include "Weapons/SPWeaponComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogSPBody, Log, All);

namespace
{
	constexpr float CrouchDrop = 42.f;      // how far the hips sink, in cm
	const FVector ClipGrip(27.f, 0.f, 2.4f); // where the clips expect the left grip: the M4A1's
	constexpr float LongestStride = 340.f;  // one jog clip carries twice the travel its steps make

	UAnimSequence* LoadClip(const TCHAR* Name)
	{
		const FString File = FPaths::GetBaseFilename(Name);
		return LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("/Game/Characters/Mannequins/Anims/Rifle/%s.%s"), Name, *File),
			nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	/** Where the steps fall in a walking clip, so that clips of different length can be blended foot by foot. */
	struct FGait
	{
		int32 Steps = 1;                    // left-right pairs in the clip
		float Offset = 0.f;                 // when the left foot leads, 0 to 1 of a pair
		float Stride = 200.f;               // ground covered by one pair, in cm

		float TimeAt(float Phase, float Length) const { return FMath::Frac((Phase - Offset) / Steps + 2.f) * Length; }
	};

	FVector BonePlace(const UAnimSequence& Clip, FName Bone, double Time)
	{
		const FReferenceSkeleton& Bones = Clip.GetSkeleton()->GetReferenceSkeleton();
		FTransform Total = FTransform::Identity;
		// The root is left out: it carries the travel
		for (int32 Index = Bones.FindBoneIndex(Bone); Index > 0; Index = Bones.GetParentIndex(Index))
		{
			FTransform Local;
			Clip.GetBoneTransform(Local, FSkeletonPoseBoneIndex(Index), FAnimExtractContext(Time), false);
			Total = Total * Local;
		}
		return Total.GetLocation();
	}

	const FGait& GetGait(const UAnimSequence* Clip, int32 Direction)
	{
		static TMap<FName, FGait> Known;
		const FName Key = Clip->GetFName();
		if (const FGait* Found = Known.Find(Key))
		{
			return *Found;
		}
		// The distance between the feet along the way of travel swings once per pair of steps
		constexpr int32 Samples = 32;
		const float Angle = Direction * UE_HALF_PI / 2;
		const FVector Way(-FMath::Sin(Angle), FMath::Cos(Angle), 0);        // the body faces +Y
		const float Length = Clip->GetPlayLength();
		float Swing[Samples];
		for (int32 Index = 0; Index < Samples; ++Index)
		{
			const double Time = Length * Index / Samples;
			Swing[Index] = (BonePlace(*Clip, TEXT("foot_l"), Time) - BonePlace(*Clip, TEXT("foot_r"), Time)) | Way;
		}
		FGait Gait;
		float Best = 0.f;
		for (int32 Steps = 1; Steps <= 4; ++Steps)
		{
			float Cos = 0.f, Sin = 0.f;
			for (int32 Index = 0; Index < Samples; ++Index)
			{
				const float Turn = UE_TWO_PI * Steps * Index / Samples;
				Cos += Swing[Index] * FMath::Cos(Turn) * 2 / Samples;
				Sin += Swing[Index] * FMath::Sin(Turn) * 2 / Samples;
			}
			const float Size = FMath::Sqrt(Cos * Cos + Sin * Sin);
			if (Size > Best * 1.2f)
			{
				Best = Size;
				Gait.Steps = Steps;
				Gait.Offset = FMath::Atan2(-Sin, Cos) / UE_TWO_PI;
			}
		}
		const float Travel = Clip->ExtractRootMotionFromRange(0.0, Length, FAnimExtractContext()).GetLocation().Size2D();
		Gait.Stride = Travel > 20.f ? FMath::Min(Travel / Gait.Steps, LongestStride) : FMath::Max(Best * 4.f, 60.f);
		UE_LOG(LogSPBody, Log, TEXT("%s: %d pairs, offset %.2f, stride %.0f, travel %.0f, length %.2f"),
			*Key.ToString(), Gait.Steps, Gait.Offset, Gait.Stride, Travel, Length);
		return Known.Add(Key, Gait);
	}

	FVector GetGrip(const USkeletalMesh* Gun)
	{
		FVector Grip = ClipGrip;
		if (Gun)
		{
			const FReferenceSkeleton& Bones = Gun->GetRefSkeleton();
			const int32 Socket = Bones.FindBoneIndex(TEXT("LeftHandIK"));
			FTransform Total = FTransform::Identity;
			for (int32 Index = Socket; Index != INDEX_NONE; Index = Bones.GetParentIndex(Index))
			{
				Total = Total * Bones.GetRefBonePose()[Index];
			}
			Grip = Socket == INDEX_NONE ? ClipGrip : Total.GetLocation();
		}
		return Grip;
	}

	float Loop(float Time, const UAnimSequence* Clip)
	{
		return Clip ? FMath::Fmod(Time, Clip->GetPlayLength()) : 0.f;
	}

	/** Fades a clip in at its start and out at its end. */
	float Envelope(float Time, float Length, float In, float Out)
	{
		return Time >= Length ? 0.f : FMath::Clamp(FMath::Min(Time / In, (Length - Time) / Out), 0.f, 1.f);
	}
}

// ------------------------------------------------------------------ game thread

void USPBodyAnim::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	const TCHAR* Ways[] = { TEXT("Fwd"), TEXT("Fwd_Right"), TEXT("Right"), TEXT("Bwd_Right"), TEXT("Bwd"), TEXT("Bwd_Left"), TEXT("Left"), TEXT("Fwd_Left") };
	Walk.Reset();
	Jog.Reset();
	for (const TCHAR* Way : Ways)
	{
		Walk.Add(LoadClip(*FString::Printf(TEXT("Walk/MF_Rifle_Walk_%s"), Way)));
		Jog.Add(LoadClip(*FString::Printf(TEXT("Jog/MF_Rifle_Jog_%s"), Way)));
	}
	FlinchFront = { LoadClip(TEXT("HitReact/MM_HitReact_Front_Lgt_01")), LoadClip(TEXT("HitReact/MM_HitReact_Front_Lgt_02")), LoadClip(TEXT("HitReact/MM_HitReact_Front_Med_01")) };
	FlinchBack = LoadClip(TEXT("HitReact/MM_HitReact_Back_Med_01"));
	Idle = LoadClip(TEXT("MF_Rifle_Idle_ADS"));
	AimUp = LoadClip(TEXT("AIM/MM_Rifle_Idle_ADS_AO_CU"));
	AimDown = LoadClip(TEXT("AIM/MM_Rifle_Idle_ADS_AO_CD"));
	Fire = LoadClip(TEXT("MM_Rifle_Fire"));
	Reload = LoadClip(TEXT("MM_Rifle_Reload"));
	Swap = LoadClip(TEXT("MM_Rifle_Equip"));
	Fall = LoadClip(TEXT("Jump/MM_Rifle_Jump_Fall_Loop"));
	Land = LoadClip(TEXT("Jump/MM_Rifle_Jump_RecoveryAdditive"));
}

void USPBodyAnim::PlaySwap(float Seconds)
{
	SwapTime = 0.f;
	SwapLength = Seconds;
}

void USPBodyAnim::PlayFlinch(bool bFromBehind)
{
	Pose.Flinch.Clip = bFromBehind ? FlinchBack.Get() : FlinchFront.IsEmpty() ? nullptr : FlinchFront[FMath::RandHelper(FlinchFront.Num())].Get();
	FlinchTime = 0.f;
}

const FSPBodyPose& USPBodyAnim::Advance(float DeltaSeconds)
{
	const ASPCharacter* Body = Cast<ASPCharacter>(GetOwningActor());
	if (!Body || !Body->IsAlive() || !Idle)
	{
		return Pose;
	}
	const USPWeaponComponent* Weapons = Body->Weapons;
	auto Ease = [DeltaSeconds](float& Value, float Target, float Speed) { Value = FMath::FInterpTo(Value, Target, DeltaSeconds, Speed); };

	Pose.Idle = { Idle, Loop(Pose.Idle.Time + DeltaSeconds, Idle), 1.f };
	AdvanceLegs(Body->GetActorTransform().InverseTransformVectorNoScale(Body->GetVelocity()), DeltaSeconds);
	Ease(Pose.CrouchWeight, Body->IsCrouched() ? 1.f : 0.f, 12.f);
	Ease(Pose.UpperWeight, Body->IsSprinting() && !Weapons->IsReloading() ? 0.f : 1.f, 10.f);

	const bool bFalling = Body->GetCharacterMovement()->IsFalling();
	if (bWasFalling && !bFalling)
	{
		LandTime = 0.f;
	}
	bWasFalling = bFalling;
	Pose.Air.Clip = Fall;
	Pose.Air.Time = Loop(Pose.Air.Time + DeltaSeconds, Fall);
	Ease(Pose.Air.Weight, bFalling ? 1.f : 0.f, bFalling ? 10.f : 16.f);

	const float Pitch = FRotator::NormalizeAxis(Body->GetBaseAimRotation().Pitch);
	Pose.Aim = { Pitch > 0 ? AimUp : AimDown, 0.f, FMath::Min(FMath::Abs(Pitch) / 90.f, 1.f) };

	FireTime += DeltaSeconds;
	FlinchTime += DeltaSeconds;
	LandTime += DeltaSeconds;
	SwapTime += DeltaSeconds;
	Pose.Fire = { Fire, FireTime, Fire && FireTime < Fire->GetPlayLength() ? 1.f : 0.f };
	Pose.Landing = { Land, LandTime, Land && LandTime < Land->GetPlayLength() ? 0.7f : 0.f };
	Pose.Flinch.Time = FlinchTime;
	Pose.Flinch.Weight = Pose.Flinch.Clip && FlinchTime < Pose.Flinch.Clip->GetPlayLength() ? 0.8f : 0.f;

	const USPWeaponData* Data = Weapons->GetData();
	Pose.LeftHand = GetGrip(Data ? Data->Mesh.Get() : nullptr) - ClipGrip;
	Pose.Gun = GetDefault<USPSettings>()->HandGrip.GetRotation();

	// Reloading and swapping share the arms. A reload always fits the weapon's own time.
	const float Progress = Weapons->GetReloadProgress();
	if (Reload && Weapons->IsReloading())
	{
		Pose.Action.Clip = Reload;
		Pose.Action.Time = Progress * Reload->GetPlayLength();
		Ease(Pose.Action.Weight, 1.f, 14.f);
	}
	else if (Swap && SwapTime < SwapLength)
	{
		Pose.Action = { Swap, SwapTime / SwapLength * Swap->GetPlayLength(), Envelope(SwapTime, SwapLength, 0.05f, 0.15f) };
	}
	else
	{
		Ease(Pose.Action.Weight, 0.f, 12.f);
	}
	return Pose;
}

void USPBodyAnim::AdvanceLegs(const FVector& LocalVelocity, float DeltaSeconds)
{
	Velocity = FMath::Vector2DInterpTo(Velocity, FVector2D(LocalVelocity), DeltaSeconds, 12.f);
	const float Speed = Velocity.Size();
	Pose.MoveWeight = FMath::Clamp(Speed / 120.f, 0.f, 1.f);
	if (Speed < 5.f)
	{
		return;
	}
	const float Way = FMath::Frac(FMath::Atan2(Velocity.Y, Velocity.X) / UE_TWO_PI + 1.f) * 8.f;
	const int32 First = FMath::FloorToInt32(Way) % 8;
	const int32 Ways[] = { First, (First + 1) % 8 };
	const float Between = FMath::SmoothStep(0.f, 1.f, FMath::Frac(Way));
	const float Hurry = FMath::Clamp((Speed - 200.f) / 180.f, 0.f, 1.f);

	float Stride = 0.f;
	for (int32 Index = 0; Index < 4; ++Index)
	{
		const TArray<TObjectPtr<UAnimSequence>>& Clips = Index < 2 ? Walk : Jog;
		FSPClip& Step = Pose.Steps[Index];
		Step.Clip = Clips[Ways[Index % 2]];
		Step.Weight = Step.Clip ? (Index % 2 ? Between : 1.f - Between) * (Index < 2 ? 1.f - Hurry : Hurry) : 0.f;
		if (Step.Weight > 0.f)
		{
			Stride += GetGait(Step.Clip, Ways[Index % 2]).Stride * Step.Weight;
		}
	}
	StepPhase = FMath::Frac(StepPhase + Speed * DeltaSeconds / FMath::Max(Stride, 60.f));
	for (int32 Index = 0; Index < 4; ++Index)
	{
		FSPClip& Step = Pose.Steps[Index];
		if (Step.Weight > 0.f)
		{
			Step.Time = GetGait(Step.Clip, Ways[Index % 2]).TimeAt(StepPhase, Step.Clip->GetPlayLength());
		}
	}
}

// ------------------------------------------------------------------ any thread

namespace
{
	void Sample(const FSPClip& From, FPoseContext& Out)
	{
		FAnimationPoseData Data(Out);
		From.Clip->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(From.Time)));
		if (!From.Clip->IsValidAdditive())
		{
			// The capsule does the travelling
			Out.Pose[FCompactPoseBoneIndex(0)] = Out.Pose.GetBoneContainer().GetRefPoseTransform(FCompactPoseBoneIndex(0));
		}
	}

	void Mix(FPoseContext& Base, const FSPClip& Other)
	{
		if (!Other.Clip || Other.Weight <= 0.001f)
		{
			return;
		}
		FPoseContext Second(Base), Result(Base);
		Sample(Other, Second);
		FAnimationPoseData Mixed(Result);
		FAnimationRuntime::BlendTwoPosesTogether(FAnimationPoseData(Base), FAnimationPoseData(Second), 1.f - Other.Weight, Mixed);
		Base = Result;
	}

	void Add(FPoseContext& Base, const FSPClip& Extra)
	{
		if (!Extra.Clip || Extra.Weight <= 0.001f)
		{
			return;
		}
		FPoseContext Delta(Base, true);
		Sample(Extra, Delta);
		FAnimationPoseData Total(Base);
		FAnimationRuntime::AccumulateAdditivePose(Total, FAnimationPoseData(Delta), Extra.Weight, Extra.Clip->GetAdditiveAnimType());
		Base.Pose.NormalizeRotations();
	}

	FCompactPoseBoneIndex Find(const FBoneContainer& Bones, FName Name)
	{
		const int32 Index = Bones.GetPoseBoneIndexForBoneName(Name);
		return Index == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index));
	}

	FTransform InBody(const FCompactPose& Pose, FCompactPoseBoneIndex Bone)
	{
		FTransform Total = Pose[Bone];
		for (Bone = Pose.GetParentBoneIndex(Bone); Bone.IsValid(); Bone = Pose.GetParentBoneIndex(Bone))
		{
			Total = Total * Pose[Bone];
		}
		return Total;
	}

	/** Lays the upper body over the legs. The chest keeps its own direction, whatever the hips do. */
	void LayUpperBody(FCompactPose& Legs, const FCompactPose& Upper, float Weight)
	{
		const FCompactPoseBoneIndex Spine = Find(Legs.GetBoneContainer(), TEXT("spine_01"));
		if (!Spine.IsValid() || Weight <= 0.001f)
		{
			return;
		}
		const FQuat Hips = InBody(Legs, Legs.GetParentBoneIndex(Spine)).GetRotation();
		const FQuat Chest = FQuat::Slerp(InBody(Legs, Spine).GetRotation(), InBody(Upper, Spine).GetRotation(), Weight);
		TBitArray<> Above(false, Legs.GetNumBones());
		for (const FCompactPoseBoneIndex Bone : Legs.ForEachBoneIndex())
		{
			const FCompactPoseBoneIndex Parent = Legs.GetParentBoneIndex(Bone);
			if (Bone == Spine || (Parent.IsValid() && Above[Parent.GetInt()]))
			{
				Above[Bone.GetInt()] = true;
				Legs[Bone].BlendWith(Upper[Bone], Weight);
			}
		}
		Legs[Spine].SetRotation((Hips.Inverse() * Chest).GetNormalized());
	}

	/** The clips hold one rifle. This moves the left hand to where the gun in hand wants it. */
	void ReachGrip(FCompactPose& Pose, const FVector& Shift, const FQuat& Gun, float Weight)
	{
		const FBoneContainer& Bones = Pose.GetBoneContainer();
		const FCompactPoseBoneIndex Right = Find(Bones, TEXT("hand_r"));
		const FCompactPoseBoneIndex Arm = Find(Bones, TEXT("upperarm_l"));
		const FCompactPoseBoneIndex Fore = Find(Bones, TEXT("lowerarm_l"));
		const FCompactPoseBoneIndex Hand = Find(Bones, TEXT("hand_l"));
		if (Weight <= 0.001f || !Right.IsValid() || !Arm.IsValid() || !Fore.IsValid() || !Hand.IsValid())
		{
			return;
		}
		const FTransform Shoulder = InBody(Pose, Pose.GetParentBoneIndex(Arm));
		FTransform Upper = Pose[Arm] * Shoulder;
		FTransform Elbow = Pose[Fore] * Upper;
		FTransform Wrist = Pose[Hand] * Elbow;
		const FQuat Turn = Wrist.GetRotation();
		const FVector Target = Wrist.GetLocation() + (InBody(Pose, Right).GetRotation() * Gun).RotateVector(Shift) * Weight;
		AnimationCore::SolveTwoBoneIK(Upper, Elbow, Wrist, Elbow.GetLocation(), Target, false, 1.0, 1.0);
		Wrist.SetRotation(Turn);
		Pose[Arm] = Upper.GetRelativeTransform(Shoulder);
		Pose[Fore] = Elbow.GetRelativeTransform(Upper);
		Pose[Hand] = Wrist.GetRelativeTransform(Elbow);
	}

	/** There is no crouching rifle clip. The hips sink, the feet stay where the clip put them and the knees bend. */
	void Crouch(FCompactPose& Pose, float Weight)
	{
		const FBoneContainer& Bones = Pose.GetBoneContainer();
		const FCompactPoseBoneIndex Pelvis = Find(Bones, TEXT("pelvis"));
		if (!Pelvis.IsValid() || Weight <= 0.001f)
		{
			return;
		}
		const FTransform Hips = InBody(Pose, Pelvis);
		FTransform Sunk = Hips;
		Sunk.AddToTranslation(FVector(0, -14, -CrouchDrop) * Weight);

		for (const TCHAR* Side : { TEXT("l"), TEXT("r") })
		{
			const FCompactPoseBoneIndex Thigh = Find(Bones, *FString::Printf(TEXT("thigh_%s"), Side));
			const FCompactPoseBoneIndex Calf = Find(Bones, *FString::Printf(TEXT("calf_%s"), Side));
			const FCompactPoseBoneIndex Foot = Find(Bones, *FString::Printf(TEXT("foot_%s"), Side));
			if (!Thigh.IsValid() || !Calf.IsValid() || !Foot.IsValid())
			{
				continue;
			}
			const FTransform Planted = Pose[Foot] * Pose[Calf] * Pose[Thigh] * Hips;
			FTransform Upper = Pose[Thigh] * Sunk;
			FTransform Knee = Pose[Calf] * Upper;
			FTransform Ankle = Pose[Foot] * Knee;
			const FVector Outwards = (Planted.GetLocation() - Hips.GetLocation()) * FVector(1, 0, 0);
			const FVector KneeTarget = Planted.GetLocation() + FVector(0, 80, 40) + Outwards;
			AnimationCore::SolveTwoBoneIK(Upper, Knee, Ankle, KneeTarget, Planted.GetLocation(), false, 1.0, 1.0);
			Ankle.SetRotation(Planted.GetRotation());
			Pose[Thigh] = Upper.GetRelativeTransform(Sunk);
			Pose[Calf] = Knee.GetRelativeTransform(Upper);
			Pose[Foot] = Ankle.GetRelativeTransform(Knee);
		}
		const FCompactPoseBoneIndex Root = Pose.GetParentBoneIndex(Pelvis);
		Pose[Pelvis] = Root.IsValid() ? Sunk.GetRelativeTransform(InBody(Pose, Root)) : Sunk;
	}
}

void FSPBodyAnimProxy::PreUpdate(UAnimInstance* Instance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(Instance, DeltaSeconds);
	Now = CastChecked<USPBodyAnim>(Instance)->Advance(DeltaSeconds);
}

bool FSPBodyAnimProxy::Evaluate(FPoseContext& Output)
{
	if (!Now.Idle.Clip)
	{
		Output.ResetToRefPose();
		return true;
	}
	Sample(Now.Idle, Output);

	FPoseContext Upper(Output);
	Upper = Output;
	Mix(Upper, Now.Action);
	Add(Upper, Now.Aim);
	Add(Upper, Now.Fire);

	if (Now.MoveWeight > 0.001f)
	{
		FPoseContext Moving(Output);
		float Sum = 0.f;
		for (FSPClip Step : Now.Steps)
		{
			if (!Step.Clip || Step.Weight <= 0.001f)
			{
				continue;
			}
			Sum += Step.Weight;
			Step.Weight /= Sum;             // the first one becomes 1, later ones their share so far
			if (Step.Weight >= 1.f)
			{
				Sample(Step, Moving);
			}
			else
			{
				Mix(Moving, Step);
			}
		}
		if (Sum > 0.f)
		{
			FPoseContext Result(Output);
			FAnimationPoseData Mixed(Result);
			FAnimationRuntime::BlendTwoPosesTogether(FAnimationPoseData(Output), FAnimationPoseData(Moving), 1.f - Now.MoveWeight, Mixed);
			Output = Result;
		}
	}
	Mix(Output, Now.Air);
	LayUpperBody(Output.Pose, Upper.Pose, Now.UpperWeight);
	ReachGrip(Output.Pose, Now.LeftHand, Now.Gun, 1.f - Now.Action.Weight);
	Add(Output, Now.Flinch);
	Add(Output, Now.Landing);
	Crouch(Output.Pose, Now.CrouchWeight);
	Output.Pose.NormalizeRotations();
	return true;
}

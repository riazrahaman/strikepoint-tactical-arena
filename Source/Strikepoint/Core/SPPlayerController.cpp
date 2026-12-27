#include "Core/SPPlayerController.h"

#include "Account/SPAccountSubsystem.h"
#include "Core/SPCharacter.h"
#include "Core/SPSettings.h"
#include "Data/SPCatalogSubsystem.h"
#include "Data/SPDataAssets.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "UI/SSPMatchHud.h"
#include "UI/SSPPauseMenu.h"
#include "Weapons/SPWeaponComponent.h"

namespace
{
	constexpr float MouseSpeed = 0.07f;
}

void ASPPlayerController::BeginPlay()
{
	Super::BeginPlay();
	if (!IsLocalController())
	{
		return;
	}
	SetInputMode(FInputModeGameOnly());
	SetShowMouseCursor(false);
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport())
	{
		SAssignNew(Hud, SSPMatchHud).Player(this);
		Viewport->AddViewportWidgetContent(Hud.ToSharedRef(), 10);
	}
	if (const USPMapData* Map = GetGameInstance()->GetSubsystem<USPCatalogSubsystem>()->SelectedMap)
	{
		UGameplayStatics::SpawnSound2D(this, Map->AmbientLoop.LoadSynchronous(), 0.6f);
	}
}

void ASPPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport(); Viewport && Hud)
	{
		Viewport->RemoveViewportWidgetContent(Hud.ToSharedRef());
		if (PauseMenu)
		{
			Viewport->RemoveViewportWidgetContent(PauseMenu.ToSharedRef());
		}
	}
	Hud.Reset();
	PauseMenu.Reset();
	Super::EndPlay(Reason);
}

void ASPPlayerController::OnPossess(APawn* NewPawn)
{
	Super::OnPossess(NewPawn);
	WaterFallTime = -100.0;
}

void ASPPlayerController::SetPawn(APawn* NewPawn)
{
	Super::SetPawn(NewPawn);
	if (NewPawn)
	{
		WaterFallTime = -100.0;
	}
}

ASPCharacter* ASPPlayerController::GetFighter() const
{
	ASPCharacter* Fighter = Cast<ASPCharacter>(GetPawn());
	return Fighter && Fighter->IsAlive() ? Fighter : nullptr;
}

// ------------------------------------------------------------------ input

UInputAction* ASPPlayerController::MakeAction(FName Name, bool bAxis)
{
	UInputAction* Action = NewObject<UInputAction>(this, Name);
	Action->ValueType = bAxis ? EInputActionValueType::Axis2D : EInputActionValueType::Boolean;
	Actions.Add(Name, Action);
	return Action;
}

void ASPPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	UEnhancedInputComponent* Input = CastChecked<UEnhancedInputComponent>(InputComponent);
	Mapping = NewObject<UInputMappingContext>(this);

	// Movement: X is right, Y is forward
	UInputAction* MoveAction = MakeAction(TEXT("Move"), true);
	auto MapMove = [this, MoveAction](const FKey& Key, bool bForward, bool bNegative)
	{
		FEnhancedActionKeyMapping& Entry = Mapping->MapKey(MoveAction, Key);
		if (bNegative)
		{
			Entry.Modifiers.Add(NewObject<UInputModifierNegate>(Mapping));
		}
		if (bForward)
		{
			Entry.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Mapping));     // default order swaps X and Y
		}
	};
	MapMove(EKeys::W, true, false);
	MapMove(EKeys::S, true, true);
	MapMove(EKeys::D, false, false);
	MapMove(EKeys::A, false, true);
	Mapping->MapKey(MoveAction, EKeys::Gamepad_Left2D);
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ASPPlayerController::Move);

	UInputAction* LookAction = MakeAction(TEXT("Look"), true);
	Mapping->MapKey(LookAction, EKeys::Mouse2D);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &ASPPlayerController::Look);

	auto Button = [this](FName Name, std::initializer_list<FKey> Keys)
	{
		UInputAction* Action = MakeAction(Name, false);
		for (const FKey& Key : Keys)
		{
			Mapping->MapKey(Action, Key);
		}
		return Action;
	};
	auto Hold = [this, Input, &Button](FName Name, std::initializer_list<FKey> Keys, void (ASPPlayerController::*Handler)(bool))
	{
		UInputAction* Action = Button(Name, Keys);
		Input->BindActionValueLambda(Action, ETriggerEvent::Started, [this, Handler](const FInputActionValue&) { (this->*Handler)(true); });
		Input->BindActionValueLambda(Action, ETriggerEvent::Completed, [this, Handler](const FInputActionValue&) { (this->*Handler)(false); });
	};

	Hold(TEXT("Fire"), { EKeys::LeftMouseButton, EKeys::Gamepad_RightTrigger }, &ASPPlayerController::Fire);
	Hold(TEXT("Aim"), { EKeys::RightMouseButton, EKeys::Gamepad_LeftTrigger }, &ASPPlayerController::Aim);
	Hold(TEXT("Sprint"), { EKeys::LeftShift, EKeys::Gamepad_LeftThumbstick }, &ASPPlayerController::Sprint);
	Hold(TEXT("Scoreboard"), { EKeys::Tab, EKeys::Gamepad_Special_Left }, &ASPPlayerController::Scoreboard);

	UInputAction* JumpAction = Button(TEXT("Jump"), { EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom });
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &ASPPlayerController::Jump);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &ASPPlayerController::StopJump);
	Input->BindAction(Button(TEXT("Crouch"), { EKeys::LeftControl, EKeys::C, EKeys::Gamepad_FaceButton_Right }),
		ETriggerEvent::Started, this, &ASPPlayerController::ToggleCrouch);
	Input->BindAction(Button(TEXT("Reload"), { EKeys::R, EKeys::Gamepad_FaceButton_Left }),
		ETriggerEvent::Started, this, &ASPPlayerController::Reload);
	Input->BindAction(Button(TEXT("NextWeapon"), { EKeys::Q, EKeys::MouseScrollUp, EKeys::MouseScrollDown, EKeys::Gamepad_FaceButton_Top }),
		ETriggerEvent::Started, this, &ASPPlayerController::NextWeapon);
	Input->BindAction(Button(TEXT("Primary"), { EKeys::One }), ETriggerEvent::Started, this, &ASPPlayerController::SelectSlot, 0);
	Input->BindAction(Button(TEXT("Secondary"), { EKeys::Two }), ETriggerEvent::Started, this, &ASPPlayerController::SelectSlot, 1);

	// P as well, because Esc stops the game when it runs inside the editor
	Input->BindAction(Button(TEXT("Menu"), { EKeys::Escape, EKeys::P, EKeys::Gamepad_Special_Right }),
		ETriggerEvent::Started, this, &ASPPlayerController::TogglePause);

	if (UEnhancedInputLocalPlayerSubsystem* System = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
	{
		System->AddMappingContext(Mapping, 0);
	}
}

void ASPPlayerController::Move(const FInputActionValue& Value)
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		const FVector2D Axis = Value.Get<FVector2D>();
		const FRotationMatrix Facing(FRotator(0, GetControlRotation().Yaw, 0));
		Fighter->AddMovementInput(Facing.GetUnitAxis(EAxis::X), Axis.Y);
		Fighter->AddMovementInput(Facing.GetUnitAxis(EAxis::Y), Axis.X);
	}
}

void ASPPlayerController::Look(const FInputActionValue& Value)
{
	const FVector2D Axis = Value.Get<FVector2D>();
	const ASPCharacter* Fighter = GetFighter();
	const float Speed = MouseSpeed * GetGameInstance()->GetSubsystem<USPAccountSubsystem>()->MouseSensitivity;
	const float Scale = Speed * (Fighter ? FMath::Lerp(1.f, 0.65f, Fighter->Weapons->GetAimAlpha()) : 1.f);
	FRotator View = GetControlRotation();
	View.Yaw += Axis.X * Scale;
	View.Pitch = FMath::ClampAngle(View.Pitch + Axis.Y * Scale, -88.f, 88.f);
	SetControlRotation(View);
}

void ASPPlayerController::Jump()
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->UnCrouch();
		Fighter->Jump();
	}
}

void ASPPlayerController::StopJump()
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->StopJumping();
	}
}

void ASPPlayerController::ToggleCrouch()
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->IsCrouched() ? Fighter->UnCrouch() : Fighter->Crouch();
	}
}

void ASPPlayerController::Fire(bool bPulled)
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->Weapons->SetTrigger(bPulled);
	}
}

void ASPPlayerController::Aim(bool bAim)
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->Weapons->SetAiming(bAim);
	}
}

void ASPPlayerController::Sprint(bool bSprint)
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->SetSprinting(bSprint);
	}
}

void ASPPlayerController::Reload()
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->Weapons->Reload();
	}
}

void ASPPlayerController::SelectSlot(int32 Slot)
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->Weapons->SwitchTo(Slot);
	}
}

void ASPPlayerController::NextWeapon()
{
	if (ASPCharacter* Fighter = GetFighter())
	{
		Fighter->Weapons->SwitchNext();
	}
}

void ASPPlayerController::Scoreboard(bool bShow)
{
	bScoreboard = bShow;
}

void ASPPlayerController::TogglePause()
{
	UGameViewportClient* Viewport = GetWorld()->GetGameViewport();
	const bool bAlone = GetNetMode() == NM_Standalone;
	if (PauseMenu)
	{
		Viewport->RemoveViewportWidgetContent(PauseMenu.ToSharedRef());
		PauseMenu.Reset();
		SetInputMode(FInputModeGameOnly());
		SetShowMouseCursor(false);
	}
	else
	{
		if (ASPCharacter* Fighter = GetFighter())
		{
			Fighter->Weapons->Stop();       // the release of a held button would be missed
			Fighter->SetSprinting(false);
		}
		SAssignNew(PauseMenu, SSPPauseMenu).Player(this);
		Viewport->AddViewportWidgetContent(PauseMenu.ToSharedRef(), 20);
		SetInputMode(FInputModeUIOnly().SetWidgetToFocus(PauseMenu));
		SetShowMouseCursor(true);
	}
	if (bAlone)
	{
		SetPause(PauseMenu.IsValid());
	}
}

// ------------------------------------------------------------------ feedback

void ASPPlayerController::ClientHitConfirmed_Implementation(bool bHeadshot)
{
	LastHitTime = GetWorld()->GetRealTimeSeconds();
	bLastHitHead = bHeadshot;
	UGameplayStatics::PlaySound2D(this, GetDefault<USPSettings>()->HitSound.LoadSynchronous(), 1.f, bHeadshot ? 1.25f : 1.f);
}

void ASPPlayerController::ClientKillConfirmed_Implementation(const FString& VictimName)
{
	LastKillTime = GetWorld()->GetRealTimeSeconds();
	LastVictim = VictimName;
	UGameplayStatics::PlaySound2D(this, GetDefault<USPSettings>()->KillSound.LoadSynchronous());
}

void ASPPlayerController::ClientHurt_Implementation(FVector_NetQuantizeNormal Direction)
{
	LastHurtTime = GetWorld()->GetRealTimeSeconds();
}

void ASPPlayerController::ShowWaterFall()
{
	WaterFallTime = GetWorld()->GetRealTimeSeconds();
}

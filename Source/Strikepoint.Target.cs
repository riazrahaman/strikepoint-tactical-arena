using UnrealBuildTool;

public class StrikepointTarget : TargetRules
{
	public StrikepointTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Strikepoint");
	}
}

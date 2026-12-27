using UnrealBuildTool;

public class StrikepointEditorTarget : TargetRules
{
	public StrikepointEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Strikepoint");
	}
}

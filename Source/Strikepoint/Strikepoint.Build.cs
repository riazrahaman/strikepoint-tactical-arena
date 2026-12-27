using UnrealBuildTool;

public class Strikepoint : ModuleRules
{
	public Strikepoint(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AIModule",
			"NavigationSystem", "Niagara", "DeveloperSettings", "Slate", "SlateCore"
		});
	}
}

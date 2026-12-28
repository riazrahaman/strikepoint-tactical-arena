using UnrealBuildTool;

public class Strikepoint : ModuleRules
{
	public Strikepoint(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		bUseUnity = false;               // small helpers may share a name across files
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new[]
		{
			"Core", "CoreUObject", "Engine", "InputCore", "EnhancedInput", "AIModule",
			"NavigationSystem", "Niagara", "DeveloperSettings", "Slate", "SlateCore"
		});
		PrivateDependencyModuleNames.AddRange(new[] { "AnimationCore", "HTTP", "HTTPServer", "Json", "EngineSettings" });
		AddEngineThirdPartyPrivateStaticDependencies(Target, "OpenSSL");
	}
}

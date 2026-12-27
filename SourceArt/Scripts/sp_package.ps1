# Strikepoint: builds the Windows download in Builds\, ready to upload.
#   pwsh SourceArt/Scripts/sp_package.ps1 -Engine "<path>\UE_5.9"
# Run sp_build_project.py and sp_import_art.py first. Close the editor.
param([Parameter(Mandatory)][string]$Engine, [string]$Version = '0.1.0')
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$Builds = "$Root\Builds"
$Game = "$Builds\Windows"
$Log = "$Root\Saved\Logs\Package.log"

if (Test-Path $Game) { Remove-Item $Game -Recurse -Force }      # only what an earlier run made
New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
& "$Engine\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$Root\Strikepoint.uproject" -noP4 -platform=Win64 `
    -clientconfig=Shipping -build -cook -stage -pak -archive "-archivedirectory=$Builds" -prereqs -nodebuginfo -unattended -utf8output *> $Log
if ($LASTEXITCODE) { throw "Packaging failed, see $Log" }

# The compiler writes source paths into the exe as debug labels. Blank the Windows user name in them, same length.
$Latin = [Text.Encoding]::Latin1
$Wide = [Text.Encoding]::Unicode
$Name = Split-Path $env:USERPROFILE -Leaf
foreach ($Exe in Get-ChildItem $Game -Recurse -Filter 'Strikepoint*.exe') {
    $Text = $Latin.GetString([IO.File]::ReadAllBytes($Exe.FullName))
    foreach ($Slash in '\', '/') {
        foreach ($Encoding in $Latin, $Wide) {
            $Text = $Text.Replace($Latin.GetString($Encoding.GetBytes("Users$Slash$Name")), $Latin.GetString($Encoding.GetBytes("Users$Slash" + 'x' * $Name.Length)))
        }
    }
    [IO.File]::WriteAllBytes($Exe.FullName, $Latin.GetBytes($Text))
}

# Nothing private may go out: the packaged files, and the cooked files and settings as they were before compression
$Unwanted = Get-ChildItem $Game -Recurse -File | Where-Object { $_.Extension -in '.pdb', '.log', '.dmp' -or $_.FullName -match '\\Saved\\' }
$Secret = Select-String -Path "$Root\Config\*.ini" -Pattern '(SecurityToken|ClientSecret|Password)\s*=\s*\S'
$Checked = @(Get-ChildItem $Game -Recurse -File) + @(Get-ChildItem "$Root\Saved\Cooked\Windows" -Recurse -File | Where-Object FullName -NotMatch '\\Metadata\\')
$Named = foreach ($File in $Checked) {
    $Text = $Latin.GetString([IO.File]::ReadAllBytes($File.FullName))
    if ($Text.Contains($Name) -or $Text.Contains($Latin.GetString($Wide.GetBytes($Name)))) { $File }
}
if ($Unwanted -or $Secret -or $Named) {
    throw "Not zipped. Remove these first: $(($Unwanted.FullName + $Named.FullName + ($Secret | ForEach-Object { "$($_.Filename):$($_.LineNumber)" })) -join ', ')"
}

$Zip = "$Builds\Strikepoint-$Version-Windows.zip"
if (Test-Path $Zip) { Remove-Item $Zip }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($Game, $Zip, 'Optimal', $false)
"$Zip`n$((Get-Item $Zip).Length) bytes`nSHA-256 $((Get-FileHash $Zip).Hash)"

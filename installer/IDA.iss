; IDA native installer. Compile with ISCC /DAppVersion=<semver> installer\IDA.iss
#ifndef AppVersion
  #define AppVersion "0.10.0-alpha.1"
#endif

[Setup]
AppId={{D802D9C4-8F0B-47F7-B40E-6DA1E25B12A3}
AppName=Information Discovery & Acquisition
AppVersion={#AppVersion}
AppVerName=IDA {#AppVersion}
AppPublisher=IDA Project
DefaultDirName={localappdata}\Programs\IDA
DefaultGroupName=IDA
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\IDA.exe
OutputDir=..\dist\installer
OutputBaseFilename=IDA-{#AppVersion}-Setup-Windows
Compression=lzma2/max
SolidCompression=yes
ChangesAssociations=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\IDA\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\IDA"; Filename: "{app}\IDA.exe"
Name: "{autodesktop}\IDA"; Filename: "{app}\IDA.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\IDA.exe"; Description: "Launch Information Discovery & Acquisition"; Flags: nowait postinstall skipifsilent

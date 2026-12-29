; CareerOS Windows Installer Configuration (Architecture v2.1)
; Inno Setup 6.x Script
; Compiles dist/CareerOS/ directory into CareerOS-Setup.exe

#define MyAppName "CareerOS"
#define MyAppVersion "2.2.1"
#define MyAppPublisher "CareerOS Community"
#define MyAppURL "https://github.com/wane-bs/career-os-template"
#define MyAppExeName "CareerOS.exe"

[Setup]
; AppId uniquely identifies this application.
AppId={{D37E885B-252F-4A9B-997E-9759F899D8B2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist
OutputBaseFilename=CareerOS-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequiredOverridesAllowed=dialog commandline

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\CareerOS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Zero credential leakage: .env files are never installed.

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\{#MyAppName} (MCP Server)"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--mcp"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon; WorkingDir: "{app}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent; WorkingDir: "{app}"

[UninstallDelete]
; Clean uninstallation removes application binaries in {app}.
; User workspace (%USERPROFILE%\CareerOS_Workspace) is intentionally preserved to protect personal career data.
Type: filesandordirs; Name: "{app}"

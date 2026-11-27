#define AppVersion "0.27.6"
[Setup]
AppId=EufyNestBridge
AppName=Eufy Nest Bridge
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\EufyNestBridge
DefaultGroupName=Eufy Nest Bridge
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist
OutputBaseFilename=EufyNestBridge-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "dutch"; MessagesFile: "compiler:Languages\Dutch.isl"
[Tasks]
Name: "desktopicon"; Description: "Create desktop shortcut"; Flags: unchecked
Name: "startup"; Description: "Start at Windows sign-in (not a service)"; Flags: unchecked
[Files]
Source: "..\*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.cjs"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\package.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.bat"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\OPEN.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "install.ps1"; DestDir: "{app}\installer"; Flags: ignoreversion
[Icons]
Name: "{group}\Eufy Nest Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\OPEN.vbs"""; WorkingDir: "{app}"
Name: "{userdesktop}\Eufy Nest Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\OPEN.vbs"""; Tasks: desktopicon
Name: "{userstartup}\Eufy Nest Bridge"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\OPEN.vbs"""; Tasks: startup
[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var ResultCode: Integer;
begin
  if CurStep = ssPostInstall then begin
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\installer\install.ps1') + '"', ExpandConstant('{app}'), SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
      RaiseException('Dependency installer could not start. Run INSTALL-ONE-CLICK.bat.');
    if ResultCode <> 0 then
      RaiseException('Dependency installation failed. Run INSTALL-ONE-CLICK.bat to retry.');
  end;
end;
[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\node_modules"
Type: files; Name: "{app}\go2rtc.exe"
Type: files; Name: "{app}\package-lock.json"

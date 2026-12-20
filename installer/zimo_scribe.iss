; Inno Setup script for Zimo Scribe.
; Build:  iscc /DAppVersion=1.0.0 installer\zimo_scribe.iss      (run after PyInstaller, from the project root)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
; Never change AppId: it is how Windows knows a new setup is an upgrade of the same app.
AppId={{0F34E9DC-6C1A-448F-816C-05C5A811A4D3}
AppName=Zimo Scribe
AppVersion={#AppVersion}
AppPublisher=Zimo Scribe
DefaultDirName={autopf}\Zimo Scribe
DefaultGroupName=Zimo Scribe
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=ZimoScribe-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\ZimoScribe.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "shellmenu"; Description: "Add ""Transcribe with Zimo Scribe"" to the right-click menu of audio and video files"; GroupDescription: "Explorer:"

[Files]
Source: "..\dist\ZimoScribe\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Zimo Scribe"; Filename: "{app}\ZimoScribe.exe"
Name: "{autodesktop}\Zimo Scribe"; Filename: "{app}\ZimoScribe.exe"; Tasks: desktopicon

[Registry]
; Right-click any audio or video file > Transcribe with Zimo Scribe (Windows 11: under 'Show more options'). Removed again on uninstall.
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ZimoScribe"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Zimo Scribe"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ZimoScribe"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\ZimoScribe.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\ZimoScribe\command"; ValueType: string; ValueName: ""; ValueData: """{app}\ZimoScribe.exe"" ""%1"""; Tasks: shellmenu

[Run]
; Normal install: offer to start the app.
Filename: "{app}\ZimoScribe.exe"; Description: "Start Zimo Scribe"; Flags: nowait postinstall skipifsilent
; In-app update (silent): start it again automatically.
Filename: "{app}\ZimoScribe.exe"; Parameters: "--restarted"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM ZimoScribe.exe /F"; Flags: runhidden; RunOnceId: "StopZimoScribe"

[Code]
// Your transcripts live in Documents and are never touched. Settings and the downloaded speech models are removed only if you say so.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\ZimoScribe');
    if DirExists(DataDir) and (not UninstallSilent) then
      if MsgBox('Also delete Zimo Scribe settings and the downloaded speech models?' + #13#10 +
                '(Your saved transcripts are kept.)', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;

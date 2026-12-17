; Instalator FastClicker (Inno Setup 6.3+)  -  budowa: build.bat
#ifndef MyAppVersion
  #define MyAppVersion "4.1.0"
#endif
#define MyAppName "FastClicker"
#define MyAppExe "FastClicker.exe"
#define MyPublisher "rickulinio"
#define MyURL "https://github.com/rickulinio/FastClicker"

[Setup]
; AppId identyfikuje program przy aktualizacjach - NIGDY nie zmieniaj po wydaniu
AppId={{DFDD2BCA-514B-46B2-AF9C-9B38B7C815D6}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyPublisher}
AppPublisherURL={#MyURL}
AppSupportURL={#MyURL}/issues
AppUpdatesURL={#MyURL}/releases
VersionInfoVersion={#MyAppVersion}
AppCopyright=(c) 2026 rickulinio
; instalacja per-uzytkownik: bez UAC, wiec ciche aktualizacje dzialaja bez pytan
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=LICENSE.txt
OutputDir=dist
OutputBaseFilename=FastClicker-Setup-{#MyAppVersion}
#ifexist "ikona.ico"
SetupIconFile=ikona.ico
#endif
#ifexist "assets\wizard.bmp"
WizardImageFile=assets\wizard.bmp
#endif
#ifexist "assets\wizard-small.bmp"
WizardSmallImageFile=assets\wizard-small.bmp
#endif
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern dynamic
WizardResizable=yes
WizardSizePercent=115
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; musi byc taka sama nazwa jak MUTEX_NAME w FastClicker.py
AppMutex=FastClicker.SingleInstance.Mutex
CloseApplications=yes
RestartApplications=no
; Podpis kodu (zalecany, patrz README.md) - odkomentuj po skonfigurowaniu:
; SignTool=signtool $f
; SignedUninstaller=yes

[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "build\FastClicker.dist\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "PRIVACY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
; zwykla instalacja: pole "Uruchom program"
Filename: "{app}\{#MyAppExe}"; Description: "Uruchom {#MyAppName}"; Flags: nowait postinstall skipifsilent
; aktualizacja (cicha): program startuje sam po zakonczeniu
Filename: "{app}\{#MyAppExe}"; Flags: nowait; Check: WizardSilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox('Usunąć także zapisane ustawienia, profile i makra?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\FastClicker'), True, True, True);
end;

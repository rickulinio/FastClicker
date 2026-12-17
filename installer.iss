; Instalator FastClicker (Inno Setup 6.3+)  -  budowa: build.bat
#ifndef MyAppVersion
  #define MyAppVersion "4.1.7"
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
OutputDir=build\setup-engine
OutputBaseFilename=FastClicker-Engine-{#MyAppVersion}
SetupIconFile=assets\fastclicker.ico
WizardImageFile=assets\wizard.bmp
WizardSmallImageFile=assets\wizard-small.bmp
UninstallDisplayIcon={app}\{#MyAppExe}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern dynamic
WizardResizable=yes
WizardSizePercent=115
ShowLanguageDialog=yes
LanguageDetectionMethod=none
UsePreviousLanguage=no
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
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
english.WelcomeLabel1=Welcome to FastClicker Setup
english.WelcomeLabel2=Install FastClicker and set up your fast-clicking workspace.
english.FinishedHeadingLabel=Installation complete
english.FinishedLabel=FastClicker is ready to use. Click Finish to close Setup.
polish.WelcomeLabel1=Witamy w instalatorze FastClicker
polish.WelcomeLabel2=Zainstaluj FastClicker i skonfiguruj program do szybkiego klikania.
polish.FinishedHeadingLabel=Instalacja zakończona
polish.FinishedLabel=FastClicker jest gotowy do użycia. Kliknij Zakończ, aby zamknąć instalator.
french.WelcomeLabel1=Bienvenue dans l'installation de FastClicker
french.WelcomeLabel2=Installez FastClicker et préparez votre espace de clic rapide.
french.FinishedHeadingLabel=Installation terminée
french.FinishedLabel=FastClicker est prêt. Cliquez sur Terminer pour fermer l'installation.
spanish.WelcomeLabel1=Bienvenido al instalador de FastClicker
spanish.WelcomeLabel2=Instala FastClicker y prepara tu espacio para hacer clic rápidamente.
spanish.FinishedHeadingLabel=Instalación completada
spanish.FinishedLabel=FastClicker está listo. Pulsa Finalizar para cerrar el instalador.
russian.WelcomeLabel1=Добро пожаловать в программу установки FastClicker
russian.WelcomeLabel2=Установите FastClicker и настройте быстрое нажатие мышью.
russian.FinishedHeadingLabel=Установка завершена
russian.FinishedLabel=FastClicker готов к работе. Нажмите «Готово», чтобы закрыть программу установки.

[CustomMessages]
english.UninstallShortcut=Uninstall FastClicker
polish.UninstallShortcut=Odinstaluj FastClicker
french.UninstallShortcut=Désinstaller FastClicker
spanish.UninstallShortcut=Desinstalar FastClicker
russian.UninstallShortcut=Удалить FastClicker
english.DeleteSettingsQuestion=Also delete saved settings, profiles, and macros?
polish.DeleteSettingsQuestion=Usunąć także zapisane ustawienia, profile i makra?
french.DeleteSettingsQuestion=Supprimer également les paramètres, profils et macros enregistrés ?
spanish.DeleteSettingsQuestion=¿Eliminar también los ajustes, perfiles y macros guardados?
russian.DeleteSettingsQuestion=Также удалить сохранённые настройки, профили и макросы?

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "build\FastClicker.dist\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion
Source: "PRIVACY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autoprograms}\{cm:UninstallShortcut}"; Filename: "{uninstallexe}"; IconFilename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon

[Run]
; zwykla instalacja: pole "Uruchom program"
Filename: "{app}\{#MyAppExe}"; Description: "Uruchom {#MyAppName}"; Flags: nowait postinstall skipifsilent
; w trybie cichym aplikację uruchamia własny launcher po zakończeniu instalacji

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if MsgBox(ExpandConstant('{cm:DeleteSettingsQuestion}'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\FastClicker'), True, True, True);
end;

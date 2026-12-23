; OWO TIK for PC: Windows installer (Inno Setup 6). Built by .github/workflows/windows.yml from the PyInstaller folder.
; The updater runs this with /SILENT: it closes the running copy, installs, then opens OWO TIK again.
#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{3B8E2C51-9A4D-4F17-8C2E-5D61A7F0B4C9}
AppName=OWO TIK
AppVersion={#AppVersion}
AppVerName=OWO TIK {#AppVersion}
AppPublisher=StarScientist
AppPublisherURL=https://starscientist7.github.io/owo/
AppSupportURL=https://starscientist7.github.io/owo/contact/
DefaultDirName={autopf}\OWO TIK
DefaultGroupName=OWO TIK
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=owo-tik-pc-setup
SetupIconFile=owo-tik-pc.ico
UninstallDisplayIcon={app}\OWO TIK.exe
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Put OWO TIK on the desktop"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\OWO TIK\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\OWO TIK"; Filename: "{app}\OWO TIK.exe"; AppUserModelID: "StarScientist.OWOTIK"
Name: "{autodesktop}\OWO TIK"; Filename: "{app}\OWO TIK.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\OWO TIK.exe"; Description: "Open OWO TIK"; Flags: nowait postinstall

[Registry]
; the helper (floating record + daily hello) starts with Windows only while switched on; uninstalling removes it
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "OWO TIK helper"; Flags: uninsdeletevalue dontcreatekey

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im ""OWO TIK.exe"""; Flags: runhidden; RunOnceId: "StopTik"

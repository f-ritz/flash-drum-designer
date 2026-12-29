[Setup]
AppId=FritzWolfram.FlashDrumDesigner
AppName=Flash Drum Designer
AppVersion=3.0.0
AppPublisher=Fritz Wolfram
DefaultDirName={localappdata}\Programs\Flash Drum Designer
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputBaseFilename=FlashDrum-Setup-x64
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\FlashDrumDesigner.exe
[Files]
Source: "dist\FlashDrumDesigner\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
[Icons]
Name: "{userprograms}\Flash Drum Designer"; Filename: "{app}\FlashDrumDesigner.exe"

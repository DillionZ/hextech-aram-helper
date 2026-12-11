[Setup]
AppName=海克斯助手
AppVersion=0.4.0
DefaultDirName={autopf}\HextechAramHelper
DefaultGroupName=海克斯助手
OutputDir=..\dist
OutputBaseFilename=HextechAramHelper-Setup-0.4.0
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\HextechAramHelper.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\HextechAramHelper\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\海克斯助手"; Filename: "{app}\HextechAramHelper.exe"; IconFilename: "{app}\_internal\assets\app.ico"
Name: "{autodesktop}\海克斯助手"; Filename: "{app}\HextechAramHelper.exe"; IconFilename: "{app}\_internal\assets\app.ico"

[Run]
Filename: "{app}\HextechAramHelper.exe"; Description: "启动海克斯助手"; Flags: nowait postinstall skipifsilent shellexec

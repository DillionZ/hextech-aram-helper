[Setup]
AppName=海克斯助手
AppVersion=0.3.2
DefaultDirName={autopf}\HextechAramHelper
DefaultGroupName=海克斯助手
OutputDir=..\dist
OutputBaseFilename=HextechAramHelper-Setup-0.3.2
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\HextechAramHelper.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\HextechAramHelper\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\海克斯助手"; Filename: "{app}\HextechAramHelper.exe"; IconFilename: "{app}\HextechAramHelper.exe"
Name: "{autodesktop}\海克斯助手"; Filename: "{app}\HextechAramHelper.exe"; IconFilename: "{app}\HextechAramHelper.exe"

[Run]
Filename: "{app}\HextechAramHelper.exe"; Description: "启动海克斯助手"; Flags: nowait postinstall skipifsilent

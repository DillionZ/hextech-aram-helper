[Setup]
AppName=Hextech ARAM Helper
AppVersion=0.1.0
DefaultDirName={autopf}\HextechAramHelper
DefaultGroupName=Hextech ARAM Helper
OutputDir=..\dist
OutputBaseFilename=HextechAramHelper-Setup-0.1.0
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
Source: "..\dist\HextechAramHelper\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Hextech ARAM Helper"; Filename: "{app}\HextechAramHelper.exe"
Name: "{autodesktop}\Hextech ARAM Helper"; Filename: "{app}\HextechAramHelper.exe"

[Run]
Filename: "{app}\HextechAramHelper.exe"; Description: "启动海克斯大乱斗助手"; Flags: nowait postinstall skipifsilent

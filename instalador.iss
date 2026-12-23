; Instalador do REVIbrasil (Inno Setup). Instala só para o usuário, sem pedir senha de administrador.
#ifndef Versao
  #define Versao "0.1.0"
#endif

[Setup]
AppId=REVIbrasil
AppName=REVIbrasil
AppVersion={#Versao}
DefaultDirName={localappdata}\Programs\REVIbrasil
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
LicenseFile=TERMOS-DE-USO.md
ArchitecturesAllowed=x64compatible
OutputDir=saida
OutputBaseFilename=REVIbrasil-instalar
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\REVIbrasil.exe

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Files]
Source: "dist\REVIbrasil.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "CREDITOS.md"; DestDir: "{app}"
Source: "LICENSE"; DestDir: "{app}"
Source: "motor\LanguageTool-6.6\*"; DestDir: "{app}\motor\LanguageTool-6.6"; Flags: recursesubdirs createallsubdirs
Source: "motor\java\*"; DestDir: "{app}\motor\java"; Flags: recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\REVIbrasil"; Filename: "{app}\REVIbrasil.exe"
Name: "{autodesktop}\REVIbrasil"; Filename: "{app}\REVIbrasil.exe"

[Run]
Filename: "{app}\REVIbrasil.exe"; Description: "Abrir o REVIbrasil"; Flags: nowait postinstall skipifsilent

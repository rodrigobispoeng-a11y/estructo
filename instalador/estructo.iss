; Instalador do Estructo para as máquinas do escritório (G15.1, 28/11/2026). Inno Setup 6 (licença própria, livre
; para uso comercial). Gerado por instalador\construir.ps1, que passa /DVersao=0.1.N e /DPasta=<saída do PyInstaller>.
; Instala por usuário (sem pedir administrador), atalho no menu Iniciar e na área de trabalho, associa os .estr.
; Atualização: rodar o instalador novo por cima (mesmo AppId); os projetos e as configurações do usuário ficam.
#ifndef Versao
  #define Versao "0.1.0"
#endif
#ifndef Pasta
  #define Pasta "..\dist\Estructo"
#endif

[Setup]
AppId={{6E2B6C1A-4F3D-4B7E-9C21-5A7E0F3C1D42}
AppName=Estructo
AppVersion={#Versao}
AppPublisher=EstructoCalc - Eng. Rodrigo de Almeida Bispo
DefaultDirName={localappdata}\Programs\Estructo
DefaultGroupName=Estructo
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=Estructo-{#Versao}-instalador
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
ChangesAssociations=yes
CloseApplications=yes
UninstallDisplayName=Estructo {#Versao}

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar atalho na área de trabalho"

[Files]
; a pasta antiga do programa é trocada inteira (nada de DLL de versão anterior sobrando)
Source: "{#Pasta}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\Estructo"; Filename: "{app}\Estructo.exe"
Name: "{autodesktop}\Estructo"; Filename: "{app}\Estructo.exe"; Tasks: atalho

[Registry]
Root: HKCU; Subkey: "Software\Classes\.estr"; ValueType: string; ValueData: "Estructo.Projeto"; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\Estructo.Projeto"; ValueType: string; ValueData: "Projeto do Estructo"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\Estructo.Projeto\shell\open\command"; ValueType: string; ValueData: """{app}\Estructo.exe"" ""%1"""

[Run]
Filename: "{app}\Estructo.exe"; Description: "Abrir o Estructo"; Flags: nowait postinstall skipifsilent

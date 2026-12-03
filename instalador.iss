; R A M L I G H T  -  instalador (Inno Setup 6)
; Autor: TheWolf1724
; Se compila con construir.ps1, que pasa la versión.

; Mutex que crea la aplicación (ramlight.marcar_en_marcha).
#define Mutex "TheWolf1724.RamLight"

[Setup]
; Python 3.12 no arranca en Windows anteriores.
MinVersion=10.0
SetupMutex=RamLightSetup
AppId={{47FEB88D-0A7D-4090-B093-C80C6DE0D772}
AppName=RamLight
AppVersion={#Version}
AppPublisher=TheWolf1724
AppPublisherURL=https://github.com/TheWolf1724/RamLight
AppUpdatesURL=https://github.com/TheWolf1724/RamLight/releases
VersionInfoVersion={#Version}
LicenseFile=LICENSE
DefaultDirName={autopf}\RamLight
DefaultGroupName=RamLight
DisableProgramGroupPage=yes
; Carpeta fija: [InstallDelete] nunca puede caer en la de otro programa.
DisableDirPage=yes
UsePreviousAppDir=no
; Para el usuario actual: no pide administrador.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=dist
OutputBaseFilename=RamLight-{#Version}-instalador
SetupIconFile=recursos\ramlight.ico
UninstallDisplayIcon={app}\RamLight.exe
WizardStyle=modern
Compression=lzma2
SolidCompression=yes
CloseApplications=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "escritorio"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[InstallDelete]
; Restos de una versión anterior que podrían cargarse junto a la nueva.
Type: filesandordirs; Name: "{app}\_internal"; Check: YaEstabaRamLight
; Licencias del icono anterior, que ya no se distribuye.
Type: files; Name: "{app}\licencias\ICONO-LICENCIA.txt"; Check: YaEstabaRamLight
Type: files; Name: "{app}\licencias\LGPL-3.0.txt"; Check: YaEstabaRamLight
Type: files; Name: "{app}\licencias\GPL-3.0.txt"; Check: YaEstabaRamLight

[Files]
Source: "dist\RamLight\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "LICENSE"; DestDir: "{app}"
; Python y las bibliotecas que van dentro (Tcl/Tk, OpenSSL...). La pasa construir.ps1.
Source: "{#LicenciaPython}"; DestDir: "{app}\licencias"; DestName: "PYTHON-LICENSE.txt"

[Icons]
Name: "{autoprograms}\RamLight"; Filename: "{app}\RamLight.exe"; AppUserModelID: "TheWolf1724.RamLight"
Name: "{autodesktop}\RamLight"; Filename: "{app}\RamLight.exe"; AppUserModelID: "TheWolf1724.RamLight"; Tasks: escritorio

[Run]
Filename: "{app}\RamLight.exe"; Description: "{cm:LaunchProgram,RamLight}"; Flags: nowait postinstall skipifsilent
; Al actualizar desde la propia aplicación se vuelve a abrir.
Filename: "{app}\RamLight.exe"; Flags: nowait; Check: Relanzar

[Code]
function Relanzar: Boolean;
var
  I: Integer;
begin
  Result := False;
  for I := 1 to ParamCount do
    if CompareText(ParamStr(I), '/RELANZAR') = 0 then
      Result := True;
end;

// Con /DIR= la carpeta puede ser la de otro programa: solo se limpia la propia.
function YaEstabaRamLight: Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\RamLight.exe'));
end;

// Al actualizar, la ventana de progreso sale donde estaba RamLight.
procedure Colocar;
var
  Centro: String;
  Coma: Integer;
begin
  Centro := ExpandConstant('{param:CENTRO|}');
  Coma := Pos(',', Centro);
  if Coma > 0 then
  begin
    WizardForm.Left := StrToIntDef(Copy(Centro, 1, Coma - 1), 0) - WizardForm.Width div 2;
    WizardForm.Top := StrToIntDef(Copy(Centro, Coma + 1, 12), 0) - WizardForm.Height div 2;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  // Antes de mostrarse, Inno la centra en la pantalla principal.
  if CurPageID = wpInstalling then
    Colocar;
end;

procedure CurInstallProgressChanged(CurProgress, MaxProgress: Integer);
begin
  if CurProgress = 0 then
    Colocar;
end;

// No se usa AppMutex: al actualizar, la aplicación aún vive unos segundos.
function InitializeUninstall: Boolean;
begin
  Result := True;
  while Result and CheckForMutexes('{#Mutex}') do
    Result := SuppressibleMsgBox('Cierra RamLight para poder desinstalarlo.',
                                 mbError, MB_OKCANCEL, IDCANCEL) = IDOK;
end;

[UninstallDelete]
Type: files; Name: "{localappdata}\RamLight\ramlight.log"
Type: files; Name: "{localappdata}\RamLight\actualizaciones.json"
Type: files; Name: "{localappdata}\RamLight\preferencias.json"
Type: files; Name: "{localappdata}\RamLight\actualizaciones\RamLight-*-instalador.exe*"
Type: dirifempty; Name: "{localappdata}\RamLight\actualizaciones"
Type: dirifempty; Name: "{localappdata}\RamLight"

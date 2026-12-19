; PutneySetup.iss — скрипт установщика для Inno Setup 6
; 1) Сначала собери putney.exe: запусти build_exe.bat (результат в dist\putney.exe)
; 2) Открой этот файл в Inno Setup и нажми Build -> Compile
; 3) Забирай установщик: Output\PutneySetup.exe

#define MyAppName "Putney"
#define MyAppVersion "0.16"
#define MyAppExeName "putney.exe"

[Setup]
AppId={6B081076-E902-4056-803C-A77EEBDC7C9A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
DefaultDirName={autopf}\Putney
DefaultGroupName=Putney
; ставится без прав администратора, в папку пользователя
PrivilegesRequired=lowest
OutputBaseFilename=PutneySetup
OutputDir=Output
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; добавляем putney в PATH — как делает установщик Python
ChangesEnvironment=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Files]
Source: "dist\putney.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Putney REPL"; Filename: "{app}\putney.exe"; Comment: "Учебный язык Putney — интерактивный режим"

[Run]
Filename: "{app}\putney.exe"; Description: "Запустить Putney (REPL)"; Flags: nowait postinstall skipifsilent
Filename: "cmd.exe"; Parameters: "/K putney"; Description: "Открыть командную строку и проверить putney"; Flags: postinstall skipifsilent unchecked

[Code]
const
  EnvironmentKey = 'Environment';

procedure EnvAddPath(Path: string);
var
  Paths: string;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, EnvironmentKey, 'Path', Paths) then
    RegWriteStringValue(HKEY_CURRENT_USER, EnvironmentKey, 'Path', Path)
  else
  begin
    if Pos(';' + Uppercase(Path) + ';', ';' + Uppercase(Paths) + ';') = 0 then
    begin
      if (Length(Paths) > 0) and (Paths[Length(Paths)] <> ';') then
        Paths := Paths + ';';
      RegWriteStringValue(HKEY_CURRENT_USER, EnvironmentKey, 'Path', Paths + Path);
    end;
  end;
end;

procedure EnvRemovePath(Path: string);
var
  Paths: string;
  P: Integer;
begin
  if RegQueryStringValue(HKEY_CURRENT_USER, EnvironmentKey, 'Path', Paths) then
  begin
    P := Pos(';' + Uppercase(Path) + ';', ';' + Uppercase(Paths) + ';');
    if P > 0 then
    begin
      Delete(Paths, P - 1, Length(Path) + 1);
      while Pos(';;', Paths) > 0 do
        StringChangeEx(Paths, ';;', ';', True);
      if Paths = ';' then
        Paths := '';
      RegWriteStringValue(HKEY_CURRENT_USER, EnvironmentKey, 'Path', Paths);
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    EnvAddPath(ExpandConstant('{{app}}'));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    EnvRemovePath(ExpandConstant('{{app}}'));
end;

Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
Name "AI Benchmark Control Center 0.10.0"
OutFile "..\..\AI-Benchmark-0.10.0-Setup.exe"
InstallDir "D:\AI-Benchmarks\Obsidian-0.7.0"
SetCompressor /SOLID lzma
!define MUI_ICON "..\src-tauri\icons\icon.ico"
!define MUI_UNICON "..\src-tauri\icons\icon.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\AI-Benchmark.exe"
!define MUI_FINISHPAGE_TEXT "First launch downloads verified llama.cpp packages (~770 MB) and NVIDIA source. Start with a short supervised diagnostic. Your previous launcher and benchmark history stay in place. Microsoft Edge WebView2 Runtime is required."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "This application requires 64-bit Windows." /SD IDOK
    Abort
  ${EndIf}
  System::Call 'kernel32::GetDriveTypeW(w "D:\") i.r0'
  IntCmp $0 3 +2
  StrCpy $INSTDIR "$LOCALAPPDATA\AI-Benchmarks\Obsidian-0.7.0"
FunctionEnd
Section "Install"
  SetShellVarContext current
  IfFileExists "$INSTDIR\.obsidian-070" approved
  IfFileExists "$INSTDIR\*.*" 0 approved
  MessageBox MB_ICONSTOP "Choose an empty folder to keep existing files safe." /SD IDOK
  Abort
  approved:
  SetOutPath "$INSTDIR"
  File /r "..\..\stage\*.*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  StrCpy $0 "D:\DEBUGGING LOGS\AI Benchmark Control Center"
  ClearErrors
  CreateDirectory "$0"
  FileOpen $1 "$0\startup.log" a
  IfErrors fallback preferred
  fallback:
  StrCpy $0 "$LOCALAPPDATA\AI-Benchmarks\Logs"
  CreateDirectory "$0"
  Goto logshortcut
  preferred:
  FileClose $1
  logshortcut:
  ClearErrors
  CreateShortcut "$DESKTOP\AI Benchmark Control Center 0.7.lnk" "$INSTDIR\AI-Benchmark.exe"
  IfErrors 0 shortcuts_ok
  MessageBox MB_ICONEXCLAMATION "One or more desktop shortcuts could not be created. Launch $INSTDIR\AI-Benchmark.exe directly." /SD IDOK
  shortcuts_ok:
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070" "DisplayName" "AI Benchmark Control Center 0.10.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070" "DisplayIcon" "$INSTDIR\AI-Benchmark.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070" "DisplayVersion" "0.10.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070" "InstallLocation" "$INSTDIR"
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  IfFileExists "$INSTDIR\.obsidian-070" +2 0
  Abort
  Delete "$DESKTOP\AI Benchmark Control Center 0.7.lnk"
  Delete "$DESKTOP\AI Benchmark History 0.7.lnk"
  Delete "$DESKTOP\AI Benchmark Repair 0.7.lnk"
  Delete "$DESKTOP\AI Benchmark Diagnostics 0.7.lnk"
  !include "remove-files.nsh"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ObsidianBench070"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd

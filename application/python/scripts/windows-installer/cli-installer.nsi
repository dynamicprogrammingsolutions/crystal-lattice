; The installer of the command-line tool alone, for Windows.
;
; The tool's build compiles this with makensis on the Windows host that
; built the archive (`application/python/scripts/windows_installer.py`, by
; `release_cli.py build --target windows-<arch>`) and passes the defines.
; The installer carries the archive and the script installer
; (`application/python/scripts/install.ps1`) and runs that script on the
; archive: one code path installs the tool, whether a user downloads a
; script or runs this installer.
;
; Per user, without questions: the script decides the command directory, as
; it does when it is downloaded.

!include "MUI2.nsh"
!include "LogicLib.nsh"

!ifndef VERSION
  !error "VERSION is not defined"
!endif
!ifndef ARCH
  !error "ARCH is not defined"
!endif
!ifndef ARCHIVE
  !error "ARCHIVE is not defined"
!endif
!ifndef ARCHIVE_NAME
  !error "ARCHIVE_NAME is not defined"
!endif
!ifndef FOLDER
  !error "FOLDER is not defined"
!endif
!ifndef ICON
  !error "ICON is not defined"
!endif
!ifndef INSTALL_PS1
  !error "INSTALL_PS1 is not defined"
!endif
!ifndef UNINSTALL_PS1
  !error "UNINSTALL_PS1 is not defined"
!endif
!ifndef RUNNER_PS1
  !error "RUNNER_PS1 is not defined"
!endif
!ifndef OUTPUT
  !error "OUTPUT is not defined"
!endif

!define ROOTNAME ".local\opt\crystal-lattice-cli"
!define UNINSTALLKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Crystal Lattice CLI"
!define UNINSTALLER "Uninstall-crystal-lattice-cli.exe"

Name "Crystal Lattice CLI ${VERSION}"
OutFile "${OUTPUT}"
Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel user
BrandingText "Crystal Lattice"
!define MUI_ICON "${ICON}"
!define MUI_UNICON "${ICON}"
Icon "${ICON}"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Crystal Lattice CLI"
  SetDetailsPrint both
  DetailPrint "Installing the Crystal Lattice command-line tool ${VERSION} (${ARCH})."

  ; What came of the installation is kept beside the versions: a silent
  ; installer shows nothing, and a failure should leave its reason behind.
  CreateDirectory "$PROFILE\${ROOTNAME}"
  FileOpen $1 "$PROFILE\${ROOTNAME}\installer-log.txt" w
  FileWrite $1 "Crystal Lattice CLI ${VERSION} (${ARCH})$\r$\n"

  ; The archive and the script that installs it, side by side. The temporary
  ; folder is empty until it is asked for: without the line that follows, the
  ; files went to a folder at the root of the drive.
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\cli"
  File "/oname=install.ps1" "${INSTALL_PS1}"
  File "/oname=run-script-with-log.ps1" "${RUNNER_PS1}"
  File "/oname=${ARCHIVE_NAME}" "${ARCHIVE}"

  ; The script takes the archive from its environment instead of downloading.
  System::Call 'kernel32::SetEnvironmentVariable(t "CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE", t "$PLUGINSDIR\cli\${ARCHIVE_NAME}")i.r0'
  ; The script runs through its runner with plain arguments, and what it says
  ; is kept in install-log.txt beside the versions.
  nsExec::ExecToLog 'powershell -NoProfile -ExecutionPolicy Bypass -File "$PLUGINSDIR\cli\run-script-with-log.ps1" -Script "$PLUGINSDIR\cli\install.ps1" -Log "$PROFILE\${ROOTNAME}\install-log.txt"'
  Pop $0
  FileWrite $1 "exit: $0$\r$\n"
  FileClose $1
  ${If} $0 == "error"
    DetailPrint "The installer script could not be started."
    SetErrorLevel 1
    Abort
  ${EndIf}
  ${If} $0 != 0
    DetailPrint "The command-line tool was not installed (the installer script exited with $0; see install-log.txt beside the versions)."
    SetErrorLevel $0
    Abort
  ${EndIf}

  ; The uninstaller, beside the versions, where it can read what is in use.
  CreateDirectory "$PROFILE\${ROOTNAME}"
  SetOutPath "$PROFILE\${ROOTNAME}"
  File "/oname=uninstall-cli.ps1" "${UNINSTALL_PS1}"
  WriteUninstaller "$PROFILE\${ROOTNAME}\${UNINSTALLER}"

  WriteRegStr HKCU "${UNINSTALLKEY}" "DisplayName" "Crystal Lattice CLI"
  WriteRegStr HKCU "${UNINSTALLKEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALLKEY}" "Publisher" "Crystal Lattice"
  WriteRegStr HKCU "${UNINSTALLKEY}" "DisplayIcon" "$PROFILE\${ROOTNAME}\${FOLDER}\python\python.exe"
  WriteRegStr HKCU "${UNINSTALLKEY}" "InstallLocation" "$PROFILE\${ROOTNAME}\${FOLDER}"
  WriteRegStr HKCU "${UNINSTALLKEY}" "UninstallString" '"$PROFILE\${ROOTNAME}\${UNINSTALLER}"'
  WriteRegStr HKCU "${UNINSTALLKEY}" "QuietUninstallString" '"$PROFILE\${ROOTNAME}\${UNINSTALLER}" /S'
  WriteRegDWORD HKCU "${UNINSTALLKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALLKEY}" "NoRepair" 1
  DetailPrint "Installed. The command is crystal-lattice; a new terminal finds it."
SectionEnd

Section "Uninstall"
  ; The script says in the details what it removed and what it kept, because
  ; a workspace service or the application still uses it.
  SetDetailsPrint both
  nsExec::ExecToLog 'powershell -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\uninstall-cli.ps1" -Root "$INSTDIR" -Stem "${FOLDER}"'
  Pop $0
  ${If} $0 == "error"
    DetailPrint "The uninstall script could not be started."
  ${ElseIf} $0 != 0
    DetailPrint "The uninstall script exited with $0."
  ${EndIf}
  DeleteRegKey HKCU "${UNINSTALLKEY}"
  Delete "$INSTDIR\uninstall-cli.ps1"
  RMDir "$INSTDIR"
SectionEnd

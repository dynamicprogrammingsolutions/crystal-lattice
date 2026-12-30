; Hooks of the NSIS installer (tauri.conf.json, bundle.windows.nsis.installerHooks).
;
; The command-line tool's archive that an `app-with-cli` build ships is a
; resource under $INSTDIR\cli. A release ships one archive; an installer of
; an earlier release leaves its own there, and the folder grows with every
; release (by 0.2.7 it held four archives, 450 MB, and the application
; picked the newest). Before this release's files are copied, the folder of
; the release before is removed.
!macro NSIS_HOOK_PREINSTALL
  RMDir /r "$INSTDIR\cli"
!macroend

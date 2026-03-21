; rMoney — NSIS uninstaller hooks
; Referenced from tauri.conf.json > bundle.windows.nsis.installerHooks
;
; NSIS_HOOK_PREUNINSTALL runs before Tauri removes files, registry keys,
; and shortcuts.  We prompt the user and optionally delete the AppData
; folder so no data is left behind after a full uninstall.

!macro NSIS_HOOK_PREUNINSTALL
  MessageBox MB_YESNO|MB_ICONQUESTION \
    "Do you want to remove your rMoney data (transactions, settings, backups)?$\r$\nChoose 'No' to keep your data if you plan to reinstall." \
    IDNO rmoney_keep_data

  RMDir /r "$APPDATA\rMoney"

  rmoney_keep_data:
!macroend

; Required stub — must be defined even if empty
!macro NSIS_HOOK_POSTUNINSTALL
!macroend

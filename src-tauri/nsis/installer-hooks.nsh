; Keep the actual Windows shortcuts aligned with the runtime taskbar identity.
; Tauri's default NSIS template already writes AppUserModelID; this hook also
; binds each installer-created shortcut to the packaged branded ICO explicitly.
; Tauri maps bundle.resources below $RESOURCE, which is $INSTDIR\resources on NSIS.
!macro NSIS_HOOK_POSTINSTALL
  IfFileExists "$INSTDIR\resources\icons\ASKOZERO.ico" 0 asko_icon_resource_missing

  !if "${STARTMENUFOLDER}" != ""
    StrCpy $0 "$SMPROGRAMS\$AppStartMenuFolder\${PRODUCTNAME}.lnk"
  !else
    StrCpy $0 "$SMPROGRAMS\${PRODUCTNAME}.lnk"
  !endif
  IfFileExists "$0" 0 asko_no_start_menu_shortcut
  CreateShortcut "$0" "$INSTDIR\${MAINBINARYNAME}.exe" "" "$INSTDIR\resources\icons\ASKOZERO.ico" 0
  !insertmacro SetLnkAppUserModelId "$0"
  DetailPrint "ASKOZERO branded icon and AppUserModelID applied to Start Menu shortcut."

asko_no_start_menu_shortcut:
  IfFileExists "$DESKTOP\${PRODUCTNAME}.lnk" 0 asko_icon_hook_done
  CreateShortcut "$DESKTOP\${PRODUCTNAME}.lnk" "$INSTDIR\${MAINBINARYNAME}.exe" "" "$INSTDIR\resources\icons\ASKOZERO.ico" 0
  !insertmacro SetLnkAppUserModelId "$DESKTOP\${PRODUCTNAME}.lnk"
  DetailPrint "ASKOZERO branded icon and AppUserModelID applied to Desktop shortcut."
  Goto asko_icon_hook_done

asko_icon_resource_missing:
  DetailPrint "ERROR: required ASKOZERO.ico is missing from $INSTDIR\resources\icons\ASKOZERO.ico."
  MessageBox MB_ICONSTOP|MB_OK "ASKOZERO installation is incomplete: its branded icon resource is missing. Rebuild the installer from a complete source package."
  Abort
asko_icon_hook_done:
!macroend

; Silent NSIS upgrades overlay the previous installation. Remember its identity
; before Tauri replaces the uninstall registry entry.
Var SmkLegacyUpgrade

!macro NSIS_HOOK_PREINSTALL
  StrCpy $SmkLegacyUpgrade 0
  Push $0
  ReadRegStr $0 SHCTX "${UNINSTKEY}" "DisplayVersion"
  StrCmp $0 "0.10.0" 0 smk_checked
  ReadRegStr $0 SHCTX "${UNINSTKEY}" "UninstallString"
  StrCmp $0 '$\"$INSTDIR\uninstall.exe$\"' 0 smk_checked
  StrCpy $SmkLegacyUpgrade 1
  smk_checked:
  Pop $0
!macroend

!macro SMK_CHECK_DIRECTORY path
  System::Call 'kernel32::GetFileAttributesW(w "${path}") i.r0'
  IntOp $0 $0 & 0x410
  IntCmp $0 0x10 0 smk_skip smk_skip
!macroend

!macro NSIS_HOOK_POSTINSTALL
  StrCmp $SmkLegacyUpgrade 1 0 smk_done
  ; Only the eight known stale metadata files. Never recursively remove a
  ; directory or touch the user's data profile.
  Push $0
  ; Skip missing directories and junctions (DIRECTORY | REPARSE_POINT).
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server\_internal"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server\_internal\cryptography-46.0.7.dist-info"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server\_internal\cryptography-46.0.7.dist-info\licenses"
  StrCpy $0 "$INSTDIR\server\_internal\cryptography-46.0.7.dist-info"
  Delete "$0\INSTALLER"
  Delete "$0\METADATA"
  Delete "$0\RECORD"
  Delete "$0\REQUESTED"
  Delete "$0\WHEEL"
  Delete "$0\licenses\LICENSE"
  Delete "$0\licenses\LICENSE.APACHE"
  Delete "$0\licenses\LICENSE.BSD"
  RMDir "$0\licenses"
  RMDir "$0"
  smk_skip:
  Pop $0
  smk_done:
!macroend

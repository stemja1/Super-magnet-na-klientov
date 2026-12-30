; Silent NSIS upgrades overlay the previous installation. Remember its identity
; before Tauri replaces the uninstall registry entry.
Var SmkLegacyUpgrade

!macro NSIS_HOOK_PREINSTALL
  ; NSIS runs under WOW64. Check native x64 libraries without installing them.
  IfFileExists "$WINDIR\Sysnative\vcruntime140.dll" 0 smk_missing
  IfFileExists "$WINDIR\Sysnative\vcruntime140_1.dll" 0 smk_missing
  IfFileExists "$WINDIR\Sysnative\msvcp140.dll" 0 smk_missing
  IfFileExists "$WINDIR\Sysnative\vcomp140.dll" smk_ready smk_missing
  smk_missing:
  MessageBox MB_OK|MB_ICONSTOP "Najprv nainstalujte Microsoft Visual C++ Redistributable x64 (v14) z https://aka.ms/vc14/vc_redist.x64.exe" /SD IDOK
  SetErrorLevel 42
  Abort
  smk_ready:
  StrCpy $SmkLegacyUpgrade 0
  Push $0
  ReadRegStr $0 SHCTX "${UNINSTKEY}" "DisplayVersion"
  StrCmp $0 "0.10.0" smk_known
  StrCmp $0 "1.0.0-rc.1" 0 smk_checked
  smk_known:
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
  ; Delete only previously shipped files. Never recursively remove a
  ; directory or touch the user's data profile.
  Push $0
  ; Skip missing directories and junctions (DIRECTORY | REPARSE_POINT).
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server"
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server\_internal"
  StrCpy $0 "$INSTDIR\server\_internal"
  Delete "$0\MSVCP140.dll"
  Delete "$0\VCOMP140.DLL"
  Delete "$0\VCRUNTIME140.dll"
  Delete "$0\VCRUNTIME140_1.dll"
  Delete "$0\api-ms-win-core-console-l1-1-0.dll"
  Delete "$0\api-ms-win-core-datetime-l1-1-0.dll"
  Delete "$0\api-ms-win-core-debug-l1-1-0.dll"
  Delete "$0\api-ms-win-core-errorhandling-l1-1-0.dll"
  Delete "$0\api-ms-win-core-fibers-l1-1-0.dll"
  Delete "$0\api-ms-win-core-fibers-l1-1-1.dll"
  Delete "$0\api-ms-win-core-file-l1-1-0.dll"
  Delete "$0\api-ms-win-core-file-l1-2-0.dll"
  Delete "$0\api-ms-win-core-file-l2-1-0.dll"
  Delete "$0\api-ms-win-core-handle-l1-1-0.dll"
  Delete "$0\api-ms-win-core-heap-l1-1-0.dll"
  Delete "$0\api-ms-win-core-interlocked-l1-1-0.dll"
  Delete "$0\api-ms-win-core-kernel32-legacy-l1-1-1.dll"
  Delete "$0\api-ms-win-core-libraryloader-l1-1-0.dll"
  Delete "$0\api-ms-win-core-localization-l1-2-0.dll"
  Delete "$0\api-ms-win-core-memory-l1-1-0.dll"
  Delete "$0\api-ms-win-core-namedpipe-l1-1-0.dll"
  Delete "$0\api-ms-win-core-processenvironment-l1-1-0.dll"
  Delete "$0\api-ms-win-core-processthreads-l1-1-0.dll"
  Delete "$0\api-ms-win-core-processthreads-l1-1-1.dll"
  Delete "$0\api-ms-win-core-profile-l1-1-0.dll"
  Delete "$0\api-ms-win-core-rtlsupport-l1-1-0.dll"
  Delete "$0\api-ms-win-core-string-l1-1-0.dll"
  Delete "$0\api-ms-win-core-synch-l1-1-0.dll"
  Delete "$0\api-ms-win-core-synch-l1-2-0.dll"
  Delete "$0\api-ms-win-core-sysinfo-l1-1-0.dll"
  Delete "$0\api-ms-win-core-sysinfo-l1-2-0.dll"
  Delete "$0\api-ms-win-core-timezone-l1-1-0.dll"
  Delete "$0\api-ms-win-core-util-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-conio-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-convert-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-environment-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-filesystem-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-heap-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-locale-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-math-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-private-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-process-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-runtime-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-stdio-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-string-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-time-l1-1-0.dll"
  Delete "$0\api-ms-win-crt-utility-l1-1-0.dll"
  Delete "$0\ucrtbase.dll"
  IfFileExists "$0\numpy.libs" 0 smk_metadata
  !insertmacro SMK_CHECK_DIRECTORY "$INSTDIR\server\_internal\numpy.libs"
  Delete "$INSTDIR\server\_internal\numpy.libs\libopenblas64__v0.3.23-293-gc2f4bdbb-gcc_10_3_0-2bde3a66a51006b2b53eb373ff767a3f.dll"
  RMDir "$INSTDIR\server\_internal\numpy.libs"
  smk_metadata:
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

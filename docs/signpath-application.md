# SignPath Foundation application draft

Internal preparation only. No application or agreement has been submitted. Use the [official form](https://signpath.org/apply.html) once the [eligibility checklist](oss-signing.md) is complete.

## Project summary

Super magnet na klientov is a local-first CRM for Slovak B2B teams. It manages company and contact records, imports and exports data, supports sales workflows and runs language models locally. Users can connect mail and Google document services and query Slovak public business registers. The desktop app uses Tauri, WebView2, a bundled Python API on loopback and SQLite.

| Field | Proposed answer |
| --- | --- |
| Project and source | [Super magnet na klientov](https://github.com/stemja1/Super-magnet-na-klientov), maintained under the GitHub account stemja1 |
| Project license | [MIT](../LICENSE). Third-party licensing review pending. |
| Requested scope | Authenticode signing of the Windows x64 NSIS installer only. Candidate filename `Super magnet na klientov_1.0.0_x64-setup.exe`. No separate signing of upstream libraries. |
| Build | [GitHub Actions](../.github/workflows/ci.yml) and [Windows build script](../scripts/build_desktop.ps1). [Successful reference run](https://github.com/stemja1/Super-magnet-na-klientov/actions/runs/52692739201) for [11510d0](https://github.com/stemja1/Super-magnet-na-klientov/commit/11510d037e8233a7c1b27cdbeb78d7aa24adca1a). |
| Test evidence | [Offline installation and upgrade](windows-upgrade-0.10.0.json), [self-signed test only](windows-signing-test.json). These are local results, not public releases or proof of adoption. |
| Governance | [Code signing policy](code-signing-policy.md). Named roles and MFA confirmation pending. |

## Questions for the Foundation

Would the Microsoft Visual C++ runtime DLLs bundled with the Python server qualify as system libraries under your policy? Is signing the outer NSIS installer alone acceptable while the bundled project server lacks product metadata? What additional independent evidence of adoption would you accept for a Slovak-language project?

## Complete privately before submission

- Authorized contact, role, email and confirmation of control over the repository.
- Public download URL for an existing Windows release, exact release source and verifiable adoption evidence.
- Confirmed team assignments and MFA, approval procedure, dependency notices and reviewed privacy disclosures.

Do not attach credentials, customer records, a signing key or the TEST-ONLY executable.

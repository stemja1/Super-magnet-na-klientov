# SignPath Foundation application draft

Internal preparation only. No application or agreement has been submitted. Use the [official form](https://signpath.org/apply.html) once the [eligibility checklist](oss-signing.md) is complete.

## Project summary

Super magnet na klientov is a local-first CRM for Slovak B2B teams. It manages company and contact records, imports and exports data, supports sales workflows and runs language models locally. Users can connect mail and Google document services and query Slovak public business registers. The desktop app uses Tauri, WebView2, a bundled Python API on loopback and SQLite.

| Field | Proposed answer |
| --- | --- |
| Project and source | [Super magnet na klientov](https://github.com/stemja1/Super-magnet-na-klientov), maintained under the GitHub account stemja1 |
| Project license | [MIT](../LICENSE). [Dependency inventory and source checks](license-audit-rc1.md) available for review. |
| Requested scope | Authenticode signing of the Windows x64 NSIS installer only. Candidate filename `Super magnet na klientov_1.0.0-rc.1_x64-setup.exe`. No separate signing of upstream libraries. |
| Build | [GitHub Actions](../.github/workflows/ci.yml) and [Windows build script](../scripts/build_desktop.ps1). Supply the verified run URL, commit and unsigned-nsis artifact ID after all release checks pass. |
| Test evidence | [Local installation and upgrade](windows-rc1.json), [self-signed test only](windows-signing-test.json). These are local results, not public releases or proof of adoption. |
| Governance | [Code signing policy](code-signing-policy.md). Named roles and MFA confirmation pending. |

## Questions for the Foundation

The installer requires a separately installed Microsoft Visual C++ runtime. Is signing the outer NSIS installer alone acceptable while the bundled project server lacks product metadata? What additional independent evidence of adoption would you accept for a Slovak-language project?

## Complete privately before submission

- Authorized contact, role, email and confirmation of control over the repository.
- Public download URL for an existing Windows release, exact release source and verifiable adoption evidence.
- Confirmed team assignments and MFA, approval procedure, dependency notices and reviewed privacy disclosures.

Do not attach credentials, customer records, a signing key or the TEST-ONLY executable.

### Proposed artifact configuration

[RC policy](../scripts/signpath-rc.xml) targets one versioned x64 NSIS installer inside the GitHub Actions ZIP. The staging script checks product metadata against Tauri and the policy. The configuration has passed local XSD validation. Service-side testing and approval are pending.

### Evidence to attach after a public Windows release

| Evidence | What the maintainer should supply |
| --- | --- |
| Distribution | Permanent public URL for the Windows x64 NSIS release, date, functionality, license and uninstall instructions |
| Provenance | Exact source commit, successful push run, attempt, artifact ID, ZIP and EXE SHA-256 from the same run |
| Reputation | Independent public reviews, issue links or verifiable download statistics, without customer data |
| Accountability | Public role assignments, confirmation of MFA and manual approval, links to privacy and code signing policies |

The first public installer must be described as unsigned if it has no trusted signature. Do not instruct users to disable Windows protections. No evidence of public distribution or adoption has been supplied yet.

# DoD Linux Compatibility Matrix

> **Disclaimer:** Community project, not affiliated with or endorsed by DoD.

A living matrix of which **public-facing** DoD and federal web services work on Linux, and what legitimate setup (such as DoD root certificates or smart-card middleware) they need. Anyone can contribute by pull request.

## Scope & Rules

- **Public-facing services only.** Only sites any service member can reach from the open internet with a CAC, Login.gov, or a username and password.
- **No internal details.** No internal URLs, intranet/NIPR-only hosts, tenant or workspace IDs, IP addresses, network details, or screenshots that show PII or anything sensitive.
- **Workarounds can't defeat security controls.** Fixing a missing DoD root certificate or configuring PKCS#11 (`opensc-pkcs11.so`) is fine. Getting around a device-compliance check, Conditional Access policy, or posture check is not, and a pull request that does that gets rejected. See [CONTRIBUTING.md](CONTRIBUTING.md).
- **No official seals, emblems, or logos.**
- **No fabricated results.** A service is only marked as working after someone reports a real test with a date. Everything else stays `Needs Verification`.

## Status Legend

| Status | Meaning |
| --- | --- |
| `Works` | Works on Linux with no special setup. |
| `Works with Setup` | Works after legitimate setup, such as installing DoD root certificates or configuring the OpenSC PKCS#11 module. |
| `Partial` | Some functions work on Linux; others are limited or unavailable. |
| `Broken` | Does not work on Linux, even with legitimate setup. |
| `Needs Verification` | Not yet tested or reported for this matrix. |

## Compatibility Matrix

The table below is generated from [`data/services.json`](data/services.json) by [`scripts/matrix.py`](scripts/matrix.py). Edit the JSON, not the table.

<!-- MATRIX:START -->

| Service | Category | Auth | Status | Browsers Tested | Approved Setup | Last Verified |
| --- | --- | --- | --- | --- | --- | --- |
| [Azure Virtual Desktop Web Client (US Gov)](https://client.wvd.azure.us/) | Virtual Desktop | CAC | Partial | Not yet verified | Known limitation documented in the EITaaS guide in this repo (../EITaaS-VDI-Debian-Ubuntu-CAC/README.md): the browser web client is fine for sign-in and downloading the workspace profile, but it cannot redirect a smart card into the session, so CAC sites inside the VDI will not work through the browser. That guide documents the Linux route that does redirect the CAC (FreeRDP 3.x SDL client + eitaas-vdi launcher + native Chrome). No fresh matrix test; report your browser and result via PR. | Unverified |
| [DoD SAFE](https://safe.apps.mil/) | File Transfer | CAC | Needs Verification | Not yet verified | Not yet tested for this matrix. Start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). Report your browser, distro and result via PR. | Unverified |
| [DTS (Defense Travel System)](https://dtsproweb.defensetravel.osd.mil/dts-app/pubsite/all/view/) | Travel & Pay | CAC | Needs Verification | Not yet verified | Not yet tested for this matrix. The site presents a DoD PKI server certificate, so start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). Report your browser, distro and result via PR. | Unverified |
| [ID Card Office Online (IDCO)](https://idco.dmdc.osd.mil/idco/) | Benefits & ID | CAC, Username/Password | Needs Verification | Not yet verified | Not yet tested for this matrix. DMDC has moved milConnect and IDCO sign-in to myAuth (CAC or username/password plus MFA). For CAC sign-in, start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). Report your browser, distro and result via PR. | Unverified |
| [Microsoft 365 GCC High (Web)](https://portal.office365.us/) | Collaboration & Office | CAC, Username/Password | Needs Verification | Not yet verified | Not yet tested for this matrix. For CAC sign-in, start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). If your organization enforces a device-compliance or Conditional Access requirement, report that limitation as-is; do not work around it. Report your browser, distro and result via PR. | Unverified |
| [Microsoft Teams GCC High (Web)](https://dod.teams.microsoft.us/) | Collaboration & Office | CAC, Username/Password | Needs Verification | Not yet verified | Not yet tested for this matrix. For CAC sign-in, start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). If your organization enforces a device-compliance or Conditional Access requirement, report that limitation as-is; do not work around it. Report your browser, distro and result via PR. | Unverified |
| [milConnect](https://milconnect.dmdc.osd.mil/) | Benefits & ID | CAC, Username/Password | Needs Verification | Not yet verified | Not yet tested for this matrix. Listed as a CAC test site in ../LinuxDoDCACSetup.md. DMDC has moved milConnect sign-in to myAuth (CAC or username/password plus MFA). Start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). Report your browser, distro and result via PR. | Unverified |
| [MyPay (DFAS)](https://mypay.dfas.mil/) | Travel & Pay | Username/Password | Needs Verification | Not yet verified | Not yet tested for this matrix. If you sign in with a CAC, start with the DoD root CA and OpenSC PKCS#11 (opensc-pkcs11.so) setup in ../LinuxDoDCACSetup.md (Firefox) or ../BraveDoDCACSetup.md (Brave). Report your browser, distro and result via PR. | Unverified |
| [VA.gov](https://www.va.gov/) | Benefits & ID | Login.gov, ID.me | Needs Verification | Not yet verified | Not yet tested for this matrix. Sign-in uses Login.gov or ID.me rather than a CAC, so no DoD certificate setup is normally needed. Report your browser, distro and result via PR. | Unverified |

_9 services. Partial: 1, Needs Verification: 8._

<!-- MATRIX:END -->

## Setup Guides in This Repo

- [LinuxDoDCACSetup.md](../LinuxDoDCACSetup.md): DoD CAC authentication on Pop!_OS with Firefox (DoD root CAs and the OpenSC PKCS#11 module).
- [BraveDoDCACSetup.md](../BraveDoDCACSetup.md): DoD CAC and certificates in Brave on Linux.
- [EITaaS-VDI-Debian-Ubuntu-CAC/README.md](../EITaaS-VDI-Debian-Ubuntu-CAC/README.md): EITaaS VDI on Debian/Ubuntu Linux with DoD CAC, including why the Azure Virtual Desktop browser web client can't redirect a CAC into the session.

DoD root certificate bundles should only be downloaded from the official DoD PKI source listed in those guides.

## How to Contribute

1. Read [CONTRIBUTING.md](CONTRIBUTING.md), especially the hard rules.
2. Edit [`data/services.json`](data/services.json) (keep entries sorted by name).
3. Regenerate and check the table, then run the tests:

```bash
python3 scripts/matrix.py render
python3 scripts/matrix.py check
uvx --with 'pytest>=9.0.3' pytest -v   # or: python3 -m pytest -v
```

4. Open a pull request using [PR_TEMPLATE.md](PR_TEMPLATE.md).

`matrix.py` uses only the Python 3 standard library. Validation rejects `http://` URLs, private IPs, internal hostnames, GUIDs/tenant IDs, email addresses, and security-control bypass wording.

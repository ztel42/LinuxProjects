# Contributing to the DoD Linux Compatibility Matrix

> **Disclaimer:** Community project, not affiliated with or endorsed by DoD.

Thanks for helping! This matrix tracks which public-facing DoD and federal web services work on Linux and what legitimate setup they need. Please read the hard rules before opening a pull request.

## Hard Rules (PRs violating these will be rejected)

1. **Public-facing services only.** Only list sites any service member can reach from the open internet with a CAC, Login.gov, or a username and password. No internal URLs, intranet hostnames, NIPR-only or classified hosts, tenant/workspace IDs, IP addresses, or network topology details.
2. **Workarounds cannot defeat security controls.** Fixing a missing DoD root certificate or configuring PKCS#11 smart card middleware is fine. Getting around a device-compliance check, Conditional Access policy, or endpoint posture check is not, and any pull request that does that will be rejected. The same goes for disabling TLS/certificate verification or extracting smart-card private keys. If a service blocks Linux because of a compliance or posture policy, record that as a limitation; don't route around it.
3. **No PII or sensitive screenshots.** No names, EDIPI/DoD IDs, emails, CAC certificate subjects, org/unit identifiers, or session tokens. Prefer text reports; if you attach a screenshot, it must show none of these and nothing sensitive.
4. **No DoD seals, military branch emblems, or official logos.**

Also: **don't report results you didn't actually get.** Only mark a service `Works`, `Works with Setup`, `Partial`, or `Broken` if you tested it, and include the date in `last_verified`.

## What to edit

- `data/services.json` is the source of truth. The table in `README.md` is generated from it.
- Keep entries sorted alphabetically by name and keep the field order shown below.

Each entry looks like this:

```json
{
  "name": "Example Service",
  "category": "Benefits & ID",
  "url": "https://www.example.gov/",
  "auth_methods": ["CAC"],
  "status": "Needs Verification",
  "browsers_tested": ["Not yet verified"],
  "approved_setup": "What legitimate setup is needed, or a known public limitation.",
  "last_verified": "Unverified"
}
```

Allowed values:

| Field | Allowed values |
| --- | --- |
| `category` | `Collaboration & Office`, `Travel & Pay`, `File Transfer`, `Benefits & ID`, `Virtual Desktop`, `Other` |
| `url` | Public `https://` homepage only (no query strings, fragments, or credentials) |
| `auth_methods` | `CAC`, `Login.gov`, `Username/Password`, `ID.me`, `DS Logon` |
| `status` | `Works`, `Works with Setup`, `Partial`, `Broken`, `Needs Verification` |
| `browsers_tested` | Browser names and versions, or `["Not yet verified"]` |
| `last_verified` | `YYYY-MM-DD`, or `"Unverified"` |

`Needs Verification` must use `"Unverified"`. `Works`, `Works with Setup`, and `Broken` need a real `YYYY-MM-DD` date.

## Pull request workflow

1. Fork the repo and create a branch.
2. Edit `data/services.json`: add or update a service, with the distro and browser you used in `browsers_tested`.
3. Regenerate the README table:

```bash
python3 scripts/matrix.py render
```

4. Check the data and confirm the README is in sync:

```bash
python3 scripts/matrix.py check
```

5. Run the tests:

```bash
uvx --with 'pytest>=9.0.3' pytest -v   # or: python3 -m pytest -v
```

6. Open a pull request and fill in [PR_TEMPLATE.md](PR_TEMPLATE.md).

Maintainers may ask for changes or close a PR that breaks the hard rules.

## Security issues

Don't open a public issue for security problems. See the repository [SECURITY.md](../SECURITY.md).

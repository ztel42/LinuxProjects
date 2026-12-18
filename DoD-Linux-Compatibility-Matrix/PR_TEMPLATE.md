# Pull Request Checklist

Copy this into your pull request description and tick each box.

## Summary

- Service(s) changed:
- Distro and version:
- Browser(s) and version:
- What you tested and saw:

## Checklist

- [ ] I only listed **public-facing** services reachable from the open internet with a CAC, Login.gov, or a username and password.
- [ ] The URL is a public `https://` homepage. No internal URLs, intranet hostnames, tenant/workspace IDs, IP addresses, or network details.
- [ ] My workaround does **not** defeat a security control. No bypassing device-compliance checks, Conditional Access policies, or posture checks, and no disabling TLS/certificate verification.
- [ ] No PII or sensitive information: no names, EDIPI/DoD IDs, emails, CAC certificate subjects, org/unit identifiers, or session tokens, including in screenshots.
- [ ] No DoD seals, military branch emblems, or official logos.
- [ ] Status values reflect tests I actually ran, with a `YYYY-MM-DD` date in `last_verified` (or `Needs Verification` / `"Unverified"`).
- [ ] I edited `data/services.json` and ran `python3 scripts/matrix.py render`.
- [ ] `python3 scripts/matrix.py check` passes.
- [ ] The tests pass (`pytest -v`).

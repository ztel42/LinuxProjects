#!/usr/bin/env python3
"""DoD Linux Compatibility Matrix tooling (zero dependencies, Python 3.8+).

Subcommands:
  validate  check data/services.json schema, enums, ordering and OPSEC/policy guardrails
  render    regenerate the Markdown table in README.md between the MATRIX markers
  check     run validate AND confirm README.md is in sync with the rendered table
"""
from __future__ import annotations

import argparse
import datetime as _dt
import ipaddress
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "services.json"
README_PATH = ROOT / "README.md"

START = "<!-- MATRIX:START -->"
END = "<!-- MATRIX:END -->"

FIELDS = [
    "name",
    "category",
    "url",
    "auth_methods",
    "status",
    "browsers_tested",
    "approved_setup",
    "last_verified",
]
CATEGORIES = {
    "Collaboration & Office",
    "Travel & Pay",
    "File Transfer",
    "Benefits & ID",
    "Virtual Desktop",
    "Other",
}
AUTH_METHODS = {"CAC", "Login.gov", "Username/Password", "ID.me", "DS Logon"}
STATUSES = ["Works", "Works with Setup", "Partial", "Broken", "Needs Verification"]
NOT_VERIFIED = "Not yet verified"

# --- OPSEC / policy patterns -------------------------------------------------
GUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d{1,3}){3})(?![\d.])")
SSN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
EDIPI_RE = re.compile(r"\b(?:EDIPI|DoD ?ID(?: number)?)\b\s*[:#]?\s*\d{6,}", re.I)
INTERNAL_SUFFIXES = (  # built from parts so the literal never appears in project files
    "." + "smil" + ".mil", ".local", ".internal", ".corp", ".lan", ".intranet", ".nipr.mil", ".sgov.gov")
INTERNAL_TEXT_RE = re.compile(
    r"(?<![A-Za-z0-9-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:" + "smil" + r"\.mil|local|internal|corp|lan|intranet|nipr\.mil|sgov\.gov)(?![A-Za-z0-9-])",
    re.I,
)
BLOCKED_SCHEMES_RE = re.compile(r"\b(?:http|ftp|file|smb)://", re.I)

BYPASS_PATTERNS = [
    (r"\b(?:by-?pass(?:es|ed|ing)?|circumvent\w*|evad\w*|defeat\w*|get(?:ting)? around|work(?:ing)? around|sidestep\w*|trick\w*|fool\w*)\b[^.\n]{0,60}\b(?:compliance|compliant|conditional access|posture|device check|device-check|intune|mdm|endpoint (?:check|protection)|security control|policy|policies|mfa|multi-factor|2fa)\b",
     "security-control bypass"),
    (r"\b(?:compliance|compliant|conditional access|posture|device check|intune|mdm)\b[^.\n]{0,40}\b(?:by-?pass(?:es|ed|ing)?|circumvent\w*|evad\w*|defeat\w*)\b",
     "security-control bypass"),
    (r"\bspoof\w*\b[^.\n]{0,60}\b(?:user[- ]agent|compliance|compliant|device|posture|os|operating system|platform|windows|mac(?:os)?|managed|mdm|intune)\b",
     "spoofing a device/compliance signal"),
    (r"\b(?:user[- ]agent switch\w*|change (?:the|your) user[- ]agent)\b[^.\n]{0,60}\b(?:compliance|compliant|managed|windows|conditional access|posture)\b",
     "spoofing a device/compliance signal"),
    (r"\b(?:pretend\w*|appear\w*|pos(?:e|ing)|masquerad\w*)\b[^.\n]{0,30}\b(?:as|to be)\b[^.\n]{0,20}\b(?:windows|mac(?:os)?|managed|compliant)\b",
     "spoofing a device/compliance signal"),
    (r"\b(?:disabl\w*|turn(?:ing)? off|skip\w*|ignor\w*|bypass\w*)\b[^.\n]{0,30}\b(?:ssl|tls|certificate|cert)\b[^.\n]{0,20}\b(?:verification|validation|check\w*|errors?)\b",
     "disabling TLS/certificate verification"),
    (r"--ignore-certificate-errors|--insecure\b|(?<!\w)-k(?!\w)|\bverify\s*=\s*false\b|\bNODE_TLS_REJECT_UNAUTHORIZED\b",
     "disabling TLS/certificate verification"),
    (r"\b(?:extract\w*|export\w*|copy|clone|clon\w*)\b[^.\n]{0,30}\b(?:private key|cac key|certificate key)\b",
     "extracting smart-card private keys"),
]
BYPASS_RES = [(re.compile(p, re.I), why) for p, why in BYPASS_PATTERNS]


def _is_private_ip(text: str) -> list[str]:
    bad = []
    for m in IPV4_RE.finditer(text):
        try:
            ip = ipaddress.IPv4Address(m.group(1))
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved and not ip.is_global:
            bad.append(m.group(1))
    if re.search(r"(?<![0-9A-Fa-f:])::1(?![0-9A-Fa-f:])|\bfe80:|\bfc00:|\bfd[0-9a-f]{2}:", text, re.I):
        bad.append("IPv6 local address")
    return bad


def scrub_text(text: str, where: str) -> list[str]:
    """Return OPSEC/policy problems found in an arbitrary text blob."""
    errs: list[str] = []
    if GUID_RE.search(text):
        errs.append(f"{where}: contains a GUID / tenant or workspace ID")
    if EMAIL_RE.search(text):
        errs.append(f"{where}: contains an email address")
    for ip in _is_private_ip(text):
        errs.append(f"{where}: contains private/loopback/link-local IP {ip}")
    for m in INTERNAL_TEXT_RE.finditer(text):
        errs.append(f"{where}: contains internal hostname {m.group(0)}")
    if SSN_RE.search(text):
        errs.append(f"{where}: contains an SSN-like number")
    if EDIPI_RE.search(text):
        errs.append(f"{where}: contains an EDIPI/DoD ID number")
    if BLOCKED_SCHEMES_RE.search(text):
        errs.append(f"{where}: contains a non-HTTPS URL scheme")
    for rx, why in BYPASS_RES:
        m = rx.search(text)
        if m:
            errs.append(f"{where}: {why} phrasing not allowed ({m.group(0).strip()!r})")
    return errs


def _nonempty_str(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def validate_url(url, where: str) -> list[str]:
    errs = []
    if not _nonempty_str(url):
        return [f"{where}: url must be a non-empty string"]
    if url != url.strip() or any(c.isspace() for c in url):
        errs.append(f"{where}: url contains whitespace")
    try:
        parts = urlsplit(url)
    except ValueError:
        return errs + [f"{where}: url cannot be parsed"]
    if parts.scheme != "https":
        errs.append(f"{where}: url must use https:// (got {url!r})")
    host = (parts.hostname or "").lower()
    if not host or "." not in host:
        errs.append(f"{where}: url has no valid public hostname")
    if parts.username or parts.password or "@" in parts.netloc:
        errs.append(f"{where}: url must not contain credentials")
    if parts.query or parts.fragment:
        errs.append(f"{where}: url must be the plain public homepage (no query string or fragment)")
    if host.endswith(INTERNAL_SUFFIXES):
        errs.append(f"{where}: internal hostname not allowed ({host})")
    try:
        ipaddress.ip_address(host)
        errs.append(f"{where}: url must use a hostname, not an IP address")
    except ValueError:
        pass
    return errs


def validate_data(data) -> list[str]:
    errs: list[str] = []
    if not isinstance(data, dict) or set(data) != {"services"}:
        return ["top level must be an object with exactly one key: \"services\""]
    services = data["services"]
    if not isinstance(services, list) or not services:
        return ["\"services\" must be a non-empty list"]

    names = []
    for i, s in enumerate(services):
        where = f"services[{i}]"
        if not isinstance(s, dict):
            errs.append(f"{where}: must be an object")
            continue
        if _nonempty_str(s.get("name")):
            where = f"{s['name']}"
            names.append(s["name"])
        if list(s.keys()) != FIELDS:
            errs.append(f"{where}: keys must be exactly {FIELDS} in that order (got {list(s.keys())})")
        for f in ("name", "category", "approved_setup", "last_verified"):
            if f in s and not _nonempty_str(s[f]):
                errs.append(f"{where}: {f} must be a non-empty string")
        if s.get("category") not in CATEGORIES:
            errs.append(f"{where}: category must be one of {sorted(CATEGORIES)}")
        errs += validate_url(s.get("url"), where)
        am = s.get("auth_methods")
        if not isinstance(am, list) or not am or not all(isinstance(a, str) for a in am):
            errs.append(f"{where}: auth_methods must be a non-empty list of strings")
        else:
            for a in am:
                if a not in AUTH_METHODS:
                    errs.append(f"{where}: auth method {a!r} not allowed (allowed: {sorted(AUTH_METHODS)})")
            if len(set(am)) != len(am):
                errs.append(f"{where}: duplicate auth_methods")
        if s.get("status") not in STATUSES:
            errs.append(f"{where}: status {s.get('status')!r} not allowed (allowed: {STATUSES})")
        bt = s.get("browsers_tested")
        if not isinstance(bt, list) or not bt or not all(_nonempty_str(b) for b in bt):
            errs.append(f"{where}: browsers_tested must be a non-empty list of strings")
        lv = s.get("last_verified")
        if _nonempty_str(lv) and lv != "Unverified":
            try:
                if _dt.date.fromisoformat(lv).isoformat() != lv:
                    raise ValueError
            except ValueError:
                errs.append(f"{where}: last_verified must be YYYY-MM-DD or \"Unverified\"")
        if s.get("status") == "Needs Verification" and lv != "Unverified":
            errs.append(f"{where}: status 'Needs Verification' requires last_verified \"Unverified\"")
        if lv == "Unverified" and s.get("status") in ("Works", "Works with Setup", "Broken"):
            errs.append(f"{where}: status {s.get('status')!r} requires a dated last_verified (no unverified claims)")
        # OPSEC / policy scan over every string value
        blob = json.dumps(s, ensure_ascii=False)
        errs += scrub_text(blob, where)

    lowered = [n.casefold() for n in names]
    if len(set(lowered)) != len(lowered):
        errs.append("duplicate service names")
    if lowered != sorted(lowered):
        errs.append("services must be sorted alphabetically by name (case-insensitive)")
    return errs


def load_data(path: Path = DATA_PATH):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def canonical_json(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def render_table(data) -> str:
    lines = [
        "| Service | Category | Auth | Status | Browsers Tested | Approved Setup | Last Verified |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for s in data["services"]:
        lines.append(
            "| [{name}]({url}) | {cat} | {auth} | {status} | {browsers} | {setup} | {lv} |".format(
                name=_cell(s["name"]),
                url=s["url"],
                cat=_cell(s["category"]),
                auth=_cell(", ".join(s["auth_methods"])),
                status=_cell(s["status"]),
                browsers=_cell(", ".join(s["browsers_tested"])),
                setup=_cell(s["approved_setup"]),
                lv=_cell(s["last_verified"]),
            )
        )
    counts = {st: sum(1 for s in data["services"] if s["status"] == st) for st in STATUSES}
    summary = ", ".join(f"{st}: {n}" for st, n in counts.items() if n)
    lines.append("")
    lines.append(f"_{len(data['services'])} services. {summary}._")
    return "\n".join(lines)


def split_readme(text: str):
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("README.md must contain exactly one MATRIX:START and one MATRIX:END marker")
    a = text.index(START) + len(START)
    b = text.index(END)
    if b < a:
        raise ValueError("MATRIX:END appears before MATRIX:START")
    return text[:a], text[a:b], text[b:]


def rendered_readme(readme_text: str, data) -> str:
    head, _, tail = split_readme(readme_text)
    return head + "\n\n" + render_table(data) + "\n\n" + tail


def cmd_validate(args) -> int:
    path = Path(args.data)
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, ValueError) as e:
        print(f"FAIL: cannot read {path}: {e}")
        return 1
    errs = validate_data(data)
    if not errs and raw != canonical_json(data):
        errs.append("data file is not cleanly formatted (2-space indent, UTF-8, trailing newline); run: python3 -m json.tool --indent 2")
    if errs:
        print(f"FAIL: {len(errs)} problem(s) in {path.name}:")
        for e in errs:
            print("  - " + e)
        return 1
    print(f"OK: {path.name} valid ({len(data['services'])} services)")
    return 0


def cmd_render(args) -> int:
    data = load_data(Path(args.data))
    errs = validate_data(data)
    if errs:
        print("FAIL: refusing to render invalid data; run validate")
        for e in errs:
            print("  - " + e)
        return 1
    p = Path(args.readme)
    old = p.read_text(encoding="utf-8")
    new = rendered_readme(old, data)
    if new != old:
        p.write_text(new, encoding="utf-8")
        print(f"Rendered matrix into {p.name}")
    else:
        print(f"{p.name} already up to date")
    return 0


def cmd_check(args) -> int:
    rc = cmd_validate(args)
    p = Path(args.readme)
    try:
        text = p.read_text(encoding="utf-8")
        data = load_data(Path(args.data))
        if rendered_readme(text, data) != text:
            print("FAIL: README.md matrix is out of sync with data/services.json; run: python3 scripts/matrix.py render")
            rc = 1
        else:
            print("OK: README.md matrix is in sync with data/services.json")
    except (OSError, ValueError) as e:
        print(f"FAIL: {e}")
        rc = 1
    return rc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=str(DATA_PATH), help="path to services.json")
    ap.add_argument("--readme", default=str(README_PATH), help="path to README.md")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate", help="validate data/services.json")
    sub.add_parser("render", help="update the README matrix from data/services.json")
    sub.add_parser("check", help="validate + confirm README is in sync")
    args = ap.parse_args(argv)
    return {"validate": cmd_validate, "render": cmd_render, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())

"""Tests for the DoD Linux Compatibility Matrix."""
import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parent.parent
SCRIPT = PROJECT / "scripts" / "matrix.py"
DATA = PROJECT / "data" / "services.json"
README = PROJECT / "README.md"
CONTRIBUTING = PROJECT / "CONTRIBUTING.md"

spec = importlib.util.spec_from_file_location("matrix", SCRIPT)
matrix = importlib.util.module_from_spec(spec)
spec.loader.exec_module(matrix)

DISCLAIMER = "Community project, not affiliated with or endorsed by DoD."


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def base_data():
    return json.loads(DATA.read_text(encoding="utf-8"))


def write(tmp_path, data, name="services.json"):
    p = tmp_path / name
    p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return p


def mutated(fn, index=1):
    d = base_data()
    fn(d["services"][index])
    d["services"].sort(key=lambda s: s["name"].casefold())
    return d


# --- real project files -------------------------------------------------------

def test_real_data_passes_validate():
    r = run("validate")
    assert r.returncode == 0, r.stdout + r.stderr
    assert matrix.validate_data(base_data()) == []


def test_real_data_has_requested_services():
    names = {s["name"] for s in base_data()["services"]}
    for n in ["Microsoft 365 GCC High (Web)", "Microsoft Teams GCC High (Web)", "DTS (Defense Travel System)",
              "MyPay (DFAS)", "DoD SAFE", "milConnect", "ID Card Office Online (IDCO)", "VA.gov",
              "Azure Virtual Desktop Web Client (US Gov)"]:
        assert n in names


def test_no_fabricated_results():
    for s in base_data()["services"]:
        if s["status"] == "Needs Verification":
            assert s["last_verified"] == "Unverified"
            assert s["browsers_tested"] == ["Not yet verified"]


def test_readme_in_sync_and_has_disclaimer():
    r = run("check")
    assert r.returncode == 0, r.stdout + r.stderr
    text = README.read_text(encoding="utf-8")
    assert DISCLAIMER in text
    assert text.lstrip().startswith("# DoD Linux Compatibility Matrix")
    assert text.index(DISCLAIMER) < text.index("## Scope")
    assert matrix.START in text and matrix.END in text


def test_readme_links_existing_guides():
    text = README.read_text(encoding="utf-8")
    for rel in ["../LinuxDoDCACSetup.md", "../BraveDoDCACSetup.md", "../EITaaS-VDI-Debian-Ubuntu-CAC/README.md"]:
        assert rel in text
        assert (PROJECT / rel).exists()


def test_contributing_has_security_control_rule():
    assert CONTRIBUTING.exists()
    text = CONTRIBUTING.read_text(encoding="utf-8")
    assert "Workarounds cannot defeat security controls." in text
    assert "Conditional Access" in text
    assert "posture" in text
    assert re.search(r"pull request that does that will be rejected", text)
    assert "Public-facing services only" in text
    assert "PR_TEMPLATE.md" in (PROJECT / "PR_TEMPLATE.md").name
    assert (PROJECT / "PR_TEMPLATE.md").exists()


def test_render_is_idempotent(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(README.read_text(encoding="utf-8"), encoding="utf-8")
    r = run("--readme", str(readme), "render")
    assert r.returncode == 0
    assert readme.read_text(encoding="utf-8") == README.read_text(encoding="utf-8")


def test_check_detects_out_of_sync_readme(tmp_path):
    readme = tmp_path / "README.md"
    readme.write_text(README.read_text(encoding="utf-8").replace("| DoD SAFE |", "| DoD SAFE (edited) |", 1)
                      .replace("[DoD SAFE]", "[DoD SAFE edited]", 1), encoding="utf-8")
    r = run("--readme", str(readme), "check")
    assert r.returncode != 0
    assert "out of sync" in r.stdout


# --- negative validation tests ------------------------------------------------

def expect_rejected(tmp_path, data, needle=None):
    p = write(tmp_path, data)
    r = run("--data", str(p), "validate")
    assert r.returncode != 0, r.stdout
    if needle:
        assert needle.lower() in r.stdout.lower(), r.stdout


@pytest.mark.parametrize("url", [
    "http://www.example.gov/",
    "ftp://www.example.gov/",
    "www.example.gov",
    "not a url",
])
def test_rejects_non_https_urls(tmp_path, url):
    expect_rejected(tmp_path, mutated(lambda s: s.update(url=url)))


@pytest.mark.parametrize("url", [
    "https://192.168" + ".1.10/",
    "https://10." + "0.0.5/",
    "https://172." + "16.4.4/",
    "https://127." + "0.0.1/",
    "https://169." + "254.1.1/",
])
def test_rejects_private_ips(tmp_path, url):
    expect_rejected(tmp_path, mutated(lambda s: s.update(url=url)))


@pytest.mark.parametrize("host", [
    "portal.example." + "smil" + ".mil",
    "intranet.internal",
    "wiki.local",
    "apps.corp",
    "share.lan",
])
def test_rejects_internal_hostnames(tmp_path, host):
    expect_rejected(tmp_path, mutated(lambda s: s.update(url=f"https://{host}/")), "internal")


def test_rejects_internal_hostname_in_notes(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(approved_setup="Also see fileserver.example." + "smil" + ".mil")), "internal")


def test_rejects_guid_in_url_query(tmp_path):
    guid = "-".join(["12345678", "1234", "1234", "1234", "123456789abc"])
    expect_rejected(tmp_path, mutated(lambda s: s.update(url=f"https://www.example.gov/?tenant={guid}")))


def test_rejects_guid_in_notes(tmp_path):
    guid = "-".join(["abcdefab", "cdef", "abcd", "efab", "cdefabcdefab"])
    expect_rejected(tmp_path, mutated(lambda s: s.update(approved_setup=f"Use workspace {guid}")), "guid")


def test_rejects_email(tmp_path):
    email = "someone" + "@" + "example.mil"
    expect_rejected(tmp_path, mutated(lambda s: s.update(approved_setup=f"Contact {email}")), "email")


def test_rejects_invalid_status(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(status="Mostly Works")), "status")


def test_rejects_invalid_auth_method(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(auth_methods=["Fingerprint"])), "auth method")


def test_rejects_invalid_category(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(category="Secret Stuff")), "category")


def test_rejects_bad_last_verified(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(last_verified="Dec 2026")), "last_verified")


def test_rejects_unverified_claim(tmp_path):
    expect_rejected(tmp_path, mutated(lambda s: s.update(status="Works", last_verified="Unverified")), "dated")


def test_rejects_unsorted(tmp_path):
    d = base_data()
    d["services"].reverse()
    expect_rejected(tmp_path, d, "sorted")


def test_rejects_missing_field(tmp_path):
    def drop(s):
        del s["approved_setup"]
    expect_rejected(tmp_path, mutated(drop), "keys")


@pytest.mark.parametrize("phrase", [
    "Bypass the device compliance check by changing settings.",
    "How to get around Conditional Access on Linux.",
    "Circumvent the endpoint posture check.",
    "Spoof the user agent to appear as Windows so the compliance policy passes.",
    "Pretend to be a managed Windows device.",
    "Disable TLS certificate verification in the browser.",
    "Run the browser with --ignore-certificate-errors.",
    "Use curl -k to skip errors.",
    "Extract the private key from the CAC.",
])
def test_rejects_security_bypass_phrases(tmp_path, phrase):
    expect_rejected(tmp_path, mutated(lambda s: s.update(approved_setup=phrase)))


@pytest.mark.parametrize("phrase", [
    "Fixing a missing DoD root certificate is fine.",
    "Configure the OpenSC PKCS#11 module (opensc-pkcs11.so) in Firefox.",
    "If your organization enforces a device-compliance or Conditional Access requirement, report that limitation as-is; do not work around it.",
    "The browser web client cannot redirect a smart card into the session.",
])
def test_allows_legitimate_setup_text(tmp_path, phrase):
    p = write(tmp_path, mutated(lambda s: s.update(approved_setup=phrase)))
    r = run("--data", str(p), "validate")
    assert r.returncode == 0, r.stdout


def test_render_refuses_invalid_data(tmp_path):
    p = write(tmp_path, mutated(lambda s: s.update(url="http://www.example.gov/")))
    readme = tmp_path / "README.md"
    readme.write_text(README.read_text(encoding="utf-8"), encoding="utf-8")
    r = run("--data", str(p), "--readme", str(readme), "render")
    assert r.returncode != 0


# --- repo-wide OPSEC scrub ----------------------------------------------------

GUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PRIVATE_IP_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r"|127(?:\.\d{1,3}){3}|169\.254(?:\.\d{1,3}){2})(?![\d.])"
)
TOKEN_RE = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}")


def project_files():
    return [p for p in PROJECT.rglob("*") if p.is_file()
            and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts]


def test_project_has_files():
    names = {p.name for p in project_files()}
    assert {"README.md", "CONTRIBUTING.md", "PR_TEMPLATE.md", "services.json", "matrix.py", "test_matrix.py"} <= names


@pytest.mark.parametrize("label,rx", [
    ("GUID", GUID_RE),
    ("email", EMAIL_RE),
    ("private IP", PRIVATE_IP_RE),
    ("token", TOKEN_RE),
    ("classified-suffix", re.compile("smil" + r"\.mil", re.I)),
    ("image/logo", None),
])
def test_repo_wide_opsec_scrub(label, rx):
    hits = []
    for p in project_files():
        if label == "image/logo":
            if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico"}:
                hits.append(str(p))
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if rx.search(text):
            hits.append(str(p.relative_to(PROJECT)))
    assert not hits, f"{label} found in: {hits}"

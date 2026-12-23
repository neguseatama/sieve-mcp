"""The install order: the wheel installed into a fresh environment
answers with the engines the tools call, whatever order the engines
arrive in - the Word masking route rides the bundled Redact engine,
the external-table match rides the bundled Crowd engine, and the
floored engines alone run the whole flow."""

import json
import subprocess
import sys
import venv
from pathlib import Path

from test_package import _build_wheel

# the floors the server declares (the same four the pyproject carries)
FLOORS = ("sieve-tray==2.37.0", "sieve-notes==0.27.0",
          "sieve-referee==1.7.0", "sieve-probe==0.6.0")


def _pip(venv_path: Path, *args: str) -> None:
    py = venv_path / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv_path / "bin" / "python"
    subprocess.run([str(py), "-m", "pip", "install", "--quiet",
                    "--no-input", *args],
                   capture_output=True, check=True, timeout=1200)


def _run_code(venv_path: Path, code: str) -> str:
    py = venv_path / "Scripts" / "python.exe" if sys.platform == "win32" \
        else venv_path / "bin" / "python"
    proc = subprocess.run([str(py), "-c", code], capture_output=True,
                          check=True, timeout=600)
    return proc.stdout.decode("utf-8").strip()


CHECK_CODE = """
import json

import sieve_crowd
import sieve_crowd.link
import sieve_notes
import sieve_referee
import sieve_redact
import sieve_tray

docx_keys = getattr(sieve_redact, "DOCX_RECEIPT_KEYS", ())
print(json.dumps({
    "redact_version": sieve_redact.VERSION,
    "docx_route": "removed_comments" in docx_keys and
                  "emptied_properties" in docx_keys and
                  hasattr(sieve_redact, "DEFAULT_EXT_LIST") and
                  ".docx" in sieve_redact.DEFAULT_EXT_LIST,
    "crowd_link": hasattr(sieve_crowd.link, "link_table"),
    "crowd_version": sieve_crowd.__version__,
    "notes_version": sieve_notes.__version__,
    "referee_version": sieve_referee.__version__,
    "tray_version": sieve_tray.__version__,
}))
"""


def _check_engines(venv_path: Path) -> dict:
    answer = json.loads(_run_code(venv_path, CHECK_CODE))
    assert answer["docx_route"] is True, answer
    assert answer["crowd_link"] is True, answer
    assert answer["redact_version"] == "0.14.0", answer
    assert answer["crowd_version"] == "0.11.0", answer
    assert answer["notes_version"] >= "0.27.0", answer
    assert answer["referee_version"] == "1.7.0", answer
    assert answer["tray_version"] >= "2.37.0", answer
    return answer


def test_the_wheel_install_carries_the_new_engines(tmp_path):
    wheel = _build_wheel(tmp_path)
    venv_path = tmp_path / "venv-order-a"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    # one install: the resolver picks the newest engines the floors allow
    _pip(venv_path, str(wheel))
    _check_engines(venv_path)
    # the wheel's own constraint: the tray floor the tools ride
    answer = _run_code(venv_path,
                       "import json, importlib.metadata as m;"
                       "print(json.dumps({p: m.version(p) for p in"
                       " ('sieve-tray', 'sieve-notes', 'sieve-referee',"
                       "  'sieve-probe')}))")
    versions = json.loads(answer)
    assert versions["sieve-tray"] >= "2.37.0"
    assert versions["sieve-notes"] >= "0.27.0"
    assert versions["sieve-referee"] >= "1.7.0"


def test_the_floored_engines_in_swapped_order_run_the_flow(tmp_path):
    wheel = _build_wheel(tmp_path)
    venv_path = tmp_path / "venv-order-b"
    venv.create(str(venv_path), with_pip=True)
    _pip(venv_path, "pip", "--upgrade")
    # the tray first, then the standalone engines at their floors, the
    # wheel last without its dependencies: the order the bundled copies
    # could lose in
    _pip(venv_path, FLOORS[0])
    _pip(venv_path, FLOORS[3], FLOORS[2], FLOORS[1])
    _pip(venv_path, "--no-deps", str(wheel))
    _check_engines(venv_path)
    # the floored engines alone run the whole flow
    proc = subprocess.run(
        [str(venv_path / ("Scripts/python.exe" if sys.platform == "win32"
                          else "bin/python")),
         "-m", "sieve_mcp_server", "--self-check"],
        capture_output=True, timeout=1200)
    assert proc.returncode == 0, (
        proc.stdout.decode("utf-8", "replace")[-2000:]
        + proc.stderr.decode("utf-8", "replace")[-2000:])

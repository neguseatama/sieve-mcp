"""The numbered names over the two 0.4.0 tools: the vault observation
numbers its findings and stays write-free (no mapping table anywhere),
the readable export numbers its handoff files and keeps the mapping
under the run's ``local/`` folder only."""

import json

import pytest

from helpers import build_vault_fixture, tree_files


@pytest.fixture
def vault_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_vault_fixture(root)
    return root


def numbered_layer(root_dir, out_dir):
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    return ToolLayer(Spaces([str(root_dir)], str(out_dir),
                            numbered_names=True))


def test_mct31_the_observation_numbers_its_findings_and_writes_nothing(
        vault_dir, out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    before_out = tree_files(out_dir)
    reply = layer.call("observe_vault",
                       {"path": "va2", "aliases": True,
                        "checks": ["attachments", "duplicates"]})
    raw = json.dumps(reply, ensure_ascii=False)
    for original in ("index.md", "plan.md", "dup1.md", "dup2.md",
                     "figures/u.png"):
        assert original not in raw, original
    notes = {f.get("note") for f in reply["findings"]}
    assert all(isinstance(n, str) and n.isdigit() and len(n) == 4
               for n in notes), notes
    dup = next(f for f in reply["findings"]
               if f.get("kind") == "duplicate_note_content")
    assert dup["paths"] == ["0001", "0002"]
    # the observation stays write-free: no mapping table anywhere
    assert tree_files(out_dir) == before_out
    assert not list(out_dir.rglob("names.json"))


def test_mct31_the_export_numbers_its_files_and_keeps_the_mapping(
        vault_dir, out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    before_vault = tree_files(vault_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "html"})
    raw = json.dumps(reply, ensure_ascii=False)
    for original in ("dup1", "dup2", "plan", "index", "sitemap", "ideas"):
        assert original not in raw, original
    names = [f["name"] for f in reply["files"]]
    assert names == ["0001.html", "0002.html", "0003.html", "0004.html",
                     "0005.html"]
    run = reply["output_dir"]
    handoff = out_dir / run / "handoff"
    assert not (handoff / "names.json").exists()
    mapping = out_dir / run / "local" / "names.json"
    assert mapping.is_file()
    doc = json.loads(mapping.read_text(encoding="utf-8"))
    assert doc["tool"] == "export_notes"
    assert doc["names"] == {
        "0001.html": "dup1.html", "0002.html": "dup2.html",
        "0003.html": "ideas/plan.html", "0004.html": "index.html",
        "0005.html": "sitemap.html",
    }
    # the manifest's paths ride the numbered forms too
    assert [row["path"] for row in reply["manifest"]] == names
    # the numbered html reads back through read_handoff
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/0004.html" % run})
    assert read["ok"] is True
    assert tree_files(vault_dir) == before_vault


def test_mct31_the_single_note_export_numbers_its_file(vault_dir,
                                                       out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    reply = layer.call("export_notes",
                       {"path": "va2/ideas/plan.md", "format": "html"})
    raw = json.dumps(reply, ensure_ascii=False)
    assert "plan" not in raw
    assert [f["name"] for f in reply["files"]] == ["0001.html"]
    run = reply["output_dir"]
    doc = json.loads((out_dir / run / "local" / "names.json")
                     .read_text(encoding="utf-8"))
    assert doc["names"] == {"0001.html": "plan.html"}


def test_mct31_the_epub_keeps_its_fixed_name(vault_dir, out_dir):
    layer = numbered_layer(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "epub"})
    assert [f["name"] for f in reply["files"]] == ["notes.epub"]
    assert reply["path"] == "notes.epub"
    run = reply["output_dir"]
    doc = json.loads((out_dir / run / "local" / "names.json")
                     .read_text(encoding="utf-8"))
    # nothing carried an original name: the mapping stays empty
    assert doc["names"] == {}

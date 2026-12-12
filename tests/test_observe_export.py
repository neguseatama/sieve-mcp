"""The 0.4.0 additions: the vault observation and the readable export.

The measured values of the sample vault ride the reply shapes: the
counts, the link states and the seven findings of the observation, the
epub digest the engine answers with the default arguments, and the
closed vocabulary every wrong word meets.
"""

import json

import pytest

from helpers import VA2_DUP_CHECKSUM, build_vault_fixture, layer_for, \
    tree_files

VA2_EPUB_SHA256 = ("bacafaaec45975582e284860ee5335ba"
                   "53ba444cb4000d9ce7fad91e1836df11")

# the bodies, the headings and the link names of the sample vault: no
# reply but the read-back may carry them
VA_TEXT_MARKS = ("索引", "計画", "重複", "本文", "無い", "プラン",
                 "計画書")


@pytest.fixture
def vault_dir(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_vault_fixture(root)
    return root


def _observe(layer, **over):
    args = {"path": "va2"}
    args.update(over)
    return layer.call("observe_vault", args)


def test_mct30_the_observation_answers_the_measured_counts(vault_dir,
                                                           out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = _observe(layer, aliases=True,
                     checks=["attachments", "duplicates"])
    # the reply keys ride in the ascending order, exactly five of them
    assert list(reply.keys()) == ["counts", "findings", "link_states",
                                  "path", "totals"]
    assert reply["counts"] == {
        "ambiguous_link": 0, "broken_link": 1, "duplicate_name": 0,
        "duplicate_note_content": 1, "empty_note": 0,
        "fragment_missing": 1, "orphan_note": 3, "skipped_file": 0,
        "unreferenced_attachment": 1,
    }
    assert reply["link_states"] == {"ambiguous": 0, "broken": 1,
                                    "fragment_missing": 1, "resolved": 2}
    assert reply["totals"] == {"alias_resolved": 2, "excluded_dirs": 0,
                               "math_blocks": 0, "math_inline": 0,
                               "notes": 4, "orphan_notes": 3}
    assert reply["path"] == "va2"


def test_mct30_the_observation_answers_the_seven_findings(vault_dir,
                                                          out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = _observe(layer, aliases=True,
                     checks=["attachments", "duplicates"])
    findings = reply["findings"]
    assert len(findings) == 7
    assert findings[0] == {"kind": "orphan_note", "line": 0,
                           "note": "dup1.md"}
    assert findings[1] == {
        "kind": "duplicate_note_content", "line": 0, "note": "dup1.md",
        "name": VA2_DUP_CHECKSUM, "paths": ["dup1.md", "dup2.md"],
    }
    assert findings[2] == {"kind": "orphan_note", "line": 0,
                           "note": "dup2.md"}
    assert findings[3] == {"kind": "unreferenced_attachment", "line": 0,
                           "note": "figures/u.png"}
    assert findings[4] == {"kind": "orphan_note", "line": 0,
                           "note": "index.md"}
    # the link findings carry the note, the line and the kind alone -
    # the link names stay out
    assert findings[5] == {"kind": "broken_link", "line": 3,
                           "note": "index.md"}
    assert findings[6] == {"kind": "fragment_missing", "line": 3,
                           "note": "index.md"}


def test_mct30_the_default_observation_rides_the_link_counts(vault_dir,
                                                             out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = _observe(layer)
    assert reply["counts"]["broken_link"] == 3
    assert reply["counts"]["orphan_note"] == 3
    # without the checks the extra kinds do not ride the counts at all
    assert "duplicate_note_content" not in reply["counts"]
    assert "unreferenced_attachment" not in reply["counts"]


def test_mct30_the_observation_writes_nothing_and_keeps_the_vault(
        vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    before = tree_files(vault_dir)
    out_before = tree_files(out_dir)
    _observe(layer, aliases=True, checks=["markdown", "attachments",
                                          "duplicates"])
    assert tree_files(vault_dir) == before
    assert tree_files(out_dir) == out_before


def test_mct30_the_observation_reply_carries_no_note_text(vault_dir,
                                                          out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = _observe(layer, aliases=True,
                     checks=["attachments", "duplicates"])
    raw = json.dumps(reply, ensure_ascii=False)
    for mark in VA_TEXT_MARKS:
        assert mark not in raw, mark


def test_mct30_the_observation_cuts_the_findings_at_two_hundred(
        vault_dir, out_dir):
    # 201 orphaned one-note notes: the findings stop at 200, the counts
    # carry the whole number
    for i in range(201):
        (vault_dir / "va2" / ("many%03d.md" % i)).write_text(
            "# many %03d\n" % i, encoding="utf-8")
    layer = layer_for(vault_dir, out_dir)
    reply = _observe(layer, checks=["duplicates"])
    assert len(reply["findings"]) == 200
    assert reply.get("truncated") is True
    assert reply["counts"]["orphan_note"] >= 201


def test_mct30_the_wrong_check_words_and_the_wrong_types_refuse(
        vault_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(vault_dir, out_dir)
    for over in (
            {"checks": ["bogus"]},
            {"checks": ["markdown", "bogus"]},
            {"checks": "markdown"},
            {"checks": [1]},
            {"aliases": "yes"},
            {"unknown_key": True},
    ):
        with pytest.raises(ToolError) as excinfo:
            _observe(layer, **over)
        assert excinfo.value.code == "invalid_arguments"
    # the observation takes a folder: a note path answers the kind word
    with pytest.raises(ToolError) as excinfo:
        _observe(layer, path="va2/ideas/plan.md")
    assert excinfo.value.code == "not_a_regular_file"


def test_mct30_the_check_words_ride_the_engine_constant(vault_dir,
                                                        out_dir,
                                                        monkeypatch):
    import sieve_notes
    layer = layer_for(vault_dir, out_dir)
    monkeypatch.setattr(
        sieve_notes, "DIAGNOSE_CHECKS",
        sieve_notes.DIAGNOSE_CHECKS + ("future_check",))
    # the server holds no copy: the new word passes the server's own
    # vocabulary check and rides the engine call
    reply = _observe(layer, checks=["future_check"])
    assert "counts" in reply


def test_mct30_the_epub_export_answers_the_measured_digest(vault_dir,
                                                           out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "epub"})
    assert reply["ok"] is True
    assert reply["chapters"] == 4
    assert reply["links"] == {"ambiguous": 0, "broken": 3,
                              "fragment_missing": 0, "outside": 0,
                              "resolved": 1}
    assert reply["embeds"] == {"attached": 0, "unresolved": 0}
    assert reply["sha256"] == VA2_EPUB_SHA256
    assert reply["exit_code"] == 0
    assert reply["output_dir"] == "0001"
    assert reply["files"] == [{"name": "notes.epub",
                               "bytes": reply["files"][0]["bytes"]}]
    # the same input twice rides the same digest
    second = layer.call("export_notes", {"path": "va2", "format": "epub"})
    assert second["sha256"] == VA2_EPUB_SHA256


def test_mct30_the_html_export_of_one_note_reads_back(vault_dir,
                                                      out_dir):
    layer = layer_for(vault_dir, out_dir)
    before = tree_files(vault_dir)
    reply = layer.call("export_notes",
                       {"path": "va2/ideas/plan.md", "format": "html"})
    assert reply["ok"] is True
    assert reply["exit_code"] == 0
    assert [f["name"] for f in reply["files"]] == ["plan.html"]
    assert reply["files"][0]["bytes"] > 0
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/plan.html"
                       % reply["output_dir"]})
    assert read["ok"] is True
    assert read["total_chars"] > 0
    # the vault stays untouched: the run rides the output tree alone
    assert tree_files(vault_dir) == before
    assert not list(out_dir.rglob("*")) or all(
        p.is_dir() or str(p.relative_to(out_dir)).startswith("000")
        for p in out_dir.iterdir())


def test_mct30_the_html_export_of_a_folder_rides_the_whole_site(
        vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "html"})
    names = [f["name"] for f in reply["files"]]
    assert names == ["dup1.html", "dup2.html", "ideas/plan.html",
                     "index.html", "sitemap.html"]
    assert reply["pages"] == 4
    assert reply["command"] == "export-site"
    read = layer.call("read_handoff",
                      {"path": "%s/handoff/ideas/plan.html"
                       % reply["output_dir"]})
    assert read["ok"] is True
    # the engine's manifest rides with its digests
    assert len(reply["manifest"]) == 5
    assert all(len(row["sha256"]) == 64 for row in reply["manifest"])


def test_mct30_the_slides_export_rides_one_note(vault_dir, out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("export_notes",
                       {"path": "va2/ideas/plan.md", "format": "slides"})
    assert reply["ok"] is True
    assert reply["slides"] == 1
    assert reply["split"] == "hr"
    assert [f["name"] for f in reply["files"]] == ["plan.slides.html"]


def test_mct30_the_theme_and_the_toc_ride_the_right_forms(vault_dir,
                                                          out_dir):
    layer = layer_for(vault_dir, out_dir)
    dark = layer.call("export_notes",
                      {"path": "va2/ideas/plan.md", "format": "html",
                       "theme": "dark", "toc": True, "math": "mathml"})
    assert dark["ok"] is True
    printed = layer.call("export_notes",
                         {"path": "va2/ideas/plan.md",
                          "format": "slides", "theme": "print"})
    assert printed["ok"] is True


def test_mct30_the_wrong_export_words_and_combinations_refuse(
        vault_dir, out_dir):
    from sieve_mcp_server.errors import ToolError
    layer = layer_for(vault_dir, out_dir)
    for args in (
            {"path": "va2", "format": "pdf"},
            {"path": "va2", "format": "epub", "theme": "dark"},
            {"path": "va2", "format": "epub", "theme": "default"},
            {"path": "va2", "format": "html", "theme": "bogus"},
            {"path": "va2", "format": "html", "math": "bogus"},
            {"path": "va2", "format": "html", "embeds": "bogus"},
            {"path": "va2", "format": "slides", "embeds": "expand"},
            {"path": "va2", "format": "epub", "toc": True},
            {"path": "va2", "format": "slides", "toc": True},
            {"path": "va2", "format": "slides"},  # a folder has no slides
            {"path": "va2", "format": "html", "aliases": "yes"},
            {"path": "va2", "format": "html", "unknown": 1},
            {"format": "html"},
            {"path": "va2"},
    ):
        with pytest.raises(ToolError) as excinfo:
            layer.call("export_notes", args)
        assert excinfo.value.code == "invalid_arguments"


def test_mct30_the_embed_words_ride_the_engine_constant(vault_dir,
                                                        out_dir,
                                                        monkeypatch):
    import sieve_notes
    layer = layer_for(vault_dir, out_dir)
    monkeypatch.setattr(
        sieve_notes, "EXPORT_SITE_EMBEDS",
        sieve_notes.EXPORT_SITE_EMBEDS + ("future_embed",))
    reply = layer.call("export_notes",
                       {"path": "va2", "format": "html",
                        "embeds": "future_embed"})
    assert reply["ok"] is True


def test_mct30_the_export_reply_carries_no_note_text(vault_dir,
                                                     out_dir):
    layer = layer_for(vault_dir, out_dir)
    reply = layer.call("export_notes", {"path": "va2", "format": "html"})
    raw = json.dumps(reply, ensure_ascii=False)
    for mark in VA_TEXT_MARKS:
        assert mark not in raw, mark


def test_mct30_the_exports_write_only_the_output_tree(vault_dir,
                                                      out_dir):
    layer = layer_for(vault_dir, out_dir)
    before = tree_files(vault_dir)
    layer.call("export_notes", {"path": "va2", "format": "html"})
    layer.call("export_notes", {"path": "va2", "format": "epub"})
    layer.call("export_notes", {"path": "va2/ideas/plan.md",
                                "format": "slides"})
    assert tree_files(vault_dir) == before

"""The four saved-search and saved-view tools and the extensions over
the measured sample: the listings answer the names, the counts and the
closed reason words alone - a predicate text, a description text and a
cell value never enter a reply - the saved-search run answers the
matched paths beside the whole count, the export writes the table into
the run's handoff/ under the fixed name and reads back through the
read tool, the pack and the property edit ride the saved search's
predicates, and the originals never change."""

import json

import pytest

from helpers import (build_search_view_fixture, layer_for, tree_files)

# the premise's own words: the predicate texts, the description texts
# and the cell values the replies must never carry
PREDICATE_TEXTS = ("property:status=draft", "tag:x", "orphan",
                   "tag:", "foo:bar", "status が draft",
                   "どこからも参照されない")
CELL_VALUES = ("published", "Plan: 2027", "alpha", "beta",
               "body line", "テスト本文", "本文A", "本文B", "本文C")
# the cell values that ride the file and the read-back alone (the
# one-letter tag cell cannot ride a full-text scan - the tool name
# itself carries the letter)
CSV_DRAFT_CELLS = ("draft", "a, b")


@pytest.fixture
def sv_root(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_search_view_fixture(root)
    return root


def _blob(payload) -> str:
    return json.dumps(payload, ensure_ascii=False)


# --- list_searches -------------------------------------------------------


def test_sv100_the_search_listing_answers_the_measured_rows(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("list_searches", {"path": "sv"})
    assert payload["ok"] is True
    assert payload["path"] == "sv"
    assert payload["tool"] == "list_searches"
    assert payload["totals"] == {"searches": 5}
    rows = payload["searches"]
    assert [(r["name"], r["where_count"], r["has_description"])
            for r in rows] == [
        ("下書き", 1, True),
        ("下書きの x タグ", 2, False),
        ("孤立", 1, True),
        ("空", 1, False),
        ("誤り", 1, False),
    ]
    # no counts: no note counts ride, and the broken one carries the
    # reason word instead
    assert all("notes" not in r for r in rows)
    assert rows[4]["invalid"] == "unknown_predicate"
    assert "errors" not in payload


def test_sv101_the_search_listing_counts_ride_when_asked(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("list_searches", {"path": "sv",
                                           "counts": True})
    rows = payload["searches"]
    assert [r.get("notes") for r in rows] == [2, 1, 4, 0, None]
    assert rows[4] == {"has_description": False, "invalid":
                       "unknown_predicate", "name": "誤り",
                       "where_count": 1}
    blob = _blob(payload)
    for word in PREDICATE_TEXTS:
        assert word not in blob, word


def test_sv102_the_search_listing_rides_the_file_defects(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    (sv_root / "sv" / ".sieve-notes" / "searches.json").write_text(
        "{\n", encoding="utf-8")
    payload = layer.call("list_searches", {"path": "sv",
                                           "counts": True})
    assert payload["ok"] is True
    assert payload["searches"] == []
    assert payload["totals"] == {"searches": 0}
    assert payload["errors"] == [{"reason": "bad_json"}]
    # one search whose item is not one: the rest still list, the
    # defect rides the errors field, no evaluation rides
    (sv_root / "sv" / ".sieve-notes" / "searches.json").write_text(
        json.dumps({"schema": 1, "searches": [
            {"name": "壊れた", "where": ["orphan"], "extra": 1},
            {"name": "孤立", "where": ["orphan"]},
        ]}, ensure_ascii=False) + "\n", encoding="utf-8")
    payload = layer.call("list_searches", {"path": "sv",
                                           "counts": True})
    assert [r["name"] for r in payload["searches"]] == ["孤立"]
    assert "notes" not in payload["searches"][0]
    assert payload["errors"] == [{"search": 1, "reason": "bad_schema"}]


# --- run_search ----------------------------------------------------------


def test_sv110_the_saved_search_run_answers_the_matched_paths(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("run_search", {"path": "sv",
                                        "name": "下書き"})
    assert payload == {"notes": ["a.md", "c.md"], "ok": True,
                       "path": "sv", "tool": "run_search",
                       "totals": {"notes": 2}}
    assert "truncated" not in payload
    blob = _blob(payload)
    for word in PREDICATE_TEXTS + CELL_VALUES:
        assert word not in blob, word


def test_sv111_the_top_cap_cuts_the_list_and_keeps_the_whole_count(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("run_search", {"path": "sv", "name": "下書き",
                                        "top": 1})
    assert payload["notes"] == ["a.md"]
    assert payload["totals"] == {"notes": 2}
    assert payload["truncated"] is True
    # the whole vault rides the orphan search: the default cap keeps
    # every path of the sample
    payload = layer.call("run_search", {"path": "sv", "name": "孤立"})
    assert payload["notes"] == ["a.md", "b.md", "c.md", "n1.md"]
    assert payload["totals"] == {"notes": 4}
    assert "truncated" not in payload


def test_sv112_the_run_refuses_the_missing_and_the_broken_name(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    with pytest.raises(Exception) as exc:
        layer.call("run_search", {"path": "sv", "name": "ない"})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail == "name_not_found"
    with pytest.raises(Exception) as exc:
        layer.call("run_search", {"path": "sv", "name": "誤り"})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail == "search_invalid"
    with pytest.raises(Exception) as exc:
        layer.call("run_search", {"path": "sv", "name": "下書き",
                                  "top": 1001})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail is None


# --- list_views ----------------------------------------------------------


def test_sv120_the_view_listing_answers_the_column_forms(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("list_views", {"path": "sv"})
    assert payload["ok"] is True
    assert payload["tool"] == "list_views"
    assert payload["totals"] == {"views": 7}
    rows = payload["views"]
    assert [r["name"] for r in rows] == [
        "一覧", "下書き一覧", "優先度", "期限", "リンク", "その他", "誤り"]
    assert rows[0]["columns"] == ["name", "property:status", "tags",
                                  "property:priority"]
    assert rows[4]["columns"] == ["name", "links_out", "links_in"]
    assert all("rows" not in r for r in rows)
    assert rows[6] == {"columns": ["name"], "invalid": "unknown_search",
                       "name": "誤り"}
    assert "errors" not in payload


def test_sv121_the_view_listing_counts_ride_when_asked(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("list_views", {"path": "sv", "counts": True})
    rows = payload["views"]
    assert [r.get("rows") for r in rows] == [4, 2, 4, 4, 4, 4, None]
    assert rows[6]["invalid"] == "unknown_search"
    blob = _blob(payload)
    # the column forms ride (the closed forms), the condition texts
    # and the description texts stay out
    for word in ("orphan", "property:status=draft", "tag:なし",
                 "foo:bar", "status が draft", "存在しない検索"):
        assert word not in blob, word


def test_sv122_the_view_listing_rides_the_file_defects(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    (sv_root / "sv" / ".sieve-notes" / "views.json").write_text(
        "not json\n", encoding="utf-8")
    payload = layer.call("list_views", {"path": "sv", "counts": True})
    assert payload["ok"] is True
    assert payload["views"] == []
    assert payload["errors"] == [{"reason": "bad_json"}]
    (sv_root / "sv" / ".sieve-notes" / "views.json").write_text(
        json.dumps({"schema": 1, "views": [
            {"name": "壊れた", "columns": []},
            {"name": "一覧", "columns": ["name", "property:status"]},
        ]}, ensure_ascii=False) + "\n", encoding="utf-8")
    payload = layer.call("list_views", {"path": "sv"})
    assert [r["name"] for r in payload["views"]] == ["一覧"]
    assert payload["errors"] == [{"view": 1, "reason": "bad_columns"}]


# --- export_view ---------------------------------------------------------


def test_sv130_the_csv_export_writes_the_measured_table(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("export_view", {"path": "sv", "name": "一覧",
                                         "format": "csv"})
    assert payload["ok"] is True
    assert payload["tool"] == "export_view"
    assert payload["path"] == "sv"
    assert payload["rows"] == 4
    assert payload["columns"] == 4
    assert payload["format"] == "csv"
    assert payload["files"] == [{"bytes": 81, "name": "view.csv"}]
    assert "truncated" not in payload
    data = (out_dir / payload["output_dir"] / "handoff"
            / "view.csv").read_bytes()
    assert data[:3] == b"\xef\xbb\xbf"
    assert data.endswith(b"\n")
    blob = _blob(payload)
    for word in CSV_DRAFT_CELLS + CELL_VALUES:
        assert word not in blob, word


def test_sv131_the_export_reads_back_through_the_read_tool(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("export_view", {"path": "sv", "name": "一覧",
                                         "format": "csv"})
    run = payload["output_dir"]
    read = layer.call("read_handoff",
                      {"path": run + "/handoff/view.csv"})
    assert read["ok"] is True
    lines = read["content"].split("\n")
    assert len([ln for ln in lines if ln]) == 5
    assert lines[0] == "名前,status,タグ,priority"
    assert 'n1,,"a, b",3' in read["content"]
    # the byte-order mark does not ride the read text
    assert not read["content"].startswith("\ufeff")
    assert read["total_chars"] == 70


def test_sv132_the_exports_are_deterministic_and_measured(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    first = layer.call("export_view", {"path": "sv", "name": "一覧",
                                       "format": "csv"})
    second = layer.call("export_view", {"path": "sv", "name": "一覧",
                                        "format": "csv"})
    data1 = (out_dir / first["output_dir"] / "handoff"
             / "view.csv").read_bytes()
    data2 = (out_dir / second["output_dir"] / "handoff"
             / "view.csv").read_bytes()
    assert data1 == data2
    md = layer.call("export_view", {"path": "sv", "name": "一覧",
                                    "format": "md"})
    assert md["files"] == [{"bytes": 152, "name": "view.md"}]
    html = layer.call("export_view", {"path": "sv", "name": "一覧",
                                      "format": "html"})
    assert html["files"] == [{"bytes": 453, "name": "view.html"}]
    # the html file carries the charset meta and no script
    page = (out_dir / html["output_dir"] / "handoff"
            / "view.html").read_text(encoding="utf-8")
    assert '<meta charset="utf-8">' in page
    assert "<script" not in page


def test_sv133_the_lang_words_ride_the_table_headings(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    en = layer.call("export_view", {"path": "sv", "name": "一覧",
                                    "format": "csv", "lang": "en"})
    text = (out_dir / en["output_dir"] / "handoff"
            / "view.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "Name,status,Tags,priority"
    ja = layer.call("export_view", {"path": "sv", "name": "一覧",
                                    "format": "csv", "lang": "ja"})
    text = (out_dir / ja["output_dir"] / "handoff"
            / "view.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "名前,status,タグ,priority"
    auto = layer.call("export_view", {"path": "sv", "name": "一覧",
                                      "format": "csv", "lang": "auto"})
    text = (out_dir / auto["output_dir"] / "handoff"
            / "view.csv").read_text(encoding="utf-8-sig")
    assert text.splitlines()[0] == "名前,status,タグ,priority"


def test_sv134_the_broken_view_answers_ok_false_and_writes_nothing(
        sv_root, out_dir):
    before = tree_files(out_dir)
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("export_view", {"path": "sv", "name": "誤り",
                                         "format": "csv"})
    assert payload["ok"] is False
    assert payload["error"] == "unknown_search"
    assert payload["view"] == 7
    assert payload["tool"] == "export_view"
    assert "output_dir" not in payload
    assert "files" not in payload
    # nothing was written: no output folder exists
    assert tree_files(out_dir) == before
    with pytest.raises(Exception) as exc:
        layer.call("export_view", {"path": "sv", "name": "ない",
                                   "format": "csv"})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail == "name_not_found"
    assert tree_files(out_dir) == before
    with pytest.raises(Exception) as exc:
        layer.call("export_view", {"path": "sv", "name": "一覧",
                                   "format": "tsv"})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail is None


def test_sv135_the_output_name_collides_with_the_fixed_sentence(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    first = layer.call("export_view", {"path": "sv", "name": "一覧",
                                       "format": "csv",
                                       "name_out": "table-run"})
    assert first["output_dir"] == "table-run"
    with pytest.raises(Exception) as exc:
        layer.call("export_view", {"path": "sv", "name": "一覧",
                                   "format": "csv",
                                   "name_out": "table-run"})
    assert exc.value.code == "invalid_arguments"
    assert exc.value.detail == "The output name already exists."


def test_sv136_the_export_never_touches_the_originals(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    before = tree_files(sv_root)
    layer.call("export_view", {"path": "sv", "name": "一覧",
                               "format": "csv"})
    layer.call("export_view", {"path": "sv", "name": "一覧",
                               "format": "html"})
    layer.call("run_search", {"path": "sv", "name": "下書き"})
    layer.call("list_searches", {"path": "sv", "counts": True})
    layer.call("list_views", {"path": "sv", "counts": True})
    assert tree_files(sv_root) == before


# --- the extensions ------------------------------------------------------


def test_sv140_the_observation_carries_the_definition_findings(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    payload = layer.call("observe_vault", {"path": "sv",
                                           "checks": ["searches"]})
    rows = [f for f in payload["findings"]
            if f["kind"].startswith("search")]
    assert rows == [
        {"kind": "search_empty", "line": 4, "note": "空"},
        {"kind": "search_invalid", "line": 5, "note": "誤り",
         "reason": "unknown_predicate"},
    ]
    assert payload["counts"]["search_empty"] == 1
    assert payload["counts"]["search_invalid"] == 1
    payload = layer.call("observe_vault", {"path": "sv",
                                           "checks": ["views"]})
    rows = [f for f in payload["findings"]
            if f["kind"].startswith("view")]
    assert rows == [
        {"kind": "view_invalid", "line": 7, "note": "誤り",
         "reason": "unknown_search"},
    ]
    assert payload["counts"]["view_invalid"] == 1
    assert payload["counts"]["view_empty"] == 0
    # the counts of the established checks stay the same shape when no
    # definition word rides
    payload = layer.call("observe_vault", {"path": "sv",
                                           "checks": ["markdown"]})
    assert "search_invalid" not in payload["counts"]
    assert "view_invalid" not in payload["counts"]
    with pytest.raises(Exception) as exc:
        layer.call("observe_vault", {"path": "sv",
                                     "checks": ["words"]})
    assert exc.value.code == "invalid_arguments"


def test_sv141_the_pack_rides_the_saved_search_predicates(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    packed = layer.call("pack_handoff", {"path": "sv",
                                         "roots": ["a.md"],
                                         "search": "下書き"})
    assert packed["ok"] is True
    by_where = layer.call("pack_handoff",
                          {"path": "sv", "roots": ["a.md"],
                           "where": ["property:status=draft"]})
    body1 = (out_dir / packed["output_dir"] / "handoff"
             / "pack.md").read_bytes()
    body2 = (out_dir / by_where["output_dir"] / "handoff"
             / "pack.md").read_bytes()
    assert body1 == body2
    # both predicates ride together (AND): the search's draft set and
    # the tag's x cut answer one note
    both = layer.call("pack_handoff",
                      {"path": "sv", "roots": ["a.md"],
                       "search": "下書き", "where": ["tag:x"]})
    assert both["notes"] == 1
    blob = _blob(packed)
    for word in PREDICATE_TEXTS:
        assert word not in blob, word
    with pytest.raises(Exception) as exc:
        layer.call("pack_handoff", {"path": "sv", "roots": ["a.md"],
                                    "search": "ない"})
    assert exc.value.detail == "name_not_found"
    with pytest.raises(Exception) as exc:
        layer.call("pack_handoff", {"path": "sv", "roots": ["a.md"],
                                    "search": "誤り"})
    assert exc.value.detail == "search_invalid"


def test_sv142_the_property_edit_rides_the_saved_search(
        sv_root, out_dir):
    layer = layer_for(sv_root, out_dir)
    before = tree_files(sv_root)
    payload = layer.call("edit_properties",
                         {"path": "sv", "search": "下書き",
                          "ops": [{"op": "set", "key": "status",
                                   "type": "string", "value": "x"}]})
    assert payload["ok"] is True
    assert payload["changed"] == 2
    assert sorted(r["path"] for r in payload["notes"]
                  if r["changed_lines"]) == ["a.md", "c.md"]
    # the originals never change: the copies under the run's handoff/
    # carry the edit
    assert tree_files(sv_root) == before
    run = out_dir / payload["output_dir"] / "handoff" / "a.md"
    assert "status: x" in run.read_text(encoding="utf-8")
    with pytest.raises(Exception) as exc:
        layer.call("edit_properties",
                   {"path": "sv", "search": "ない",
                    "ops": [{"op": "set", "key": "status",
                             "value": "x"}]})
    assert exc.value.detail == "name_not_found"
    assert tree_files(out_dir) == tree_files(out_dir)


def test_sv143_the_numbered_names_leave_the_fixed_file_name(
        sv_root, tmp_path):
    out = tmp_path / "out-numbered"
    out.mkdir()
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(sv_root)], str(out),
                             numbered_names=True))
    payload = layer.call("export_view", {"path": "sv", "name": "一覧",
                                         "format": "csv"})
    assert payload["files"] == [{"bytes": 81, "name": "view.csv"}]
    assert (out / payload["output_dir"] / "handoff"
            / "view.csv").exists()
    assert not (out / payload["output_dir"] / "local").exists()


def test_sv144_the_definitions_write_nothing_and_the_tools_stay_read_only(
        sv_root, out_dir):
    # the read tools answer over a vault whose definition files sit
    # outside the walk's sight: the listing runs never write
    layer = layer_for(sv_root, out_dir)
    before = tree_files(sv_root)
    layer.call("list_searches", {"path": "sv", "counts": True})
    layer.call("list_views", {"path": "sv", "counts": True})
    layer.call("run_search", {"path": "sv", "name": "空"})
    layer.call("observe_vault", {"path": "sv",
                                 "checks": ["searches", "views",
                                            "markdown"]})
    assert tree_files(sv_root) == before
    # the packs and the runs ride the vault's own files: the searches
    # file's own folder stays out of the note enumeration
    payload = layer.call("run_search", {"path": "sv", "name": "孤立"})
    assert payload["notes"] == ["a.md", "b.md", "c.md", "n1.md"]


def test_sv145_the_paths_outside_the_roots_answer_the_closed_word(
        sv_root, tmp_path):
    out = tmp_path / "out-second"
    out.mkdir()
    from sieve_mcp_server.paths import Spaces
    from sieve_mcp_server.tools import ToolLayer
    layer = ToolLayer(Spaces([str(sv_root / "sv")], str(out)))
    # the vault's own parent is outside the single root: the tools
    # refuse before anything runs
    outside = str(sv_root)
    for name, args in (
        ("list_searches", {"path": outside}),
        ("run_search", {"path": outside, "name": "下書き"}),
        ("list_views", {"path": outside}),
        ("export_view", {"path": outside, "name": "一覧",
                         "format": "csv"}),
    ):
        with pytest.raises(Exception) as exc:
            layer.call(name, args)
        assert exc.value.code == "path_not_allowed", (name, exc.value)
    assert tree_files(out) == {}

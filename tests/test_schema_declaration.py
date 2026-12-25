"""The declared arguments and the accepted arguments agree.

Every tool refuses an argument name outside its own accepted set (the
name set the tool method hands to ``_reject_unknown``), and
``tools/list`` declares the argument names in ``inputSchema``.  The
tests here walk the two sets against each other for every registered
tool, so an argument the tools accept but no schema declares turns the
suite red the moment it appears - with the tools at hand and with a
future tool alike.
"""

import ast
from pathlib import Path

import pytest

from helpers import build_search_view_fixture, layer_for

from sieve_mcp_server import protocol


def _tool_source() -> Path:
    return Path(protocol.__file__).with_name("tools.py")


def _dispatch_map(tree) -> dict:
    """The tool name -> method name pairs from the ``call`` method's
    dispatch dict."""
    mapping = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "call":
            for stmt in ast.walk(node):
                if isinstance(stmt, ast.Dict):
                    for key, value in zip(stmt.keys, stmt.values):
                        if (isinstance(key, ast.Constant)
                                and isinstance(value, ast.Attribute)
                                and isinstance(value.value, ast.Name)
                                and value.value.id == "self"):
                            mapping[key.value] = value.attr
    return mapping


def _accepted_sets(tree) -> dict:
    """The literal name sets the tool methods hand to
    ``_reject_unknown``, keyed by method name."""
    sets = {}
    cls = next(node for node in tree.body
               if isinstance(node, ast.ClassDef)
               and node.name == "ToolLayer")
    for node in cls.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for stmt in ast.walk(node):
            if (isinstance(stmt, ast.Call)
                    and isinstance(stmt.func, ast.Name)
                    and stmt.func.id == "_reject_unknown"):
                literal = stmt.args[1]
                complete = isinstance(literal, ast.Set) and all(
                    isinstance(el, ast.Constant)
                    and isinstance(el.value, str)
                    for el in literal.elts)
                names = ([el.value for el in literal.elts]
                         if complete else [])
                sets.setdefault(node.name, []).append(names)
    return sets


def test_the_accepted_arguments_are_all_declared():
    tree = ast.parse(_tool_source().read_text(encoding="utf-8"))
    dispatch = _dispatch_map(tree)
    accepted = _accepted_sets(tree)
    names = [tool["name"] for tool in protocol.TOOL_DEFS]
    # the dispatch and the registry carry the same names
    assert sorted(dispatch) == sorted(names)
    for name in names:
        entries = accepted.get(dispatch[name])
        # every tool method carries exactly one literal name set: a
        # computed set cannot answer the declaration walk
        assert entries is not None and len(entries) == 1, name
        assert entries[0], name
        declared = set(protocol._TOOL_SCHEMAS[name]["properties"])
        assert set(entries[0]) == declared, (
            name,
            sorted(set(entries[0]) - declared),
            sorted(declared - set(entries[0])))


def test_the_saved_search_argument_is_declared():
    for name in ("pack_handoff", "edit_properties"):
        schema = protocol._TOOL_SCHEMAS[name]
        prop = schema["properties"]["search"]
        assert prop["type"] == "string"
        assert prop.get("description")
        assert "search" not in schema["required"]


def test_the_footnotes_argument_is_declared():
    schema = protocol._TOOL_SCHEMAS["export_notes"]
    prop = schema["properties"]["footnotes"]
    assert prop["type"] == "string"
    assert prop.get("description")
    assert "footnotes" not in schema["required"]


def test_the_unknown_names_refuse_and_the_declared_ones_pass(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    build_search_view_fixture(root)
    out = tmp_path / "out"
    out.mkdir()
    layer = layer_for(root, out)
    # a name outside the accepted set refuses before the engine runs
    with pytest.raises(Exception) as exc:
        layer.call("pack_handoff", {"path": "sv", "roots": ["a.md"],
                                    "searchx": 1})
    assert exc.value.code == "invalid_arguments"
    with pytest.raises(Exception) as exc:
        layer.call("edit_properties",
                   {"path": "sv", "searchx": 1,
                    "ops": [{"op": "set", "key": "status",
                             "value": "x"}]})
    assert exc.value.code == "invalid_arguments"
    with pytest.raises(Exception) as exc:
        layer.call("export_notes",
                   {"path": "sv/a.md", "format": "html",
                    "footnotesx": 1})
    assert exc.value.code == "invalid_arguments"
    # the declared names pass and the runs answer
    packed = layer.call("pack_handoff", {"path": "sv",
                                         "roots": ["a.md"],
                                         "search": "下書き"})
    assert packed["ok"] is True
    edited = layer.call("edit_properties",
                        {"path": "sv", "search": "下書き",
                         "ops": [{"op": "set", "key": "status",
                                  "type": "string", "value": "x"}]})
    assert edited["ok"] is True
    assert edited["changed"] == 2
    exported = layer.call("export_notes", {"path": "sv/a.md",
                                           "format": "html",
                                           "footnotes": "render"})
    assert exported["ok"] is True

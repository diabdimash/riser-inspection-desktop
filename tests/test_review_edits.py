"""Editing findings in the Review tab: what a save keeps, and unsaved edits
surviving a change of photo."""

from types import SimpleNamespace

from lib.domain import DamageClause, Finding
from lib.ui.views.review import findings_panel


def _finding(raw, condition=3):
    return Finding(
        component=raw.split("-")[0] if raw else "K",
        condition=condition,
        clauses=[DamageClause(damage="Pit", zones=["A"], condition=condition)],
        raw_text=raw,
    )


def _parse(raw):
    return Finding(component=raw.split("-")[0], condition=None, clauses=[], raw_text=raw)


def test_unchanged_rows_keep_the_saved_finding_after_a_row_is_deleted():
    saved = [_finding("K-3#"), _finding("C-2#"), _finding("H1-3#")]
    # The first row was deleted: the others moved up one place.
    findings, warnings = findings_panel.findings_from_rows(saved, ["C-2#", "H1-3#"], _parse)

    assert findings == [saved[1], saved[2]]  # the same objects, not re-parsed
    assert warnings == []


def test_a_finding_with_no_text_is_kept_on_save():
    no_text = _finding("")
    findings, _ = findings_panel.findings_from_rows([no_text, _finding("K-3#")], ["", "K-3#"], _parse)

    assert findings[0] is no_text


def test_an_edited_row_is_parsed_again():
    saved = [_finding("K-3#")]
    findings, _ = findings_panel.findings_from_rows(saved, ["K-4#"], _parse)

    assert findings[0] is not saved[0] and findings[0].raw_text == "K-4#"


def _ctx(short="J17"):
    return {
        "selected": {"short": short},
        "findings_buffer": [],
        "findings_dirty": {"value": False},
    }


def _photo(filename, rows):
    return {
        "filename": filename,
        "type": "BOX",
        "extraction": SimpleNamespace(findings=[_finding(r) for r in rows]),
    }


def test_unsaved_edits_come_back_when_the_photo_is_shown_again(monkeypatch):
    monkeypatch.setattr(findings_panel, "update_header", lambda ctx: None)
    monkeypatch.setattr(findings_panel, "render_findings_table", lambda ctx: None)
    ctx = _ctx()
    box, pin = _photo("box.jpg", ["K-3#"]), _photo("pin.jpg", ["C-2#"])

    findings_panel.render_for_photo(ctx, box)
    ctx["findings_buffer"][0] = "K-4#"  # edited, not saved
    ctx["findings_dirty"]["value"] = True
    findings_panel.render_for_photo(ctx, pin)

    assert ctx["findings_buffer"] == ["C-2#"] and not ctx["findings_dirty"]["value"]

    findings_panel.render_for_photo(ctx, box)

    assert ctx["findings_buffer"] == ["K-4#"] and ctx["findings_dirty"]["value"]


def test_reading_a_joint_again_drops_its_unsaved_edits(monkeypatch):
    monkeypatch.setattr(findings_panel, "update_header", lambda ctx: None)
    monkeypatch.setattr(findings_panel, "render_findings_table", lambda ctx: None)
    ctx = _ctx()
    box, pin = _photo("box.jpg", ["K-3#"]), _photo("pin.jpg", ["C-2#"])
    findings_panel.render_for_photo(ctx, box)
    ctx["findings_buffer"][0] = "K-4#"
    ctx["findings_dirty"]["value"] = True
    findings_panel.render_for_photo(ctx, pin)

    findings_panel.forget_unsaved(ctx, "J17")
    findings_panel.render_for_photo(ctx, box)

    assert ctx["findings_buffer"] == ["K-3#"] and not ctx["findings_dirty"]["value"]

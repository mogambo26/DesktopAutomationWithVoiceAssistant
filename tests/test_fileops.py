"""Tests for Recycle Bin deletes, the file undo journal and the new file commands."""
from __future__ import annotations

import shutil
import threading
from pathlib import Path

import pytest

from sutradhar.core import fileops
from sutradhar.core.engine import Engine
from sutradhar.core.store import Store
from sutradhar.nlu import parser
from sutradhar.skills.base import Ctx, REGISTRY


def desktop(tmp_path) -> tuple[Engine, Ctx]:
    engine = Engine(Store(tmp_path), load_plugins=False, restore_reminders=False)
    return engine, Ctx(engine, "en", threading.Event())


def journal(tmp_path) -> fileops.FileJournal:
    return fileops.FileJournal(tmp_path / "file_journal.json")


def test_recycle_uses_shell_delete(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(fileops, "_shell_delete", lambda p: seen.append(Path(p)) or True)
    target = tmp_path / "a.txt"
    target.write_text("x")
    assert fileops.recycle(target)
    assert seen == [target]


def test_journal_undoes_move_and_rename(tmp_path):
    j = journal(tmp_path)
    src, dst = tmp_path / "one.txt", tmp_path / "two.txt"
    src.write_text("x")
    shutil.move(src, dst)
    j.record("move", src=str(src), dst=str(dst))
    ok, what = j.undo()
    assert ok and what == "one.txt"
    assert src.exists() and not dst.exists()
    assert not j.undo()[0]                      # journal is empty now

    src.rename(dst)
    j.record("rename", src=str(src), dst=str(dst))
    assert j.undo()[0]
    assert src.exists() and not dst.exists()


def test_journal_copy_undo_recycles_the_copy(tmp_path, monkeypatch):
    recycled = []
    monkeypatch.setattr(fileops, "recycle", lambda p: recycled.append(Path(p)) or True)
    j = journal(tmp_path)
    copy = tmp_path / "copy.txt"
    copy.write_text("x")
    j.record("copy", src=str(tmp_path / "orig.txt"), dst=str(copy))
    assert j.undo()[0]
    assert recycled == [copy]


def test_journal_delete_undo_restores(tmp_path, monkeypatch):
    restored = []
    monkeypatch.setattr(fileops, "restore", lambda p: restored.append(Path(p)) or True)
    j = journal(tmp_path)
    j.record("delete", path=str(tmp_path / "gone.txt"))
    assert j.undo()[0]
    assert restored == [tmp_path / "gone.txt"]


def test_journal_batch_undo_reverses_every_item(tmp_path):
    j = journal(tmp_path)
    items = []
    for i in range(3):
        src, dst = tmp_path / f"s{i}.txt", tmp_path / f"d{i}.txt"
        src.write_text("x")
        shutil.move(src, dst)
        items.append({"src": str(src), "dst": str(dst)})
    j.record("move_batch", items=items)
    ok, count = j.undo()
    assert ok and count == "3"
    assert all((tmp_path / f"s{i}.txt").exists() for i in range(3))


def test_recent_lists_only_existing_paths(tmp_path):
    j = journal(tmp_path)
    alive, gone = tmp_path / "alive.txt", tmp_path / "gone.txt"
    alive.write_text("x")
    j.record("create_file", path=str(gone))
    j.record("create_file", path=str(alive))
    assert j.recent() == [str(alive)]


def test_delete_skill_recycles_and_undo_restores(tmp_path, monkeypatch):
    engine, ctx = desktop(tmp_path)
    victim = tmp_path / "old.txt"
    victim.write_text("x")
    trash = tmp_path / "trash"
    trash.mkdir()
    monkeypatch.setattr(fileops, "_shell_delete", lambda p: (shutil.move(str(p), str(trash / Path(p).name)), True)[1])
    monkeypatch.setattr(fileops, "_restore_from_recycle", lambda p: (shutil.move(str(trash / Path(p).name), str(p)), True)[1])
    result = REGISTRY["file.delete"].fn(ctx, path=str(victim), confirm=True)
    assert result.ok and not victim.exists()
    assert REGISTRY["files.undo"].fn(ctx).ok
    assert victim.exists()


def test_delete_skill_needs_confirmation(tmp_path):
    engine, ctx = desktop(tmp_path)
    victim = tmp_path / "keep.txt"
    victim.write_text("x")
    assert not REGISTRY["file.delete"].fn(ctx, path=str(victim)).ok
    assert victim.exists()


def test_properties_and_recent_skills(tmp_path):
    engine, ctx = desktop(tmp_path)
    doc = tmp_path / "report.pdf"
    doc.write_bytes(b"x" * 2048)
    REGISTRY["file.create"].fn(ctx, path=str(tmp_path / "note.txt"), content="hello")
    props = REGISTRY["file.properties"].fn(ctx, path=str(doc))
    assert props.ok and "report.pdf" in props.render("en") and "KB" in props.render("en")
    recent = REGISTRY["files.recent"].fn(ctx)
    assert recent.ok and "note.txt" in recent.render("en")


@pytest.mark.parametrize("text,intent", [
    ("undo the last file operation", "files.undo"),
    ("recent files", "files.recent"),
    ("properties of report.pdf", "file.properties"),
    ("पिछला फाइल ऑपरेशन अनडू करो", "files.undo"),
    ("हाल की फाइलें", "files.recent"),
    ("मागील फाइल बदल रद्द करा", "files.undo"),
    ("नुकत्याच वापरलेल्या फाइल्स", "files.recent"),
])
def test_new_file_phrases_parse(text, intent):
    contracts = parser.parse_compound(text, wake_words=[], last_app=None)
    assert contracts and contracts[0].intent == intent

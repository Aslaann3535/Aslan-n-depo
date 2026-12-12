import json
from pathlib import Path

import pytest

from pixelforge.ai.base import TaskKind
from pixelforge.core.errors import DuplicateProjectError, ValidationError
from pixelforge.database.db import Database


def test_project_create_persists_and_writes_files(ctx, tmp_path):
    p = ctx.projects.create("My Game!", "desc", "Unity")
    meta = json.loads((Path(p.folder) / "project.json").read_text())
    assert meta["name"] == "My Game!" and meta["engine"] == "Unity"
    assert (Path(p.folder) / "exports").is_dir()
    # persistence across a fresh connection
    ctx.db.close()
    db2 = Database(tmp_path / "t.db")
    n = db2.conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    db2.close()
    assert n == 1
    ctx.db = Database(tmp_path / "t.db")  # so fixture teardown works


def test_project_validation_and_duplicates(ctx):
    with pytest.raises(ValidationError):
        ctx.projects.create("   ")
    with pytest.raises(ValidationError):
        ctx.projects.create("x", engine="Bogus")
    ctx.projects.create("Alpha")
    with pytest.raises(DuplicateProjectError):
        ctx.projects.create("alpha")
    assert ctx.projects.count() == 1


def test_similar_names_get_distinct_folders(ctx):
    a = ctx.projects.create("A B")
    b = ctx.projects.create("A-B")
    assert a.folder != b.folder


def test_delete_keeps_folder(ctx):
    p = ctx.projects.create("Gone")
    ctx.projects.delete(p.id)
    assert ctx.projects.list() == [] and Path(p.folder).exists()


def test_settings_roundtrip_and_defaults(ctx):
    assert ctx.settings.get("ollama.base_url") == "http://localhost:11434"
    ctx.settings.set("ollama.base_url", "http://x:1")
    assert ctx.settings.get("ollama.base_url") == "http://x:1"
    ctx.settings.set("ai.timeout_seconds", "abc")
    assert ctx.settings.get_int("ai.timeout_seconds") == 30


def test_ollama_connection_ok(ctx, fake_server):
    url, _ = fake_server
    ctx.settings.set("ollama.base_url", url)
    s = ctx.ai.test("ollama")
    assert s.ok and s.models == ["llama3:8b", "mistral:7b"] and "0.5.1" in s.message


def test_ollama_connection_failures(ctx, fake_server):
    url, _ = fake_server
    ctx.settings.set("ollama.base_url", "http://127.0.0.1:1")
    assert not ctx.ai.test("ollama").ok
    ctx.settings.set("ollama.base_url", "localhost:11434")
    assert "http" in ctx.ai.test("ollama").message
    ctx.settings.set("ollama.base_url", url + "/v1")  # JSON but not Ollama
    assert not ctx.ai.test("ollama").ok


def test_cloud_provider_key_never_in_database(ctx, fake_server):
    url, seen = fake_server
    cfg = ctx.ai.save_cloud("Fake", url + "/v1", "gpt-x", "secret")
    dump = "\n".join(str(tuple(r)) for t in ("providers", "settings")
                     for r in ctx.db.conn.execute(f"SELECT * FROM {t}"))
    assert "secret" not in dump
    assert ctx.ai.credentials.get(cfg.id) == "secret"
    s = ctx.ai.test(cfg.id)
    assert s.ok and s.models == ["gpt-x", "gpt-y"]
    assert seen[-1] == "Bearer secret"


def test_cloud_bad_key_and_missing_key(ctx, fake_server):
    url, _ = fake_server
    cfg = ctx.ai.save_cloud("Fake", url + "/v1", "m", "wrong")
    assert "Authentication" in ctx.ai.test(cfg.id).message
    ctx.ai.credentials.delete(cfg.id)
    assert "No API key" in ctx.ai.test(cfg.id).message
    with pytest.raises(ValidationError):
        ctx.ai.save_cloud("NoKey", url, "m", "")


def test_routing_and_delete(ctx, fake_server):
    url, _ = fake_server
    assert ctx.ai.route(TaskKind.STORY).id == "ollama"
    cfg = ctx.ai.save_cloud("Fake", url + "/v1", "m", "secret")
    ctx.ai.set_route(TaskKind.STORY, cfg.id)
    assert ctx.ai.route(TaskKind.STORY).id == cfg.id
    ctx.ai.delete_cloud(cfg.id)
    assert ctx.ai.route(TaskKind.STORY).id == "ollama"
    assert not ctx.ai.credentials.has(cfg.id)

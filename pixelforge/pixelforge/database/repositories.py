from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from pixelforge.core.errors import DuplicateProjectError, PixelForgeError, ValidationError
from pixelforge.database.db import Database

ENGINES = ("Godot", "Unity", "Unreal Engine")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class Project:
    id: int
    name: str
    description: str
    engine: str
    folder: str
    created_at: str
    updated_at: str


def slugify(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower()
    return slug or "project"


class ProjectRepository:
    def __init__(self, db: Database, projects_root: Path) -> None:
        self._db = db
        self.projects_root = projects_root

    def create(self, name: str, description: str = "", engine: str = "Godot") -> Project:
        name = name.strip()
        if not name:
            raise ValidationError("Project name cannot be empty.")
        if len(name) > 80:
            raise ValidationError("Project name is limited to 80 characters.")
        if engine not in ENGINES:
            raise ValidationError(f"Unknown engine '{engine}'.")

        folder = self._unique_folder(slugify(name))
        now = _now()
        try:
            with self._db.conn:
                cur = self._db.conn.execute(
                    "INSERT INTO projects (name, description, engine, folder, created_at, updated_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (name, description.strip(), engine, str(folder), now, now),
                )
        except sqlite3.IntegrityError as exc:
            raise DuplicateProjectError(f"A project named '{name}' already exists.") from exc

        project = self.get(cur.lastrowid)
        try:
            self._write_project_files(project)
        except OSError as exc:
            with self._db.conn:
                self._db.conn.execute("DELETE FROM projects WHERE id = ?", (project.id,))
            raise PixelForgeError(f"Could not create project folder: {exc}") from exc
        return project

    def _unique_folder(self, slug: str) -> Path:
        candidate = self.projects_root / slug
        n = 2
        while candidate.exists():
            candidate = self.projects_root / f"{slug}-{n}"
            n += 1
        return candidate

    @staticmethod
    def _write_project_files(project: Project) -> None:
        folder = Path(project.folder)
        for sub in ("characters", "worlds", "assets", "stories", "enemies", "exports"):
            (folder / sub).mkdir(parents=True, exist_ok=True)
        (folder / "project.json").write_text(
            json.dumps(
                {
                    "format_version": 1,
                    "name": project.name,
                    "description": project.description,
                    "engine": project.engine,
                    "created_at": project.created_at,
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def get(self, project_id: int) -> Project:
        row = self._db.conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise PixelForgeError(f"Project {project_id} not found.")
        return Project(**dict(row))

    def list(self) -> list[Project]:
        rows = self._db.conn.execute("SELECT * FROM projects ORDER BY updated_at DESC, id DESC").fetchall()
        return [Project(**dict(r)) for r in rows]

    def count(self) -> int:
        return self._db.conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]

    def delete(self, project_id: int) -> None:
        """Remove the project record. The folder on disk is left untouched."""
        with self._db.conn:
            self._db.conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))

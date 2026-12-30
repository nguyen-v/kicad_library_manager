from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass


def _default_config_path() -> str:
    from .paths import config_directory
    return str(config_directory() / 'config.json')


def _repo_settings_relpath() -> str:
    """
    Repo-local settings file path (relative to repo root).

    This file is intended to live *inside* the database repo so it is portable across:
    - computers
    - operating systems (Linux/macOS/Windows)

    It should contain only non-secret, repo-specific settings (no tokens).
    """
    return os.path.join("Database", "kicad_library_manager.json")


@dataclass
class Config:
    repo_path: str = ""
    # Single-string remote setting (preferred UI): paste a GitHub repo URL or "owner/repo".
    # Used to populate the legacy fields below for backwards compatibility.
    remote_db_url: str = ""
    github_owner: str = ""
    github_repo: str = ""
    github_base_branch: str = "main"
    # DBL filename under Database/ (e.g. "library.kicad_dbl").
    # Used by the repo initializer; existing repos may already have a different filename.
    dbl_filename: str = ""
    # Treat remote status as "stale" if FETCH_HEAD is older than this many minutes.
    # This avoids doing expensive diff/status work when we haven't fetched recently.
    fetch_stale_minutes: int = 30
    # When True, pre-check "Process locally (skip GitHub CI)" on request commit dialogs.
    process_requests_locally: bool = False

    @staticmethod
    def repo_settings_path(repo_path: str) -> str:
        rp = os.path.abspath(str(repo_path or "").strip())
        return os.path.join(rp, _repo_settings_relpath())

    @staticmethod
    def load_repo_settings(repo_path: str) -> dict:
        """
        Load repo-local settings dict from `<repo>/Database/kicad_library_manager.json`.
        Returns {} if missing/unreadable.
        """
        rp = str(repo_path or "").strip()
        if not rp:
            return {}
        p = Config.repo_settings_path(rp)
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def save_repo_settings(
        repo_path: str,
        *,
        remote_db_url: str,
        github_base_branch: str,
        dbl_filename: str,
    ) -> None:
        """
        Save repo-local settings file (portable, committed in the repo).

        Creates `Database/` if needed; does not touch global config.
        """
        rp = os.path.abspath(str(repo_path or "").strip())
        if not rp:
            raise RuntimeError("Missing repo_path")
        db_dir = os.path.join(rp, "Database")
        os.makedirs(db_dir, exist_ok=True)
        p = Config.repo_settings_path(rp)
        payload = {
            "version": 1,
            "remote_db_url": str(remote_db_url or "").strip(),
            "github_base_branch": str(github_base_branch or "").strip() or "main",
            "dbl_filename": str(dbl_filename or "").strip(),
        }
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, indent=2, sort_keys=True)
            f.write("\n")

    @staticmethod
    def _remote_parts(url: str) -> tuple[str, str, str, str]:
        """Return display address, GitHub owner, repository and optional branch."""
        raw = str(url or "").strip()
        match = re.fullmatch(
            r"(?:(?P<ssh>git@github\.com:|ssh://git@github\.com/)|(?:https?://)?(?:www\.)?github\.com/)?"
            r"(?P<owner>[A-Za-z0-9][\w.-]*)/(?P<repo>[\w.-]+?)(?P<suffix>\.git)?"
            r"(?:(?:/tree/|@)(?P<branch>[^\s?#]+?))?/?(?:[?#].*)?",
            raw,
        )
        if not match:
            return raw, "", "", ""
        owner, repo = match["owner"], match["repo"]
        if match["ssh"]:
            display = match["ssh"] + owner + "/" + repo + (match["suffix"] or "")
        else:
            display = f"https://github.com/{owner}/{repo}"
        return display, owner, repo, match["branch"] or ""

    @staticmethod
    def remote_fields(url: str, branch: str = "") -> tuple[str, str]:
        """Split legacy shorthand and pasted branch links into the two settings fields."""
        display, _, _, inline = Config._remote_parts(url)
        return display, inline or str(branch or "").strip()

    @staticmethod
    def parse_remote_db_url(url: str) -> tuple[str, str, str]:
        """Return GitHub owner, repository and branch for older callers."""
        _, owner, repo, branch = Config._remote_parts(url)
        return owner, repo, branch

    @staticmethod
    def normalize_remote_repo_url(url: str) -> str:
        """Use a clone URL for Git, preserving explicit SSH and non-GitHub remotes."""
        display, owner, _, _ = Config._remote_parts(url)
        return display + ".git" if owner and display.startswith("https://") else display

    @staticmethod
    def load(path: str | None = None) -> "Config":
        cfg_path = path or _default_config_path()
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Config(
                repo_path=str(data.get("repo_path", "")),
                remote_db_url=str(data.get("remote_db_url", "")),
                github_owner=str(data.get("github_owner", "")),
                github_repo=str(data.get("github_repo", "")),
                github_base_branch=str(data.get("github_base_branch", "main")),
                dbl_filename=str(data.get("dbl_filename", "")),
                fetch_stale_minutes=int(data.get("fetch_stale_minutes", 30) or 30),
                process_requests_locally=bool(data.get("process_requests_locally", False)),
            )
        except FileNotFoundError:
            return Config()
        except Exception:
            # If config is corrupted, don't crash KiCad; start fresh.
            return Config()

    @staticmethod
    def load_effective(repo_path: str | None = None) -> "Config":
        """
        Load effective settings for a given repo:
        - start from global config (user machine)
        - overlay repo-local settings from the database repo (portable)

        The caller should pass the currently selected repo path when available.
        """
        cfg = Config.load()
        rp = str(repo_path or "").strip()
        if rp:
            cfg.repo_path = rp
            d = Config.load_repo_settings(rp)
            if isinstance(d, dict) and d:
                rurl = str(d.get("remote_db_url", "") or "").strip()
                br = str(d.get("github_base_branch", "") or "").strip()
                dbl = str(d.get("dbl_filename", "") or "").strip()
                if rurl:
                    cfg.remote_db_url = rurl
                    owner, repo, branch_from_url = Config.parse_remote_db_url(rurl)
                    cfg.github_owner = owner
                    cfg.github_repo = repo
                    # If repo-local file didn't specify branch, allow URL shorthand to set it.
                    if not br and branch_from_url:
                        br = branch_from_url
                if br:
                    cfg.github_base_branch = br
                if dbl:
                    cfg.dbl_filename = dbl
        return cfg

    def save(self, path: str | None = None) -> None:
        cfg_path = path or _default_config_path()
        os.makedirs(os.path.dirname(cfg_path), exist_ok=True)
        with open(cfg_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "repo_path": self.repo_path,
                    "remote_db_url": self.remote_db_url,
                    "github_owner": self.github_owner,
                    "github_repo": self.github_repo,
                    "github_base_branch": self.github_base_branch,
                    "dbl_filename": self.dbl_filename,
                    "fetch_stale_minutes": int(self.fetch_stale_minutes or 5),
                    "process_requests_locally": bool(self.process_requests_locally),
                },
                f,
                indent=2,
                sort_keys=True,
            )


import subprocess

import pytest
from PyQt6.QtCore import QSettings
from PyQt6.QtWidgets import QApplication

_app = None


@pytest.fixture(scope="session", autouse=True)
def qapp():
    global _app
    _app = QApplication.instance() or QApplication([])
    return _app


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """GitExplorer persiste (dernier depot, couleurs, theme) via QSettings("GitUI", "GitUI") :
    rediriger vers un fichier ini temporaire pour ne jamais lire ni ecrire les vraies
    preferences systeme de l'utilisateur pendant les tests."""
    import core.git_explorer as git_explorer
    ini_path = tmp_path / "settings.ini"

    class _TestSettings(QSettings):
        def __init__(self, *_args, **_kwargs):
            super().__init__(str(ini_path), QSettings.Format.IniFormat)

    monkeypatch.setattr(git_explorer, "QSettings", _TestSettings)


def git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "T", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "T",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
                        "HOME": str(cwd)})


@pytest.fixture
def repo_dir(tmp_path):
    """Depot : main (c1, c2), feature (f1), merge de feature dans main, tag v1."""
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("1")
    git(tmp_path, "add", "."); git(tmp_path, "commit", "-q", "-m", "c1")
    git(tmp_path, "checkout", "-q", "-b", "feature")
    (tmp_path / "f.txt").write_text("f")
    git(tmp_path, "add", "."); git(tmp_path, "commit", "-q", "-m", "f1\n\ncorps du message")
    git(tmp_path, "checkout", "-q", "main")
    (tmp_path / "a.txt").write_text("2")
    git(tmp_path, "commit", "-q", "-am", "c2")
    git(tmp_path, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
    git(tmp_path, "tag", "v1")
    git(tmp_path, "checkout", "-q", "-b", "other", "HEAD~1")
    (tmp_path / "o.txt").write_text("o")
    git(tmp_path, "add", "."); git(tmp_path, "commit", "-q", "-m", "o1")
    git(tmp_path, "checkout", "-q", "main")
    return tmp_path

import subprocess

from src import sandbox


def test_check_docker_not_installed(monkeypatch):
    def fake_run(*args, **kwargs):
        raise FileNotFoundError
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    assert "pas installé" in sandbox._check_docker()


def test_check_docker_image_missing(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "No such image")
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    assert "docker build -t pytestsandbox sandbox/" in sandbox._check_docker()


def test_check_docker_ok(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 0, "[]", "")
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    assert sandbox._check_docker() is None


def test_run_in_sandbox_returns_error_without_docker(monkeypatch):
    monkeypatch.setattr(sandbox, "_check_docker", lambda: "Docker absent")
    result = sandbox.run_in_sandbox("x = 1", "def test_a():\n    pass")
    assert result["success"] is False
    assert result["stderr"] == "Docker absent"

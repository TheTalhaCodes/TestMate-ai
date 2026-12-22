import io
import subprocess
import tarfile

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


def test_check_docker_daemon_down(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "failed to connect to the docker API")
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    assert "démon" in sandbox._check_docker()


def test_archive_contains_code_and_tests():
    archive = sandbox._make_archive("x = 'é'", "def test_a():\n    pass")
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        assert tar.getnames() == ["module_under_test.py", "test_generated.py"]
        content = tar.extractfile("module_under_test.py").read()
    assert content.decode("utf-8") == "x = 'é'"


def test_run_in_sandbox_uses_no_host_path(monkeypatch):
    """Sans dossier monté, l'API peut tourner elle-même dans un conteneur."""
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, b"1 passed", b"")

    monkeypatch.setattr(sandbox, "_check_docker", lambda: None)
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    result = sandbox.run_in_sandbox("x = 1", "def test_a():\n    pass")
    assert result["success"] is True
    assert result["stdout"] == "1 passed"
    assert "-v" not in calls[0][:calls[0].index(sandbox.IMAGE)]
    assert calls[0][calls[0].index("--network") + 1] == "none"


def test_timeout_kills_container(monkeypatch):
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[1] == "run":
            raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(sandbox, "_check_docker", lambda: None)
    monkeypatch.setattr(sandbox.subprocess, "run", fake_run)
    result = sandbox.run_in_sandbox("x = 1", "def test_a():\n    pass", timeout=5)
    assert "Timeout" in result["stderr"]
    name = calls[0][calls[0].index("--name") + 1]
    assert calls[1] == ["docker", "kill", name]

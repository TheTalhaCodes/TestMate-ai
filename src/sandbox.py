import shutil
import subprocess
import tempfile
import uuid


def run_in_sandbox(
    source: str,
    tests: str,
    timeout: int = 30,
) -> dict:
    """Exécute les tests contre le code source dans un conteneur Docker isolé.

    Returns:
        dict avec les clés : stdout, stderr, returncode, success
    """
    run_id = uuid.uuid4().hex[:8]
    tmpdir = tempfile.mkdtemp(prefix=f"sandbox_{run_id}_")

    try:
        module_path = f"{tmpdir}/module_under_test.py"
        test_path = f"{tmpdir}/test_generated.py"

        with open(module_path, "w", encoding="utf-8") as f:
            f.write(source)
        with open(test_path, "w", encoding="utf-8") as f:
            f.write(tests)

        cmd = [
            "docker", "run", "--rm",
            "--network", "none",
            "--memory", "512m",
            "--cpus", "1",
            "--pids-limit", "128",
            "--read-only",
            "--tmpfs", "/tmp:size=64m",
            "--user", "nobody",
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "-v", f"{tmpdir}:/workspace:ro",
            "-w", "/workspace",
            "pytestsandbox",
            "pytest", "-v", "--tb=short", "test_generated.py",
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
            "success": result.returncode == 0,
        }

    except subprocess.TimeoutExpired:
        return {
            "stdout": "",
            "stderr": f"Timeout dépassé ({timeout}s)",
            "returncode": -1,
            "success": False,
        }
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
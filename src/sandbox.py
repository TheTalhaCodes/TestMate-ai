import io
import subprocess
import tarfile
import uuid

IMAGE = "pytestsandbox"


def _check_docker() -> str | None:
    """Retourne un message d'erreur si Docker ou l'image manque, sinon None."""
    try:
        r = subprocess.run(
            ["docker", "image", "inspect", IMAGE],
            capture_output=True, text=True, timeout=10,
        )
    except FileNotFoundError:
        return "Docker n'est pas installé ou pas dans le PATH."
    except subprocess.TimeoutExpired:
        return "Docker ne répond pas (le démon est-il lancé ?)."
    if r.returncode != 0:
        if "connect" in r.stderr.lower():
            return "Impossible de joindre Docker (le démon est-il lancé ?)."
        return (f"Image '{IMAGE}' introuvable. "
                f"Construis-la avec : docker build -t {IMAGE} sandbox/")
    return None


def _make_archive(source: str, tests: str) -> bytes:
    """Range le code et les tests dans une archive tar, en mémoire.

    On l'envoie au conteneur par son entrée standard, au lieu de monter un
    dossier avec -v. Avec -v, Docker cherche le dossier sur la machine hôte :
    quand l'API tourne elle-même dans un conteneur, il ne le trouve pas.
    """
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        for filename, content in (
            ("module_under_test.py", source),
            ("test_generated.py", tests),
        ):
            data = content.encode("utf-8")
            info = tarfile.TarInfo(filename)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _kill_container(name: str) -> None:
    """Arrête un conteneur resté actif (sans erreur s'il est déjà terminé)."""
    try:
        subprocess.run(["docker", "kill", name], capture_output=True, timeout=10)
    except subprocess.TimeoutExpired:
        pass


def run_in_sandbox(
    source: str,
    tests: str,
    timeout: int = 30,
) -> dict:
    """Exécute les tests contre le code source dans un conteneur Docker isolé.

    Returns:
        dict avec les clés : stdout, stderr, returncode, success
    """
    error = _check_docker()
    if error:
        return {"stdout": "", "stderr": error, "returncode": -1, "success": False}

    name = f"testmate_sandbox_{uuid.uuid4().hex[:8]}"
    cmd = [
        "docker", "run", "--rm", "-i",
        "--name", name,
        "--network", "none",
        "--memory", "512m",
        "--cpus", "1",
        "--pids-limit", "128",
        "--read-only",
        "--tmpfs", "/tmp:size=64m",
        "--tmpfs", "/workspace:size=16m,mode=1777",
        "--user", "nobody",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "-w", "/workspace",
        IMAGE,
        "sh", "-c",
        "tar -xf - && exec pytest -v --tb=short -p no:cacheprovider test_generated.py",
    ]

    try:
        result = subprocess.run(
            cmd,
            input=_make_archive(source, tests),
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        # Le timeout n'arrête que la commande « docker run » : sans ce kill,
        # le conteneur continuerait à tourner en arrière-plan.
        _kill_container(name)
        return {
            "stdout": "",
            "stderr": f"Timeout dépassé ({timeout}s)",
            "returncode": -1,
            "success": False,
        }

    return {
        "stdout": result.stdout.decode("utf-8", errors="replace"),
        "stderr": result.stderr.decode("utf-8", errors="replace"),
        "returncode": result.returncode,
        "success": result.returncode == 0,
    }

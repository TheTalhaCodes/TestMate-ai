"""Vérifie que l'application lancée par Docker Compose marche de bout en bout.

    docker compose up -d --build
    python scripts/smoke_test.py

Contrairement aux tests de tests/, rien n'est simulé ici : le script appelle la
vraie API, qui lance de vrais conteneurs. Seul /generate n'est pas testé, car il
demande une clé Groq. Bibliothèque standard uniquement : rien à installer.
"""
import json
import sys
import time
import urllib.request

API = "http://127.0.0.1:8000"
UI = "http://127.0.0.1:8501"

CODE = "def add(a, b):\n    return a + b\n"
GOOD_TEST = "import module_under_test as m\n\ndef test_add():\n    assert m.add(1, 2) == 3\n"
BAD_TEST = "import module_under_test as m\n\ndef test_add():\n    assert m.add(1, 2) == 99\n"
NETWORK_TEST = (
    "import socket\nimport pytest\n\ndef test_no_network():\n"
    "    with pytest.raises(OSError):\n"
    "        socket.create_connection(('1.1.1.1', 53), timeout=3)\n"
)
LOOP_TEST = "def test_loop():\n    while True:\n        pass\n"


def wait_for(url: str, seconds: int = 60) -> None:
    """Attend que l'adresse réponde, ou abandonne après `seconds` secondes."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            urllib.request.urlopen(url, timeout=3).close()
            return
        except OSError:
            if time.monotonic() > deadline:
                sys.exit(f"ÉCHEC : {url} ne répond pas après {seconds} s")
            time.sleep(1)


def run(tests: str, timeout: int = 30) -> dict:
    """Appelle POST /run et renvoie le résultat."""
    body = json.dumps({"source": CODE, "tests": tests, "timeout": timeout}).encode()
    request = urllib.request.Request(
        f"{API}/run", data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout + 30) as response:
        return json.load(response)


def check(name: str, ok: bool, result: object = "") -> None:
    print(f"{'OK   ' if ok else 'ÉCHEC'} {name}")
    if not ok:
        sys.exit(f"Réponse reçue : {result}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # accents dans le terminal Windows

    wait_for(f"{API}/health")
    check("l'API répond", True)
    wait_for(f"{UI}/_stcore/health")
    check("l'interface répond", True)

    r = run(GOOD_TEST)
    check("un test juste passe", r["success"] and "1 passed" in r["stdout"], r)
    r = run(BAD_TEST)
    check("un test faux échoue", r["returncode"] == 1 and "1 failed" in r["stdout"], r)
    r = run(NETWORK_TEST)
    check("le sandbox n'a pas de réseau", r["success"], r)
    r = run(LOOP_TEST, timeout=5)
    check("une boucle infinie est arrêtée", "Timeout" in r["stderr"], r)


if __name__ == "__main__":
    main()

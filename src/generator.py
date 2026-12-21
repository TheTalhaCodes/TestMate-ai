import re

from src.llm import ask_llm
from src.analyzer import analyze_code
from src.prompts import SYSTEM_PROMPT, build_user_prompt


IMPORT_LINE = "import module_under_test"


def ensure_module_import(tests: str) -> str:
    """Ajoute l'import du module testé si le LLM l'a oublié."""
    if re.search(r"^\s*(import|from)\s+module_under_test\b", tests, re.MULTILINE):
        return tests
    return f"{IMPORT_LINE}\n{tests}"


def clean_llm_output(raw: str) -> str:
    """Retire les balises markdown et le bruit autour du code."""
    text = raw.strip()

    # Retirer les blocs markdown ```python ... ```
    text = re.sub(r"^```(?:python)?\s*\n", "", text)
    text = re.sub(r"\n```\s*$", "", text)

    # Retirer d'éventuelles lignes d'intro du type "Voici les tests :"
    lines = text.splitlines()
    while lines and not lines[0].lstrip().startswith(
        ("import ", "from ", "def ", "class ", "#", "@")
    ):
        lines.pop(0)
    text = "\n".join(lines)

    return text.strip()


def generate_tests(source: str) -> dict:
    """Génère les tests pour un code source donné.

    Returns:
        Un dictionnaire avec les clés :
        - 'tests': le code des tests générés
        - 'analysis': la structure extraite du code
        - 'raw_length': la longueur de la réponse brute du LLM
    """
    analysis = analyze_code(source) # analyse le code source pour extraire sa structure (fonctions, classes, imports)
    prompt = build_user_prompt(source, analysis) #construit le prompt utilisateur à partir du code source et de son analyse

    raw = ask_llm(prompt, system=SYSTEM_PROMPT) # envoie le prompt au LLM configuré et récupère la réponse brute
    tests = ensure_module_import(clean_llm_output(raw)) # nettoie la réponse et ajoute l'import du module si besoin

    return {
        "tests": tests,
        "analysis": analysis,
        "raw_length": len(raw),
    }

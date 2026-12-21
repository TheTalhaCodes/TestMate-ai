from src.generator import clean_llm_output


# --- Nettoyage markdown ---

def test_clean_removes_python_markdown():
    raw = "```python\nimport pytest\n```"
    assert clean_llm_output(raw) == "import pytest"


def test_clean_removes_plain_markdown():
    raw = "```\nimport pytest\n```"
    assert clean_llm_output(raw) == "import pytest"


def test_clean_no_markdown():
    raw = "import pytest\ndef test_a():\n    pass"
    assert clean_llm_output(raw) == raw


# --- Nettoyage des intros ---

def test_clean_removes_french_intro():
    raw = "Voici les tests :\nimport pytest\ndef test_a():\n    pass"
    result = clean_llm_output(raw)
    assert result.startswith("import pytest")


def test_clean_removes_english_intro():
    raw = "Here are the tests:\nimport pytest"
    result = clean_llm_output(raw)
    assert result.startswith("import pytest")


def test_clean_keeps_comment_first_line():
    raw = "# Tests for module\nimport pytest"
    result = clean_llm_output(raw)
    assert result.startswith("# Tests for module")


def test_clean_keeps_decorator_first_line():
    raw = "@pytest.fixture\ndef setup():\n    pass"
    result = clean_llm_output(raw)
    assert result.startswith("@pytest.fixture")


def test_clean_keeps_class_first_line():
    raw = "class TestFoo:\n    def test_a(self):\n        pass"
    result = clean_llm_output(raw)
    assert result.startswith("class TestFoo")


# --- Combinaisons ---

def test_clean_markdown_and_intro():
    raw = "Voici les tests :\n```python\nimport pytest\n```"
    result = clean_llm_output(raw)
    assert result == "import pytest"


# --- Robustesse ---

def test_clean_empty_string():
    assert clean_llm_output("") == ""


def test_clean_only_whitespace():
    assert clean_llm_output("   \n\n   ") == ""


# --- ensure_module_import ---------------------------------------------------

from src.generator import ensure_module_import


def test_ensure_import_added_when_missing():
    tests = "def test_a():\n    assert module_under_test.add(1, 2) == 3"
    result = ensure_module_import(tests)
    assert result.startswith("import module_under_test\n")


def test_ensure_import_kept_when_present():
    tests = "import module_under_test\n\ndef test_a():\n    pass"
    assert ensure_module_import(tests) == tests


def test_ensure_import_kept_with_from_import():
    tests = "from module_under_test import add\n\ndef test_a():\n    pass"
    assert ensure_module_import(tests) == tests

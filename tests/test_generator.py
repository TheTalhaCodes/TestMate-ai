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

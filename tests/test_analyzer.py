import pytest

from src.analyzer import analyze_code


# --- Fonctions ---

def test_extract_simple_function():
    source = "def add(a, b):\n    return a + b"
    result = analyze_code(source)
    assert len(result["functions"]) == 1
    fn = result["functions"][0]
    assert fn["name"] == "add"
    assert fn["args"] == ["a", "b"]
    assert fn["returns"] is None


def test_extract_function_with_types():
    source = "def add(a: int, b: int) -> int:\n    return a + b"
    result = analyze_code(source)
    fn = result["functions"][0]
    assert fn["returns"] == "int"


def test_extract_function_with_docstring():
    source = 'def add(a, b):\n    """Add two numbers."""\n    return a + b'
    result = analyze_code(source)
    fn = result["functions"][0]
    assert fn["docstring"] == "Add two numbers."


def test_extract_multiple_functions():
    source = "def a():\n    pass\n\ndef b():\n    pass\n\ndef c():\n    pass"
    result = analyze_code(source)
    assert len(result["functions"]) == 3
    assert [f["name"] for f in result["functions"]] == ["a", "b", "c"]


def test_extract_function_lineno():
    source = "\n\ndef foo():\n    pass"
    result = analyze_code(source)
    assert result["functions"][0]["lineno"] == 3


# --- Classes ---

def test_extract_empty_class():
    source = "class Foo:\n    pass"
    result = analyze_code(source)
    assert len(result["classes"]) == 1
    assert result["classes"][0]["name"] == "Foo"
    assert result["classes"][0]["methods"] == []


def test_extract_class_with_methods():
    source = (
        "class Calculator:\n"
        "    def add(self, x):\n"
        "        return x\n"
        "    def reset(self):\n"
        "        pass\n"
    )
    result = analyze_code(source)
    cls = result["classes"][0]
    assert cls["name"] == "Calculator"
    assert len(cls["methods"]) == 2
    assert [m["name"] for m in cls["methods"]] == ["add", "reset"]


def test_extract_class_with_docstring():
    source = 'class Foo:\n    """A test class."""\n    pass'
    result = analyze_code(source)
    assert result["classes"][0]["docstring"] == "A test class."


# --- Imports ---

def test_extract_imports():
    source = "import os\nimport sys\nfrom pathlib import Path"
    result = analyze_code(source)
    assert len(result["imports"]) == 3
    assert "import os" in result["imports"]
    assert "from pathlib import Path" in result["imports"]


# --- Cas d'erreur ---

def test_invalid_syntax_raises():
    with pytest.raises(SyntaxError):
        analyze_code("def broken(:\n    pass")


def test_empty_source():
    result = analyze_code("")
    assert result["functions"] == []
    assert result["classes"] == []
    assert result["imports"] == []

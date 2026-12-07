from src.prompts import SYSTEM_PROMPT, build_user_prompt


def test_system_prompt_mentions_pytest():
    assert "pytest" in SYSTEM_PROMPT


def test_system_prompt_forbids_markdown():
    assert "markdown" in SYSTEM_PROMPT.lower()


def test_build_user_prompt_contains_source():
    source = "def add(a, b):\n    return a + b"
    analysis = {"functions": [], "classes": [], "imports": []}
    prompt = build_user_prompt(source, analysis)
    assert "def add(a, b)" in prompt


def test_build_user_prompt_contains_analysis():
    source = "def foo():\n    pass"
    analysis = {
        "functions": [
            {"name": "foo", "args": [], "returns": None, "docstring": None, "lineno": 1}
        ],
        "classes": [],
        "imports": [],
    }
    prompt = build_user_prompt(source, analysis)
    assert "foo" in prompt
    assert '"name": "foo"' in prompt


def test_build_user_prompt_mentions_test_file():
    prompt = build_user_prompt("x = 1", {"functions": [], "classes": [], "imports": []})
    assert "test_generated.py" in prompt
    assert "module_under_test" in prompt


def test_build_user_prompt_is_string():
    prompt = build_user_prompt("x = 1", {"functions": [], "classes": [], "imports": []})
    assert isinstance(prompt, str)
    assert len(prompt) > 100

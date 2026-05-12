#!/usr/bin/env python3
"""Tests for the search subcommand of generate-registry.py."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_script(*extra_args: str) -> subprocess.CompletedProcess:
    script = REPO_ROOT / "scripts" / "generate-registry.py"
    return subprocess.run(
        [sys.executable, str(script), *extra_args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


@pytest.fixture
def registry(tmp_path: Path):
    """Build a minimal plugins.json for search tests."""
    plugins = [
        {
            "id": "example-plugin",
            "name": "Example Plugin",
            "version": "0.1.0",
            "description": "An example plugin",
            "author": "gptme",
            "license": "MIT",
            "gptme_version": "0.27.0",
            "categories": ["utility"],
            "tags": ["example", "reference"],
            "hooks": ["TOOL_EXECUTE"],
        },
        {
            "id": "dev-tools",
            "name": "Dev Tools",
            "version": "1.0.0",
            "description": "Development helpers",
            "author": "test",
            "license": "MIT",
            "gptme_version": "0.28.0",
            "categories": ["dev", "utility"],
            "tags": ["lint", "format"],
            "hooks": ["TOOL_CONFIRM", "TOOL_EXECUTE"],
        },
        {
            "id": "ai-integration",
            "name": "AI Integration",
            "version": "2.0.0",
            "description": "LLM integration plugin",
            "author": "test",
            "license": "Apache-2.0",
            "gptme_version": "0.28.0",
            "categories": ["integration", "llm"],
            "tags": ["ai", "openai"],
            "hooks": ["MESSAGE_SEND", "CONVERSATION_LOAD"],
        },
    ]
    data = {
        "version": "1.0.0",
        "plugin_count": len(plugins),
        "plugins": plugins,
    }
    path = tmp_path / "test-registry.json"
    with open(path, "w") as fh:
        json.dump(data, fh, indent=2)
    return path


class TestSearchNoFilters:
    def test_returns_all_plugins(self, registry: Path):
        result = run_script("search", "--registry", str(registry))
        assert result.returncode == 0, result.stderr
        data = json.loads(result.stdout)
        assert data["count"] == 3
        assert {p["id"] for p in data["results"]} == {
            "example-plugin",
            "dev-tools",
            "ai-integration",
        }

    def test_query_reflects_empty_filters(self, registry: Path):
        result = run_script("search", "--registry", str(registry))
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["query"] == {"categories": [], "tags": [], "hooks": []}


class TestSearchByCategory:
    def test_single_category_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--category", "utility")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 2
        assert {p["id"] for p in data["results"]} == {"example-plugin", "dev-tools"}

    def test_multiple_categories_and_logic(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--category", "dev", "--category", "utility",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "dev-tools"

    def test_category_no_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--category", "tool")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 0
        assert data["results"] == []


class TestSearchByTag:
    def test_single_tag_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--tag", "ai")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "ai-integration"

    def test_multiple_tags_and_logic(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--tag", "lint", "--tag", "format",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "dev-tools"

    def test_tag_no_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--tag", "nonexistent")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 0


class TestSearchByHook:
    def test_single_hook_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--hook", "TOOL_EXECUTE")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 2
        assert {p["id"] for p in data["results"]} == {"example-plugin", "dev-tools"}

    def test_multiple_hooks_and_logic(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--hook", "TOOL_CONFIRM", "--hook", "TOOL_EXECUTE",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "dev-tools"

    def test_hook_no_match(self, registry: Path):
        result = run_script("search", "--registry", str(registry), "--hook", "CACHE_READ")
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 0


class TestSearchCombinedFilters:
    def test_category_and_tag(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--category", "utility", "--tag", "reference",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "example-plugin"

    def test_category_tag_hook_all(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--category", "dev",
            "--tag", "lint",
            "--hook", "TOOL_EXECUTE",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "dev-tools"

    def test_combined_no_match(self, registry: Path):
        result = run_script(
            "search", "--registry", str(registry),
            "--category", "utility", "--tag", "ai",
        )
        assert result.returncode == 0
        data = json.loads(result.stdout)
        assert data["count"] == 0


class TestSearchOutput:
    def test_stdout_default(self, registry: Path):
        result = run_script("search", "--registry", str(registry))
        assert result.returncode == 0
        # stdout should contain JSON, stderr should be empty
        data = json.loads(result.stdout)
        assert data["count"] == 3
        assert result.stderr == ""

    def test_output_file(self, registry: Path, tmp_path: Path):
        out = tmp_path / "results.json"
        result = run_script(
            "search", "--registry", str(registry),
            "--category", "llm",
            "--output", str(out),
        )
        assert result.returncode == 0
        assert out.exists()
        with open(out) as fh:
            data = json.load(fh)
        assert data["count"] == 1
        assert data["results"][0]["id"] == "ai-integration"
        assert "Wrote 1 result(s)" in result.stdout


class TestSearchErrors:
    def test_missing_registry(self, tmp_path: Path):
        missing = tmp_path / "does-not-exist.json"
        result = run_script("search", "--registry", str(missing))
        assert result.returncode == 1
        assert "not found" in result.stderr

    def test_invalid_registry_json(self, tmp_path: Path):
        bad = tmp_path / "bad.json"
        bad.write_text("not json")
        result = run_script("search", "--registry", str(bad))
        assert result.returncode == 1


class TestSearchWithRealRegistry:
    """Integration tests that exercise the real generate + search pipeline."""

    @pytest.fixture(autouse=True)
    def cleanup_plugins_json(self):
        yield
        generated = REPO_ROOT / "plugins.json"
        if generated.exists():
            generated.unlink()

    def test_generate_then_search_pipeline(self):
        # Generate
        gen = run_script("generate")
        assert gen.returncode == 0
        assert (REPO_ROOT / "plugins.json").exists()

        # Search by category
        search = run_script("search", "--category", "utility")
        assert search.returncode == 0
        data = json.loads(search.stdout)
        assert data["count"] >= 1
        ids = {p["id"] for p in data["results"]}
        assert "example-plugin" in ids

    def test_generate_then_search_by_tag(self):
        gen = run_script("generate")
        assert gen.returncode == 0

        search = run_script("search", "--tag", "example")
        assert search.returncode == 0
        data = json.loads(search.stdout)
        assert data["count"] >= 1
        assert any(p["id"] == "example-plugin" for p in data["results"])

    def test_generate_then_search_by_hook(self):
        gen = run_script("generate")
        assert gen.returncode == 0

        search = run_script("search", "--hook", "TOOL_EXECUTE")
        assert search.returncode == 0
        data = json.loads(search.stdout)
        assert data["count"] >= 1
        assert any(p["id"] == "example-plugin" for p in data["results"])

    def test_search_default_finds_plugins_json(self):
        gen = run_script("generate")
        assert gen.returncode == 0

        # No --registry flag — should default to plugins.json in repo root
        search = run_script("search")
        assert search.returncode == 0
        data = json.loads(search.stdout)
        assert data["count"] >= 1

#!/usr/bin/env python3
"""Tests for generate-registry.py."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_generate_registry(*extra_args: str) -> subprocess.CompletedProcess:
    script = REPO_ROOT / "scripts" / "generate-registry.py"
    # Prepend 'generate' when flags are passed so they reach the generate subparser.
    # Bare invocation (no args) still works via backward-compatible default.
    args = ["generate", *extra_args] if extra_args else []
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )


class TestGenerateRegistry:
    @pytest.fixture(autouse=True)
    def cleanup_plugins_json(self):
        """Remove generated plugins.json after each test."""
        yield
        generated = REPO_ROOT / "plugins.json"
        if generated.exists():
            generated.unlink()

    def test_generates_valid_json(self):
        result = run_generate_registry()
        assert result.returncode == 0, result.stderr

        generated = REPO_ROOT / "plugins.json"
        assert generated.exists()

        with open(generated) as fh:
            data = json.load(fh)

        assert "version" in data
        assert "plugin_count" in data
        assert "plugins" in data
        assert isinstance(data["plugins"], list)

    def test_example_plugin_included(self):
        result = run_generate_registry()
        assert result.returncode == 0

        with open(REPO_ROOT / "plugins.json") as fh:
            data = json.load(fh)

        ids = [p["id"] for p in data["plugins"]]
        assert "example-plugin" in ids

    def test_invalid_plugin_fails_validation(self, tmp_path: Path):
        # Create a temporary plugins dir with an invalid plugin.toml
        invalid_plugins_dir = tmp_path / "invalid-plugins"
        invalid_plugins_dir.mkdir()
        (invalid_plugins_dir / "plugin.toml").write_text(
            'id = "bad-id-has-UPPERCASE"\n'
            'name = "Bad Plugin"\n'
            'version = "0.1.0"\n'
            'description = "This should fail validation."\n'
            'author = "test"\n'
            'license = "MIT"\n'
            'gptme_version = "0.27.0"\n'
        )

        result = run_generate_registry(
            "--plugins-dir", str(invalid_plugins_dir),
            "--output", str(tmp_path / "out.json"),
        )
        assert result.returncode != 0
        assert "bad-id-has-UPPERCASE" in result.stderr or "does not match" in result.stderr

    def test_empty_plugins_dir(self, tmp_path: Path):
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()

        result = run_generate_registry(
            "--plugins-dir", str(empty_dir),
            "--output", str(tmp_path / "out.json"),
        )
        assert result.returncode == 0
        assert "warning: no plugin.toml files found" in result.stderr

        with open(tmp_path / "out.json") as fh:
            data = json.load(fh)
        assert data["plugin_count"] == 0
        assert data["plugins"] == []

    def test_custom_output_path(self, tmp_path: Path):
        custom_output = tmp_path / "custom.json"
        result = run_generate_registry(
            "--output", str(custom_output),
        )
        assert result.returncode == 0
        assert custom_output.exists()

    def test_example_plugin_schema_compliance(self):
        result = run_generate_registry()
        assert result.returncode == 0

        with open(REPO_ROOT / "plugins.json") as fh:
            data = json.load(fh)

        example = next(p for p in data["plugins"] if p["id"] == "example-plugin")
        assert example["name"] == "Example Plugin"
        assert example["version"] == "0.1.0"
        assert example["author"] == "gptme"
        assert example["license"] == "MIT"
        assert example["gptme_version"] == "0.27.0"
        assert example["categories"] == ["utility"]
        assert example["tags"] == ["example", "reference"]
        assert example["hooks"] == ["TOOL_EXECUTE"]

#!/usr/bin/env python3
"""Generate plugins.json from plugin.toml files in the registry.

Usage:
    python3 scripts/generate-registry.py [generate] [--output path]
    python3 scripts/generate-registry.py search [--category CAT ...] [--tag TAG ...] [--hook HOOK ...] [--registry path] [--output path]

Commands:
    generate        Walk plugins/ and write plugins.json (default if no command given).
    search          Search the registry with filters and print structured JSON results.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from typing import Any

try:
    import tomli as tomllib
except ImportError:
    import tomllib

try:
    import jsonschema
except ImportError:
    jsonschema = None


def load_schema(schema_path: Path) -> dict:
    with open(schema_path, "r") as fh:
        return json.load(fh)


def discover_plugins(plugins_dir: Path) -> list[Path]:
    """Return paths to all plugin.toml files under plugins_dir."""
    return sorted(plugins_dir.rglob("plugin.toml"))


def parse_plugin(toml_path: Path) -> dict:
    with open(toml_path, "rb") as fh:
        return tomllib.load(fh)


def validate_against_schema(plugin: dict, schema: dict, toml_path: Path) -> None:
    if jsonschema is None:
        print("warning: jsonschema not installed; skipping schema validation", file=sys.stderr)
        return
    try:
        jsonschema.validate(instance=plugin, schema=schema)
    except jsonschema.ValidationError as exc:
        print(f"error: {toml_path}: {exc.message}", file=sys.stderr)
        raise SystemExit(1)


def generate_registry(plugins_dir: Path, schema: dict) -> dict:
    toml_paths = discover_plugins(plugins_dir)
    if not toml_paths:
        print("warning: no plugin.toml files found", file=sys.stderr)

    plugins = []
    for toml_path in toml_paths:
        plugin = parse_plugin(toml_path)
        validate_against_schema(plugin, schema, toml_path)
        plugins.append(plugin)

    return {
        "version": "1.0.0",
        "generated_at": "",
        "plugin_count": len(plugins),
        "plugins": plugins,
    }


def _plugin_matches_filters(
    plugin: dict,
    categories: list[str],
    tags: list[str],
    hooks: list[str],
) -> bool:
    """Return True if plugin matches all specified filters (AND logic)."""
    plugin_categories = set(plugin.get("categories") or [])
    plugin_tags = set(plugin.get("tags") or [])
    plugin_hooks = set(plugin.get("hooks") or [])

    if categories and not set(categories).issubset(plugin_categories):
        return False
    if tags and not set(tags).issubset(plugin_tags):
        return False
    if hooks and not set(hooks).issubset(plugin_hooks):
        return False
    return True


def search_registry(
    registry: dict,
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    hooks: list[str] | None = None,
) -> dict:
    """Filter registry plugins and return structured search results."""
    categories = categories or []
    tags = tags or []
    hooks = hooks or []

    results = [
        plugin
        for plugin in registry.get("plugins", [])
        if _plugin_matches_filters(plugin, categories, tags, hooks)
    ]

    return {
        "query": {
            "categories": categories,
            "tags": tags,
            "hooks": hooks,
        },
        "results": results,
        "count": len(results),
    }


def _resolve_path(repo_root: Path, arg: str | None, default: str) -> Path:
    path = Path(arg) if arg else Path(default)
    if not path.is_absolute():
        path = repo_root / path
    return path


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate and search the gptme plugin registry"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # generate command (also the default behavior)
    gen_parser = subparsers.add_parser(
        "generate", help="Generate plugins.json from plugin.toml files"
    )
    gen_parser.add_argument(
        "--output",
        default="plugins.json",
        help="Output path for generated registry (default: plugins.json)",
    )
    gen_parser.add_argument(
        "--plugins-dir",
        default="plugins",
        help="Directory containing plugin subdirectories (default: plugins)",
    )
    gen_parser.add_argument(
        "--schema",
        default="schema/plugin.toml.json",
        help="Path to JSON schema (default: schema/plugin.toml.json)",
    )

    # search command
    search_parser = subparsers.add_parser(
        "search", help="Search the plugin registry with filters"
    )
    search_parser.add_argument(
        "--registry",
        default="plugins.json",
        help="Path to plugins.json (default: plugins.json)",
    )
    search_parser.add_argument(
        "--category",
        action="append",
        default=[],
        help="Filter by category (can be given multiple times)",
    )
    search_parser.add_argument(
        "--tag",
        action="append",
        default=[],
        help="Filter by tag (can be given multiple times)",
    )
    search_parser.add_argument(
        "--hook",
        action="append",
        default=[],
        help="Filter by hook (can be given multiple times)",
    )
    search_parser.add_argument(
        "--output",
        default=None,
        help="Output path for search results (default: stdout)",
    )

    return parser


def _cmd_generate(args: argparse.Namespace, repo_root: Path) -> int:
    plugins_dir = _resolve_path(repo_root, args.plugins_dir, "plugins")
    schema_path = _resolve_path(repo_root, args.schema, "schema/plugin.toml.json")
    output_path = _resolve_path(repo_root, args.output, "plugins.json")

    if not schema_path.exists():
        print(f"error: schema not found: {schema_path}", file=sys.stderr)
        return 1

    schema = load_schema(schema_path)
    registry = generate_registry(plugins_dir, schema)
    registry["generated_at"] = (
        # Use a deterministic placeholder for tests; real CI can override
        "DETERMINISTIC_PLACEHOLDER"
        if "PYTEST_CURRENT_TEST" in os.environ
        else ""
    )

    with open(output_path, "w") as fh:
        json.dump(registry, fh, indent=2)
        fh.write("\n")

    print(f"Generated {output_path} with {registry['plugin_count']} plugin(s)")
    return 0


def _cmd_search(args: argparse.Namespace, repo_root: Path) -> int:
    registry_path = _resolve_path(repo_root, args.registry, "plugins.json")

    if not registry_path.exists():
        print(f"error: registry not found: {registry_path}", file=sys.stderr)
        return 1

    with open(registry_path, "r") as fh:
        registry = json.load(fh)

    result = search_registry(
        registry,
        categories=args.category,
        tags=args.tag,
        hooks=args.hook,
    )

    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        output_path = _resolve_path(repo_root, args.output, args.output)
        with open(output_path, "w") as fh:
            fh.write(output)
        print(f"Wrote {result['count']} result(s) to {output_path}")
    else:
        sys.stdout.write(output)

    return 0


def main() -> int:
    parser = _build_parser()
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    command: str | None = args.command
    # Default to generate for backward compatibility when no subcommand is given
    if command is None:
        command = "generate"
        # Ensure generate-subparser defaults exist when falling back.
        for attr, default in (
            ("plugins_dir", "plugins"),
            ("output", None),
            ("schema", "schema/plugin.toml.json"),
        ):
            if not hasattr(args, attr):
                setattr(args, attr, default)

    if command == "generate":
        return _cmd_generate(args, repo_root)
    elif command == "search":
        return _cmd_search(args, repo_root)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

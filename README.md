# gptme-plugin-registry

Central registry for [gptme](https://github.com/gptme/gptme) plugins. Provides metadata, indexing, and discovery for third-party plugins.

## Purpose

The registry stores canonical metadata about plugins compatible with the gptme agent framework. It enables:

- **Plugin discovery** — Browse available plugins by category or capability
- **Dependency resolution** — Validate plugin compatibility with gptme versions
- **Indexing** — Provide a machine-readable index for tooling

## Plugin Metadata Format

Each plugin is defined by a `plugin.toml` file following the schema in [`schema/plugin.toml.json`](schema/plugin.toml.json).

See [`plugins/example-plugin/`](plugins/example-plugin/) for a reference implementation.

## Contributing

To register a new plugin, open a pull request that adds a `plugins/<plugin-name>/plugin.toml` and `plugins/<plugin-name>/README.md`.

## Registry API

The `index.json` file at the repository root is regenerated automatically and provides a machine-readable listing of all registered plugins.

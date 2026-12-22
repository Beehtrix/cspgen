# cspgen

> [!NOTE]
> **Public alpha (`v0.1.0`).** This repository was extracted to enable public issue tracking, CI, and clean VM testing. Documentation, packaging, and catalog hosting are actively being refined via GitHub Issues. For the authoritative live CLI contracts, use `python3 -m cspgen --help` and `python3 -m cspgen --schema`.

## Quick Start

Install in editable mode (v0.1.0 dispatches CLI subcommands from the repository tree):

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

# Inspect CLI manifest and run offline health check
.venv/bin/python -m cspgen --help
.venv/bin/python -m cspgen --schema
.venv/bin/python -m cspgen doctor

# Static checks and offline test suite
make check
.venv/bin/python -m pytest
```

## Docs & License

- Documentation lives under `docs/` (being refreshed incrementally after `v0.1.0`).
- Licensed under the [MIT License](LICENSE).

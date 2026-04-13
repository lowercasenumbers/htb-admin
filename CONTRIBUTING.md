# Contributing

## Getting started

```bash
git clone https://gitlab.com/lowercasenumbers/htb-admin
cd htb-admin
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Running tests

```bash
python -m pytest
```

Tests use `tmp_path` fixtures and do not require a live HackTheBox account.

## Code style

This project uses [ruff](https://docs.astral.sh/ruff/) for linting and [black](https://black.readthedocs.io/) for formatting.

```bash
ruff check src/
black src/ tests/
```

## Submitting changes

1. Fork the repository on GitLab.
2. Create a branch from `main` — use a descriptive name (`fix/hosts-atomicity`, `feat/json-output`).
3. Write tests for any new behaviour.
4. Ensure `pytest` passes cleanly.
5. Open a merge request against `main`.

## Sensitive information

Never commit API tokens, `.ovpn` files, or personal config. The `.gitignore` blocks common config file extensions, but double-check with `git diff --cached` before committing.

## Reporting bugs

Open an issue at <https://gitlab.com/lowercasenumbers/htb-admin/issues>. See [SECURITY.md](SECURITY.md) for vulnerabilities.

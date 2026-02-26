# morb-fetch Code Review

## Scope and method
This review is based on static analysis of the repository code and docs. I could not run tests in this environment because neither `pytest` nor `uv` is available in PATH.

## Findings (ordered by severity)

### 1. Broken package CLI entrypoint (Blocker)
- Location: `pyproject.toml:36`, `src/morb_fetch/__init__.py:1`
- Problem: The console script is configured as `morb-fetch = "morb_fetch:main"`, but `main` is not defined/exported in `morb_fetch`.
- Impact: Installed CLI command `morb-fetch` will fail at runtime.
- Recommendation: Point the entrypoint to a real function (for example `morb_fetch.__main__:main`) and refactor `__main__.py` into a callable `main()`.

### 2. Config-dependent downloader paths are frozen at import time (High)
- Location: `src/morb_fetch/toolkits/pymor.py:22`, `src/morb_fetch/toolkits/mmess.py:17`, `src/morb_fetch/toolkits/morlab.py:14`, `src/morb_fetch/bindings/tectonic.py:24`, `src/morb_fetch/bindings/tectonic.py:124`
- Problem: `download_path = get_config().<...>` is evaluated when modules/classes are imported, not when download is requested.
- Impact: If config changes later (env var or `clear_config()` + reload), downloaders can keep stale paths.
- Recommendation: Resolve config lazily inside `retrieve_version()` (or a classmethod/property) instead of class-level constants.

### 3. Size parser and type contract are inconsistent (High)
- Location: `src/morb_fetch/_types.py:26`, `src/morb_fetch/utils.py:33`
- Problem: `HumanFileSize` accepts `TB`/`TIB`, but `parse_human_size` only handles up to `GB`/`GIB`.
- Impact: Valid config values like `1TB` pass validation but fail at runtime during retrieval.
- Recommendation: Extend parser units to include `TB` and `TIB` (or narrow the regex to match supported units only).

### 4. Logging setup can duplicate handlers (High)
- Location: `src/morb_fetch/__init__.py:9`, `src/morb_fetch/utils.py:50`
- Problem: `setup_logging()` unconditionally adds a `RichHandler` on import.
- Impact: Re-import/reload scenarios can produce repeated log lines.
- Recommendation: Guard with `if not logger.handlers:` or deduplicate by handler type before adding.

### 5. `Example.__getitem__` hides missing keys (Medium)
- Location: `src/morb_fetch/examples/example.py:84`
- Problem: For dict-based `self.data`, missing keys are returned as `None` via `dict.get`, not raised.
- Impact: Silent failures and harder debugging when matrix keys are misspelled.
- Recommendation: Use explicit membership check and raise `KeyError` for absent keys.

### 6. CLI validation relies on `assert` for user input (Medium)
- Location: `src/morb_fetch/__main__.py:93`
- Problem: CLI input validation for `--delete-config` uses `assert`, which can be stripped with optimized Python (`-O`) and gives poor UX (`AssertionError`).
- Impact: Non-deterministic validation behavior and unclear error messages.
- Recommendation: Replace with explicit validation and `parser.error(...)`.

### 7. `create_config` does not ensure target directory exists (Medium)
- Location: `src/morb_fetch/config.py:172`
- Problem: File write assumes parent directory exists.
- Impact: `--create-config /new/path` can fail with `FileNotFoundError`.
- Recommendation: Call `yaml_path.parent.mkdir(parents=True, exist_ok=True)` before writing.

### 8. Tectonic/Biber downloads skip integrity verification (Medium)
- Location: `src/morb_fetch/bindings/tectonic.py:93`, `src/morb_fetch/bindings/tectonic.py:155`
- Problem: `pooch.retrieve(..., known_hash=None)` disables hash checking.
- Impact: Reduced supply-chain integrity guarantees for executable downloads.
- Recommendation: Maintain per-version checksums and pass `known_hash`.

### 9. Tectonic/Biber version handling is inconsistent (Medium)
- Location: `src/morb_fetch/bindings/tectonic.py:35`, `src/morb_fetch/bindings/tectonic.py:135`
- Problem: Unlike toolkit downloaders, these methods do not reject unsupported versions upfront.
- Impact: Users get late network/404 failures instead of immediate validation errors.
- Recommendation: Add explicit version check against `registry`.

### 10. Tests are integration-heavy and brittle (Medium)
- Location: `tests/test_examples.py:7`, `tests/test_examples.py:20`, `tests/test_examples.py:46`
- Problem: Tests depend on live remote data and fixed schema width (`== 50`), and the matrix test is empty.
- Impact: Flaky CI and weak regression protection around retrieval/parsing behaviors.
- Recommendation: Add mocked network tests, schema-tolerant assertions, and complete `test_example_matrices`.

## What the code does

`morb-fetch` is a Python library that:
- Loads configuration from defaults, YAML, and environment variables (`src/morb_fetch/config.py`).
- Retrieves an example index CSV from MOR server/cache and exposes lookup by benchmark ID (`src/morb_fetch/examples/database.py`).
- Fetches example `.mat` payloads (prefer Zenodo link, fallback server path), verifies by hash, then loads matrices with `pymatreader` (`src/morb_fetch/examples/example.py`).
- Downloads toolkit archives (MORLAB, M-MESS, pyMOR from Zenodo DOI metadata) and Tectonic/Biber binaries (`src/morb_fetch/toolkits/*`, `src/morb_fetch/bindings/tectonic.py`).
- Provides a `python -m morb_fetch` CLI for config file management (`src/morb_fetch/__main__.py`).

## How it is implemented

### Configuration model
- `Settings` extends `BaseSettings` with typed fields and custom source priority.
- Effective source order: defaults < YAML file < environment variables.
- Config file discovery uses `MORBFETCH_CONFIG_FILE`, else local `morb_fetch.config.yaml`, else user config dir.

### Data path
- `Database` ensures cache directory, reads cached CSV if present, otherwise downloads with `pooch.retrieve` + hash check.
- `lookup(id)` filters a Polars DataFrame and returns one metadata row as dict.
- `Example.retrieve()` builds the expected `.mat` filename from metadata, enforces optional `max_filesize`, downloads via `pooch`, and loads MAT contents.

### Toolkit/binary path
- Toolkit classes use class registries mapping version -> DOI.
- Generic Zenodo download path uses `pooch.create(...).load_registry_from_doi()` then `fetch` + unzip.
- pyMOR has custom postprocessing to normalize extracted folder names.
- Tectonic/Biber are downloaded from release URLs assembled from platform details.

## Current pitfalls and risks summary
- Packaging/CLI usability is currently blocked by the missing script target.
- Mutable runtime config and singleton patterns are mixed with import-time constants, which can cause stale behavior.
- Error-handling and validation are uneven across modules (explicit checks in some places, implicit failures in others).
- Test coverage does not yet protect the most failure-prone paths (remote I/O, schema drift, matrix loading).

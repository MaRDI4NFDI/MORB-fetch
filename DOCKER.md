# Docker test environment for morb-fetch

This containerized setup runs:
- the project test suite
- the README demo script (`demos/steel_profile.py`)

## Build image

```bash
docker build -t morb-fetch-test .
```

## Optional: Docker Compose wrapper

`compose.yaml` wraps the same image and scripts. Existing `docker run` commands remain supported.
For one-off commands, use `docker compose run --rm ...` to avoid stopped one-off containers.

```bash
docker compose build
```

Run tests + README demo:

```bash
docker compose run --rm test
```

Run all demos:

```bash
docker compose run --rm test-all
```

Run README demo with SPARQL index:

```bash
docker compose run --rm demo-sparql
```

Compare CSV and SPARQL index backends:

```bash
docker compose run --rm compare-index
```

If you already have one-off leftovers (orphan warning), clean them with:

```bash
docker compose down --remove-orphans
```

## Run tests + README demo

```bash
docker run --rm -it morb-fetch-test bash -lc "scripts/docker-test.sh"
```

## Run all demos as well

```bash
docker run --rm -it -e RUN_ALL_DEMOS=1 morb-fetch-test bash -lc "scripts/docker-test.sh"
```

## Notes

- Some tests and demos require network access to download MOR data/toolkits.
- Downloaded cache defaults to the container user's cache location.
- To persist cache across runs, mount a volume, e.g.:

```bash
docker run --rm -it \
  -v "$HOME/.cache/morb:/root/.cache/morb" \
  morb-fetch-test bash -lc "scripts/docker-test.sh"
```

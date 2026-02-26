# Docker test environment for morb-fetch

This containerized setup runs:
- the project test suite
- the README demo script (`demos/steel_profile.py`)

## Build image

```bash
docker build -t morb-fetch-test .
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

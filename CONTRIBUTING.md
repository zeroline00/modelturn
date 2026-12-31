# Contributing

Issues and pull requests are welcome, in English or Korean.

```bash
uv run pytest
```

- Tests use real processes and locks in a temporary `MODELTURN_DIR`. Add one for any change in
  behavior.
- No runtime dependencies.
- Out of scope for now: a server or job queue, measuring memory, Windows, unloading models.
  Please open an issue before working on any of these.

## Releases

Start commit messages with `feat:` or `fix:` (add `!` for a breaking change). release-please keeps a release pull request up to date; merging it publishes the release.

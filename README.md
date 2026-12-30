# modelturn

**Take turns on one machine's memory.** Image generation runs alone; local LLM calls share.

[한국어](README.ko.md)

On a Mac, the GPU and CPU use the same memory. An image generator that needs most of it and
an LLM loaded in Ollama will happily start at the same time, and then everything swaps.
`modelturn` makes them take turns. It is a small file lock, not a server.

```bash
modelturn run --exclusive -- mflux-generate-z-image-turbo --prompt "a lighthouse"   # runs alone
modelturn run --shared -- python summarize.py                         # runs with other shared jobs
modelturn status                                                      # who runs, who waits
```

## Install

```bash
uv tool install git+https://github.com/zeroline00/modelturn
```

Python 3.10+, no dependencies. macOS and Linux (it uses `flock`; Windows is not supported).

## Python

```python
from modelturn import TurnTimeout, turn

try:
    with turn(exclusive=True, wait=900, label="thumbnail"):
        generate_image()
except TurnTimeout:
    print("busy, trying again on the next run")
```

## How it works

- **Shared and exclusive.** Any number of shared jobs run together. An exclusive job runs alone.
- **Waiting exclusive jobs go first.** While one waits, new shared jobs stand back. Without this,
  a steady stream of short LLM calls can starve the image job forever.
- **Nothing to clean up.** Every mark is an `flock`, so the kernel releases it when a process
  dies, even with `kill -9`.
- **Killing the wrapper is safe.** The command inherits the lock. If only `modelturn` is killed,
  the turn stays taken until the command itself exits, because it is still using the memory.

| Option | Meaning |
| --- | --- |
| `-x`, `--exclusive` / `-s`, `--shared` | required, pick one |
| `--wait SECONDS` | give up after this long (default 900, `0` tries once) |
| `--label NAME` | name shown in `status` and the log (default: command name) |
| `--dir PATH` | lock directory (default `$MODELTURN_DIR` or `~/.cache/modelturn`) |

`run` returns the command's own exit code, or `75` if no turn became free, `127` if the command
was not found, and `126` if it could not be executed.

Jobs only see each other if they use the same directory. Each turn adds one line to
`turns.log` there: time, pid, label, mode, seconds waited, seconds held, result. Command
arguments are never logged.

## Limits

- It is cooperative: a program that does not use `modelturn` is not held back.
- It does not measure memory. You decide which jobs are exclusive.
- Do not nest turns. A job holding a shared turn that asks for another one can deadlock with a
  waiting exclusive job until the timeout.
- Back-to-back exclusive jobs hold shared jobs back, and there is no ordering between waiting
  exclusive jobs.
- Unloading models is up to you. An idle model that Ollama keeps loaded still uses memory.

## Similar tools

[ramroom](https://github.com/mcpware/ramroom) queues coding-agent jobs by how much RAM each one
is expected to need, so several can run side by side if they fit. Use it if you want memory-based
admission. `modelturn` does not measure memory: you mark a job as exclusive or shared, and a
waiting exclusive job goes first.

## Where it comes from

The idea has been running in an earlier form on one 24 GB Mac that hosts several scheduled
jobs (Ollama models and an image generator that peaks around 18.7 GB). Over its first 3½ days
of logging, that predecessor handled 10,696 turns: 17 waited more than 5 seconds (91 s on
average, 301 s at most) and 1 timed out. These numbers are from the predecessor, not from a
benchmark of this package.

## License

MIT

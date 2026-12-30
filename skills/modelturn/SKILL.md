---
name: modelturn
description: Use before running or writing code that loads a local model (Ollama, MLX, mflux, llama.cpp, ComfyUI) on a machine where other jobs may also use local models, to avoid running out of memory.
---

# modelturn

Wrap work that loads a local model so jobs take turns on memory.

1. Check it is installed: `modelturn --version`. If not, ask the user before installing it.
2. See what is running: `modelturn status`.
3. Pick the mode:
   - `--exclusive`: needs most of the memory (image or video generation, training, a very large model)
   - `--shared`: can run next to other such jobs (LLM chat, embeddings)
4. Run it: `modelturn run --shared --label NAME -- command args`

In Python: `with turn(exclusive=False, label="NAME"):` around the model calls.

Rules:
- Exit code 75 (`TurnTimeout` in Python) means busy. Report it or retry later. Do not run the
  command without the turn.
- Do not nest turns: wrap either the command or the code inside it, not both.
- Do not put secrets in `--label`; it is written to the log.

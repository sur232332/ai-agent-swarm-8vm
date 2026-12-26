# AI Agent Swarm: 8 VMs on GitHub Actions

One command starts 8 parallel `ubuntu-latest` runners and downloads what they made.

```bash
gh secret set GEMINI_API_KEY          # once
./run_swarm.sh 3d_gen "classic Lada sedan, dark red"
./run_swarm.sh --download <run-id>    # fetch an earlier run
```

| Mode | What each VM does | Without the key |
| --- | --- | --- |
| `3d_gen` | A car variant built with [carKit](https://github.com/octopodas/carKit) (MIT, commit pinned in `carkit.ref`, game rules in `scripts/carkit_game.py`), any other object with a Gemini-written Blender script, or TripoSR when the prompt contains an image URL. GLB LOD0 (max 38,000 triangles), LOD1, preview | Cars and image URLs work |
| `video_render` | Script, CPU voice (NeuTTS with an `HF_TOKEN` secret, otherwise Piper), auto-editor, Remotion + Babylon.js, FFmpeg at -14 LUFS. Odd VMs 9:16, even VMs 16:9 | Reads your prompt aloud |
| `multi_agent_code` | Architect, then coder and tester in separate git worktrees, merge, pytest, up to 3 fix rounds. T-Zero compresses repository context. Add `repo:owner/name` to work on a public repository | Needs the key |
| `noca_test` | NVIDIA NOCA controllers on Xvfb, on free ports only; then the NOCA agent does your task | Controller test only |

The Gemini model is `gemini-2.5-flash`; if Google has retired it, `scripts/gemini.py` moves to the next one.
This repository is public, so prompts, logs and artifacts are visible to others. Do not put private data in a prompt.

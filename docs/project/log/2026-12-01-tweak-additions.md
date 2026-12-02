# Tweak additions: per-game tweaks, VRR, the platform clock fix, the X3D check

- Why: Melvin (2026-12-01 17:18), on the safety review's two open items: "Lets build both, i
  can run the trace". The review's new features, each restored exactly, and a kit for the
  registry trace on the dev PC.
- Changed: `frametrace/tweaks.py`:
  - `vrr_optimize` (VRR for DX11 games without it).
  - `platform_clock`, a fix that deletes a forced `useplatformclock` / `useplatformtick`
    (`BootRemoved`; never forced, never in a preset).
  - Per-game tweaks (`GameTweak`, `GAME_TWEAKS`: `game_fso`, the Compatibility tab's
    fullscreen-optimizations flag through `RegToken`; `game_gpu`, the per-app GPU preference),
    bound to an exe (`game_fso@<exe>`, found again by `tweaks.find`).
  - A GPU count for the gates (`Machine.gpus` through DXGI; gate `one_gpu`).
  - The read-only `x3d_check` (Balanced plan, Game Mode, Xbox Game Bar, `amd3dvcacheSvc`),
    and `reg_subkeys` and `service_running` in the backend.
  - `RegPair` restores only its own pair, so `windowed_optimizations` and `vrr_optimize`
    restore in any order (this settles #44's whole-string point).
- Changed, elsewhere:
  - Captures record their game's `game_fso` and `game_gpu` in `system.tweaks` (no path), so
    such runs are named and kept out of baselines.
  - The window: the X3D check panel, a Per game panel for the six newest captured games, and
    an In Windows Settings panel pointing to the Do Not Disturb game rule (not switched: no
    documented value to restore).
  - `tools/registry_reads.py` scans Windows' files for the four retired values.
  - `window_shots` adds `tweaks-x3d` and `tweaks-games`.
- Docs: `docs/project/system-tweaks.md` ("Additions", "Registry reads", Data, Not checked,
  Follow-ups), the design model and components.md (section 51), AGENTS.md, PRIVACY.md and
  `docs/data.md` (the per-game states), README unchanged.
- Checked: `pytest` 249 pass, 29 skip; with `xvfb-run` on Python 3.12 (Tk) 271 pass, 7 skip;
  `ruff check .` clean.
  The new views seen in `tools/window_shots.py`, dark and light. hue's validator passes (0 findings).
  On Windows: CI only (hardware detection with the GPU count, and the X3D probes, both
  read-only); the dev PC: no.
- Open: the Windows checks in the PR, and Melvin's registry trace.
- Review (Claude's PR task, 2026-12-01): the GPU count's comment now says it counts DXGI's
  hardware adapters; the X3D check no longer says the AMD service isn't installed when Windows
  only wouldn't say (`service_running` returns None for both).

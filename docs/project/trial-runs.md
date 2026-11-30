# Trial runs: how Melvin benchmarks

Which test to run comes from the daily improvement report (`docs/reports/`, its TODAY line and
test list). This doc is how to run one so the pair counts in `tools/aggregate.py`.

## Before each session

- Discord's Hardware Acceleration off (Settings > Advanced), or Discord quit.
- Close the Grok Bot window (it draws ~224 frames/s).
- Sharing on in Frametrace.
- CS2: load the benchmark map (FPSfrequency's FPS Benchmark workshop map, tag
  "Dust Benchmark"); throw away the first pass after loading.

## How to capture

- Benchmark tag set in the rail (the same tag for both sides).
- Manual length; press the hotkey on the same cue at the start and the end.
- CS2 at 1920 × 1440 (4:3) on the 2560 × 1440 monitor, as the counted Dust pairs are.
- Two runs per side, bundled (drag one run onto the other); one setting changed between the
  bundles; back to the baseline after each change. Re-baseline every ~5 captures.
- Label each setup with what changed ("Base", "Particles High"). Use Copy comparison so the
  settings diff travels with the prompt.

Never test CS2 Dynamic Shadows "Sun Only", Global Shadow Quality "Low" or Boost Player Contrast
off as advice candidates.

## After

- Next morning: the digest (first step of Ari's chain) lists the new pairs; the aggregate PR adds
  counted ones to the community table; the improvement report's follow-up checks them off.
- FH6 runs wait for the ForzaTech settings reader: without settings read on both runs, no pair
  is comparable.

## History

- 2026-11-27: 0 usable pairs (that day's runs changed Discord, not in-game settings).
- 2026-11-28: the first 3 usable pairs, Dust Benchmark (High Dynamic Range Quality →
  Performance +3.0% avg; Global Shadow Quality Medium → Low +3.2%, Low → Medium −3.3%).
- 2026-11-30: 8 usable pairs, Dust Benchmark: Particle, MSAA and AO one at a time and Global
  Shadow Quality Medium ↔ High added (MSAA 2X → 4X −4.9% avg; `videocfg_particle_detail` 0 → 2
  −2.5%, CPU-side 1% low −10.2%; `videocfg_ao_detail` 0 → 3 −2.1%; Medium → High −3.4%, High →
  Medium +3.5%). In the CS2 skill's community table since PR #32.
- The skill's old run plan (Particle, MSAA, AO, Global Shadow Quality, Model/Texture, Shader,
  Texture Filtering, HDR/FSR) is in `skills/frametrace-cs2/SKILL.md` under "Not measured yet";
  the report picks from it.

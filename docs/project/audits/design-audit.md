# Design audit

Five stages, each recorded here before anything is fixed. Stage 1 audits the design system
itself (`design/frametrace-design/`). Later stages take the window and the other surfaces.

## Stage 1: the design system (2026-11-30)

Branch `fix/design-audit` from `main` at `3a2d7e1`. Nothing was changed; this section only
records findings.

### Method

- Rules: hue (github.com/dominikmartn/hue, cloned at `../hue`): `SKILL.md`, Phase 14 and
  section 3 "Quality Standards"; Frametrace's own principles (`SKILL.md` section 1, numbered 1
  to 7) and `AGENTS.md` sections 3 and 6.
- Validator: `node ../hue/scripts/validate.mjs design/frametrace-design`.
- Contrast: WCAG 2.1 ratios computed for every text and status token on `background`,
  `surface1`, `surface2` and `surface3` in both modes.
- Values: every hex, rgba, px size, radius, font size, tracking and duration in `tokens.md`,
  `components.md`, `platform-mapping.md` and the four HTML proofs, compared with
  `design-model.yaml`.
- Left out on purpose: values that come from hue's own templates (the floating Light/Dark bar
  in all four proofs, the component library's `.cl-*` frame, hue's 128 px landing hero
  padding), and 0 in the spacing and radii primitives (hue's own sharp-brand example keeps it).
- Paths in the table are relative to `design/frametrace-design/` unless they start with a repo
  folder (`AGENTS.md`, `frametrace/`). In Evidence and Proposed fix, `tokens.md`,
  `components.md` and `platform-mapping.md` mean the files in `references/`, and a bare `:n` is
  a line in the file named last in the same cell.

### Validator

`validate.mjs`: **PASS. 0 ERROR, 0 WARN, 0 SKIP.** Its contrast check only covers `text1` and
`text2` on `background`, which is why it passes while S1-02 to S1-05 fail.

### What passed

- Principles: 7, each one falsifiable (hue asks for 5 to 7).
- Anti-patterns: 12, each starting with "No" (hue asks for 8 to 12).
- Type scale: all 7 canonical tokens (display, heading, subheading, body, body-sm, caption,
  label) with size, line height, tracking, weight and use, in the model (`design-model.yaml:150-156`)
  and `references/tokens.md:94-100`; Tailwind carries them too.
- Semantic colours: `--bg`, `--border-visible`, `--accent-subtle` and `--success-bg`,
  `--warning-bg`, `--error-bg` are emitted in `:root`, the light media block, the
  `[data-theme="light"]` block and Tk's `DARK`/`LIGHT`. Exceptions in S1-46.
- Every hex colour in the three references and the four proofs exists in the model.
- `text1` and `text2` reach 4.5:1 on every surface in both modes (lowest: dark `text2` on
  `surface3`, 4.64:1).
- Neutral, cyan, magenta and status primitives are all referenced by a token.

### Findings

Severity: P1 visible break or contrast fail, P2 drift, P3 docs gap.

| ID | Where (file:line) | Rule broken | Evidence | Severity | Proposed fix |
|---|---|---|---|---|---|
| S1-01 | `references/platform-mapping.md:309`; `design-model.yaml:88`, `:245` | hue section 3, Colors (4.5:1); hue Phase 8 (every value from the model) | The Tk sample maps the primary button's hover to `accent_hover`. In light mode that token is brass #5E4800 (brand.800, meant for accent text), so the yellow button turns dark brown under #141413 text: 2.11:1. The model says the hover is brand.400 in both modes, and the proofs follow it (`var(--brand-400)`: `preview.html:191`, `landing-page.html:114`, `component-library.html:171`). The app copies the Tk sample (`frametrace/instruments.py:135`, `frametrace/theme.py:41`), so Start capture and Copy report go dark on hover in light mode. | P1 | Add mode-fixed tokens `trace_hover` {brand.400} and `trace_pressed` {brand.600}; point `button_primary`, the Tk sample and the proofs at them. Keep `accent_hover` for brass text only. The app follows in its stage. |
| S1-02 | `design-model.yaml:62`, `:85` (text3) with `:56`, `:79` (surface2) and `:57`, `:80` (surface3); `references/components.md:778`, `:782-788`, `:908` | hue section 3, Colors (4.5:1 body); `AGENTS.md:204` (a label someone reads is text3 or stronger, WCAG AA) | `text3` on `surface2`: dark 4.45:1, light 4.35:1. On `surface3`: dark 3.31:1, light 3.43:1. `components.md` puts `text3` on `surface2` in everyday states: a selected heading's mono count (`components.md:778`), a hovered or selected baseline header's silk BASELINE and count (`:908`), and `×N`, `SAME` and silk `BASE` on rail rows, which turn `surface2` on hover or selection (`:782-788`). | P1 | Add a rule to the model and `tokens.md` Color Usage Rules: on `surface2` and `surface3`, `text3` content steps up to `text2` (dark 6.25:1 and 4.64:1, light 8.40:1 and 6.62:1). Lifting dark neutral.500 to #8D8B84 reaches 4.51:1 on `surface2`, but light mode and `surface3` still fail, so the rule is needed either way. |
| S1-03 | `design-model.yaml:63`, `:86`; `references/tokens.md:195`; `references/components.md:82`, `:605`, `:611`, `:652`, `:765`, `:788`, `:825`, `:894`; `AGENTS.md:203` | hue section 3, Colors (4.5:1); WCAG 1.4.3 exempts inactive controls only | `text4` is allowed for placeholders, hints and empty markers, which are content: `--- FPS` readouts, `n/a` in the rail, `unknown` values on the Game tab, the `Hz` placeholder, the `e.g. Mirage Benchmark` hint. `text4` measures 3.12:1 on `background` and 2.88:1 on `surface1` in dark, 2.28:1 and 2.05:1 in light. | P1 | Keep `text4` for disabled controls and decorative separators. Move placeholders, hints and empty markers to `text3` (dark 5.34:1 and 4.94:1, light 5.47:1 and 4.92:1). This changes the rule in `AGENTS.md` section 6, so Melvin decides; then update `tokens.md:195` and the components. |
| S1-04 | `references/components.md:395`, `:870`, `:884` | hue section 3, Colors (4.5:1); principle #7 (`SKILL.md:30`); `references/tokens.md:194` | Three specs set a status colour as text on a panel: better and worse delta cells in `--success` and `--warning` (`components.md:395`), a `--warning` sentence when a bundle's runs differ (`:870`), and the game profile's change "in status colour" (`:884`). In light mode success measures 4.49:1 and warning 4.40:1 on `surface1`, 3.97:1 and 3.89:1 on `surface2`. Dark mode passes. The rail already does it right: the lamp carries the status, the number stays `text2` (`:788`). | P1 | Use the rail's pattern everywhere: lamp plus a number in `text1` or `text2`; a warning lamp plus a sentence in `text1`. Delete the three coloured-text specs. |
| S1-05 | `design-model.yaml:360`; `references/tokens.md:236`; `references/components.md:78`, `:260`, `:288`, `:335` | WCAG 2.1 1.4.11 non-text contrast, 3:1 (beyond the requested 4.5:1 text check) | Inputs, selects, checkboxes and radios are drawn by a 1 px `border_visible` line: 1.49:1 against `surface1` in dark (1.61:1 on `background`), 1.43:1 in light (1.60:1). The input's own fill (`background`) differs from `surface1` by 1.08:1 in dark and 1.11:1 in light, so the border is the only cue. | P1 | Add `border_control` at 3:1 or more for form controls only: dark #6A6862 (3.06:1 on `surface1`, 3.31:1 on `background`), light #88867F (3.03:1 and 3.37:1), as two new neutral steps. Panels keep `border` and `border_visible`. |
| S1-06 | `SKILL.md:24`, `:83`; `AGENTS.md:200`; `references/tokens.md:190`; `design-model.yaml:378`, `:384`, `:388`; `references/components.md:52`, `:166`, `:202`, `:236`, `:275`, `:289`, `:311`, `:487`, `:592` | Principle #1 (`SKILL.md:24`); hue section 3, Design Principles (falsifiable) | Principle 1 and the anti-pattern allow yellow on three things (trace, primary action, focus ring) and "nowhere else"; `AGENTS.md:200` says one yellow element per screen. `tokens.md:190` adds a fourth, the selected-row edge. The model and components add more: active tab underline, selected table row, toggle on, featured card edge, selected tag, checked menu item, indeterminate checkbox (which contradicts the neutral checked fill at `components.md:261`; the proof already uses `text1`, `component-library.html:235`), radio dot, slider fill, the `NEW` badge, spinner. `app-screen.html` shows four at rest: CH1, Start capture (`app-screen.html:269`), the selected row's edge (`:163`), the active tab (`:193`). | P2 | Decide the budget once and write it in principle 1, the anti-pattern, `tokens.md:190` and `AGENTS.md:200` (suggested: trace, primary button, focus ring, and one selection marker, the selected row's edge). Move the rest to `text1` or a neutral, as the checkbox's checked fill already is. |
| S1-07 | `landing-page.html:248`, `:262`; `references/components.md:16` | Principle #1 (the single primary action) | The header's Download and the hero's Download for Windows are both primary (yellow) and both on the first screen. | P2 | Make the header button secondary, or show it only once the hero has scrolled away. |
| S1-08 | `design-model.yaml:321-324`, `:397` | Melvin's standing decision (`AGENTS.md:131`): the goal stays out of the captures rail; hue Phase 7 (the model is the single source of truth) | `goal_select.place` says "first row of the rail's CAPTURE section", justified as "set before the capture, like a scope's trigger"; the app screen's `content_seed` puts the goal in the left rail. `references/components.md:757-766` and `app-screen.html:399` already put it in the action row next to Copy. | P2 | Rewrite `goal_select` from `components.md` section 37 (action row, left of Copy; it shapes the report, not the capture) and take the goal out of `content_seed`. |
| S1-09 | `design-model.yaml:309`, `:374`; `references/components.md:216`, `:487`, `:530`, `:557`, `:835` | hue section 3, Colors (every colour has a role); hue Phase 8 | "Info" has no token but five treatments: an `--info` lamp that doesn't exist (`components.md:216`), a yellow `--accent` Info badge (`:487`), an Info alert on a "status -bg token" that doesn't exist (`:530`), a `text3` toast lamp (`:557`), a `surface1` plus `text3` consent banner (`:835`). The model names an "info lamp" (`design-model.yaml:309`) but its lamp colours (`:374`) have no info. The app uses `text3` (`frametrace/instruments.py:21`). | P2 | Add `info: {text3}` to the model's lamp colours; define the Info alert as `surface1` plus a `text3` lamp (as `components.md:835`) and the Info badge as neutral (`surface2` and `text2`); remove `--info` from `components.md:216`. |
| S1-10 | `design-model.yaml:284`; `references/components.md:666`, `:670` | Principle #6 (`SKILL.md:29`, the screen stays dark); hue Phase 14 step 3 (values trace to the model) | The scope screen is dark in both modes, but its labels and hitch lines use mode tokens: axis labels in `--text3` (`components.md:670`), hitches in `{warning}` (`design-model.yaml:284`, `components.md:666`). In light mode those are #66645E (3.12:1 on the screen) and #A9541A (3.48:1). The proofs avoid it with primitives (`--neutral-500`, `--amber-500`: `app-screen.html:218`, `:221`, `:222`, `:355-373`; `preview.html:141-143`, `:260-277`; `component-library.html:384`, `:426-429`, `:753-770`, `:854-872`) and the app with tokens the model lacks (`screen_text`, `hitch`, `frametrace/theme.py:31`). | P2 | Add mode-fixed `screen_text` {neutral.500} and `hitch` {amber.500} to the model, emit them in `platform-mapping.md`, point the scope spec at them, and replace the primitives in the proofs. |
| S1-11 | `references/components.md:765`, `:778`, `:788`; `references/platform-mapping.md:319` | hue section 3, Type Scale (canonical names, no invented alternates); hue Phase 8 | The docs name type roles the model doesn't have: `--mono-sm` (`components.md:765`), `mono_xs` (`:788`), `group` (`:778`, `platform-mapping.md:319`). The app adds `button`, `mono`, `mono_head`, `readout_sm` and `wordmark` (`frametrace/theme.py:58-75`). | P2 | List every role the app uses in the model, each tied to a scale step and a family (for example `mono_sm` = caption in Plex Mono, `mono_xs` = label size in Plex Mono, `group` = body-sm at 500), then emit them in `tokens.md` and `platform-mapping.md`. |
| S1-12 | `references/platform-mapping.md:302`, `:319`, `:335` | hue Phase 8 | The Tk point sizes exist only here, and two lines disagree: the size list gives readout 22 pt (`platform-mapping.md:319`, as `frametrace/theme.py:72`), the Instruments list 24 pt (`platform-mapping.md:335`). At 96 DPI the desktop sizes differ from the model: display 30 pt = 40 px (model 48), heading 20 pt = 26.7 px (28), readout 22 pt = 29.3 px (32); `platform-mapping.md:319` explains heading and readout but not display. `Primary.TButton` padding `(16, 7)`: 7 px is off the spacing scale. | P2 | Add a `platforms.tk` block to the model with the point sizes and the button padding, say why display drops, and correct `platform-mapping.md:335` to 22 pt. |
| S1-13 | `design-model.yaml:48`, `:373`; `references/components.md:233`, `:312`, `:493`, `:679`; `references/platform-mapping.md:167`; `preview.html:128`, `:146`; `component-library.html:130`, `:193`, `:202`, `:244`, `:248`, `:261`, `:299`, `:321`; `landing-page.html:152`, `:171`; `app-screen.html:120`, `:123` | hue Phase 7 (radii hold only values the brand uses); hue Phase 8 | The model gives the lamp `{radii.element}` = 2 px, and the radii primitives are 0, 2 and 4. Every doc and proof draws lamps, swatches, toggle and slider thumbs, the radio dot, menu checks and segmented items at 1 px. | P2 | Add 1 to the radii primitives and a semantic `indicator: 1` (an 8 px square at 2 px reads round), then point the lamp, swatches and thumbs at it. |
| S1-14 | `design-model.yaml:47`, `:110-119` | Primitives hold only values a semantic token uses; hue section 3, Spacing (every value gets a semantic use) | Spacing primitive 12 has no semantic token, yet 12 px pads inputs, small buttons, compact cards, menu items, alerts and readouts (`references/components.md:25`, `:58`, `:80`, `:200`, `:523`, `:647`) and appears in all four proofs. | P2 | Add a semantic step (for example `sm-plus: 12`, "inner padding of controls and tiles"), or move those paddings to 8 or 16 px and drop 12. |
| S1-15 | `references/components.md:158`, `:233`, `:477`, `:775`, `:777`, `:782`, `:802`, `:804` | hue section 3, Spacing (8 px grid); hue Phase 14 step 3.2 (no invented one-off paddings) | `components.md` sets values that are on no scale: tag and badge padding 6 px (`components.md:158`, `:477`), toggle thumb inset 3 px (`:233`), rail grip 7 px (`:775`), shelf inset 10 px (`:777`), row gutter 6 px with a 10 px chevron (`:782`), dialog padding 18 and 20 px (`:802`), prompt gaps 6 and 14 px (`:804`). | P2 | Move each to the scale (2, 4, 8, 12, 16, 24), or name the ones the desktop needs as component values in the model. |
| S1-16 | `references/components.md:3` | hue Phase 8 ("If a value isn't in the YAML, add it to the YAML first") | The file says "Every value below comes from design-model.yaml", but the model's components block gives heights only for `button_primary` and `input`. Row heights (40, 52, 28 px), the tag (20 px), the modal (440 px) and its backdrop rgba(20,20,19,0.6), the checkbox (16 px), the toggle thumb (12 px), the tooltip (240 px, 400 ms), the toast (300 px, 2 s), the spinner (16 px, 900 ms) and the slider (4 × 16 px thumb) exist only in `components.md`. | P2 | Move each component's dimensions into the model's components block, then regenerate `components.md` from it. |
| S1-17 | `references/tokens.md:281`, `:316-318` | hue Phase 8 | Icon sizes (16 px inline and in buttons, 18 px in navigation) and the 2 px focus offset are not in the model. The proofs add 14, 20 and 24 px icons (`component-library.html:160`, `:167`, `:205`, `:226`, `:405`; `app-screen.html:109`, `:146`). | P2 | Add `iconography.sizes` and `focus.offset: 2` to the model; drop the icon sizes the proofs invent. |
| S1-18 | `preview.html:100`, `:128`, `:146`, `:151`, `:154`, `:159`, `:162`, `:166`, `:260-277` | hue Phase 10 and Phase 14 step 3 (all CSS from the model; spacing traces to the scale) | Seven declarations use off-scale spacing (6, 7, 10 px). The display-token sample renders at 24 px instead of 48 (`preview.html:159`). Also 1 px radii (`:128`, `:146`), wordmark tracking 0.02em (`:100`), hitch lines at 0.7 opacity with a 3 3 dash (`:260-277`): none of these are in the model. | P2 | Regenerate the preview's CSS from the model once S1-13 to S1-17 are settled, and show the display token at its real size. |
| S1-19 | `component-library.html:169`, `:185`, `:193`, `:264`, `:270`, `:291`, `:293`, `:373`, `:379` | hue Phase 11 rule 7 (all values from the model) | Twenty-six declarations use off-scale spacing (6, 9, 10, 14, 20, 34 px). Type under the 11 px floor: slider ticks and calendar days 10 px (`component-library.html:264`, `:270`), small avatar initials 9 px (`:291`); large avatar 14 px (`:293`). Eight rules use 1 px radii. A 44 px large button (`:169`) and 900 ms and 1400 ms animations (`:185`, `:373`, `:379`) are not in the model. | P2 | Regenerate from the model after S1-13 to S1-17; settle the large button (S1-32) and the indeterminate bar (S1-40). |
| S1-20 | `landing-page.html:137`, `:148`, `:159`, `:198`, `:211`, `:218`, `:229` | hue Phase 12 rule 8 (all values from the model; only the hero headline may go past the scale) | Thirty-one declarations use off-scale spacing (6, 10, 14, 18, 20, 28, 36, 56, 112 px). Type past the scale outside the hero: feature headings 40 px (`landing-page.html:159`), quote and final CTA clamps up to 40 and 56 px (`:211`, `:229`), readouts 26 px instead of 32 (`:198`), hero chips 24 px (`:148`), the price 56 px (`:218`). Hero tracking -0.03em (`:137`) is not in the model. | P2 | Put section headings on display (48 px) or heading (28 px), readouts on 32 px and spacing on the scale. Keep the hero clamp, which hue allows. |
| S1-21 | `app-screen.html:114`, `:145`, `:154`, `:162`, `:172`, `:177`, `:190`, `:218`, `:221`, `:222` | hue Phase 13 and Phase 14 step 3 | Thirty-five declarations use off-scale spacing (3, 5, 6, 7, 10, 14, 19, 20, 37, 40 px). Scope axis labels and the hitch label are 10 px (`app-screen.html:218`, `:221`, `:222`), not the caption 12 px of `components.md:670`. The wordmark is 16 px (`app-screen.html:114`), and tags track at 0.02em (`:190`) where the model says 0.04em. | P2 | Regenerate the app screen's CSS from the model once S1-10 to S1-17 are settled. |
| S1-22 | `references/components.md:148`; `app-screen.html:113` | hue Phase 14 step 3 (outputs match the model) | Window top bar: 48 px in `components.md`, 52 px in the app screen. Neither is in the model. | P2 | Put the top bar's height in the model and use it in both. |
| S1-23 | `design-model.yaml:363`; `references/components.md:76`, `:80`, `:333`; `app-screen.html:145` | hue Phase 14 step 3 | The model and `components.md` make inputs and selects 36 px with 12 px side padding; the app screen's fields are 32 px with 10 px. | P2 | Use 36 and 12 px, or change the model if 32 px is the desktop size. |
| S1-24 | `design-model.yaml:364-369`; `references/components.md:157-159`; `app-screen.html:190`; `component-library.html:306` | hue Phase 14 step 3.3 (component completeness) | One tag, three sizes: `components.md` 20 px tall, 6 px padding, mono 11 px 500 uppercase at 0.04em; the app screen 22 px, 7 px, 0.02em; the component library 24 px, 8 px, caption 12 px. | P2 | Put height, padding and tracking in the model's tag block and use them in all three. |
| S1-25 | `references/components.md:180`; `component-library.html:389` | hue Phase 14 step 3 | Modal width: 440 px in the spec, 420 px in the library. | P2 | One width in the model, used by both. |
| S1-26 | `references/components.md:200`; `component-library.html:198` | hue Phase 14 step 3 | Menu item padding: 12 px in the spec, 10 px in the library. | P2 | Use 12 px through the model (or change the spec). |
| S1-27 | `design-model.yaml:186`; `references/components.md:665`; `preview.html:144`; `component-library.html:430`; `app-screen.html:223` | hue Phase 14 step 3 | Phosphor bloom: `components.md` says a 4 px blur at 35% opacity; all three proofs use `blur(3px)`. The model only says "faint". | P2 | Put the blur and opacity in the model's scope block and match the spec and the proofs to it. |
| S1-28 | `design-model.yaml:307`, `:342`; `references/components.md:710`, `:936`, `:939` | hue Phase 14 step 3 | Delta bar width: the model's `delta_row` says 160 × 8; `components.md:710` says at least 120 px and stretching; the baseline page says "a 120 px diverging bar (section 33's delta bar)" (`:936`) and then 64 to 320 px (`:939`, as `design-model.yaml:342`). The delta bar is section 32; section 33 is the compare view. | P2 | One rule in the model (minimum width and how it stretches), used in sections 32 and 50; point `components.md:936` at section 32. |
| S1-29 | `SKILL.md:57`; `references/components.md:647`; `app-screen.html:196`, `:232`; `landing-page.html:197` | Craft rule 2.3 (16 px inside panels) | Panels pad 16 px (`SKILL.md:57`) and readout tiles 12 by 16 px (`components.md:647`), but the proofs use 14 by 16 px for panels (`app-screen.html:196`) and 12 by 14 px for readouts (`:232`, `landing-page.html:197`). 14 px is off the scale. | P2 | Set panel and tile padding in the model and use it in the proofs. |
| S1-30 | `references/components.md:110`, `:782` | Internal consistency (hue Phase 8) | The Standard Row says capture rows are 40 px (52 px for two lines); the capture list says 28 px, taller for a long name. The app screen uses 28 px (`app-screen.html:162`). | P2 | Point `components.md:110` at section 38 for capture rows and keep 40 px for generic lists. |
| S1-31 | `references/components.md:29`; `preview.html:192`; `component-library.html:184`; `landing-page.html:177`; `app-screen.html:131` | hue Phase 14 step 3 | The hotkey cap on the primary button: "`--on-accent` at 60% opacity" in the spec, rgba(20,20,19,0.35) in all four proofs; the app mixes 35% (`frametrace/instruments.py:168`). | P2 | Write 35% in the model and the spec. |
| S1-32 | `references/components.md:22-23`; `component-library.html:169`, `:937`; `landing-page.html:262` | hue section 3, Components (every variant specified) | The library and the landing page use a 44 px large button (20 px padding, body size); `components.md` lists 36 and 28 px only. | P2 | Spec the large size in the model and `components.md`, or drop it. |
| S1-33 | `design-model.yaml:286`; `references/components.md:669`, `:923`; `app-screen.html:342-343` | Internal consistency | Scope legend: the model says `CH1 FRAME TIME`, `CH2 GPU BUSY`, `CH3 CPU BUSY`; `components.md:669` and the app screen say `CH1 FRAME`, `CH2 GPU`, `CH3 CPU`. The Summary page section still titles the scope `FRAME TIME` (`:923`), though it reads `FPS AND FRAME TIME` with the FPS pane on. | P2 | Take the labels the window ships, write them in the model, and fix `components.md:923`. |
| S1-34 | `SKILL.md:67`; `references/components.md:775` | Internal consistency | `SKILL.md` says the rail is about 300 px; `components.md` says a fifth of the screen, 320 to 440 px, draggable from 280 to 640 px. | P2 | Quote `components.md`'s rule in `SKILL.md:67`. |
| S1-35 | `references/components.md:537-559`, `:839`; `app-screen.html:249`, `:408`; `SKILL.md:89`; `AGENTS.md:203` | `AGENTS.md` section 6 ("no toasts") | `AGENTS.md` bans toasts outright, `SKILL.md:89` only for capture results. `components.md` specs a toast ("Report copied", "Sharing is on. Thank you!") and the app screen shows one. | P2 | Melvin decides. Either confirm on Copy's own label ("Copied · 2,184 chars" for 2 s) and drop section 22, or narrow `AGENTS.md` section 6 to `SKILL.md`'s wording. |
| S1-36 | `SKILL.md:51`; `references/tokens.md:95-96`, `:107`; `references/components.md:185`, `:803`, `:920` | hue section 3, Craft Rules (falsifiable typography discipline) | Rule 2.2 allows one display-size element (the verdict or a hero number) and "everything else is 15 px or smaller". But verdicts are set at heading, 28 px (`tokens.md:107`, `components.md:920`), and modal, dialog and panel titles at subheading, 18 px. Every Summary page breaks the rule as written. | P2 | Rewrite the budget: one heading-size element (the verdict), subheading for panel and dialog titles, readouts at 32 px, display for the landing page and empty states, everything else 15 px or smaller. |
| S1-37 | `SKILL.md:27`; `references/components.md:894`; `app-screen.html:144`, `:277` | Principle #4 (labels are silk-screen) | Principle 4: field labels are 11 px uppercase silk in `text3`. The rail's key column (`Benchmark`, and the recording keys) is sentence-case body-sm in `text2`. | P2 | Set the rail's keys as silk labels, or name the key column as an exception in principle 4. |
| S1-38 | `component-library.html:310-311`, `:1260-1261` | Principle #2 (`SKILL.md:25`); `SKILL.md:84`; `references/tokens.md:193` | The "GPU-limited" and "CPU-limited" tags get a 2 px cyan or magenta left edge. Channel colours are allowed only in the scope, as an 8 px swatch beside a channel label, and in the split bar. | P2 | Drop the edges (or put an 8 px swatch before the word) and remove `.tag-ch2` and `.tag-ch3`. |
| S1-39 | `landing-page.html:222` | `references/tokens.md:322` (an icon never takes a status colour); `SKILL.md:61` (status colours only in lamps, alerts and tag tints) | The pricing list's check icons are `--success` green. | P2 | Draw them in `text2`. |
| S1-40 | `component-library.html:185`, `:373`, `:942`, `:1411`, `:1425`; `references/components.md:216`, `:592-594`, `:604` | `SKILL.md:90` (no shimmer; a determinate line); `references/components.md:604` | The library shows an indeterminate sliding bar for "READING SYSTEM INFO" (1400 ms, `component-library.html:373`, `:1411`), though Frametrace shows real state or a determinate bar (`components.md:604`) and the spinner covers short waits such as reading system info (`components.md:594`). The library also spins a square inside a primary "Analyzing" button (`component-library.html:185`, `:942`), where analysis is a lamp and a static message (`components.md:216`), and shows a 24 px spinner (`component-library.html:1425`) the 16 px spec lacks. | P2 | Remove the indeterminate bar, the button spinner and the 24 px size from the library. |
| S1-41 | `references/platform-mapping.md:136-158` | hue section 3, Platform Mapping; hue's platform-mapping template (its class block sets the shadows) | The `[data-theme="light"]` block leaves out `--shadow-1`, `--shadow-2` and `--shadow-3`, which the media block sets (`platform-mapping.md:128-130`). A React page that switches with `data-theme`, as section 3 says to (`:464`), keeps the dark ring #3A3A36 and the rgba(0,0,0,0.45) drop on light modals and popovers. | P2 | Copy the three shadow lines into the class block. |
| S1-42 | `references/platform-mapping.md:105`, `:367`, `:455` | hue section 3, Platform Mapping (copy-paste-ready code) | `@media (prefers-color-scheme: light) { :root { … } }` applies whatever the `html` attribute says, so the Next.js layout's `data-theme="dark"` (`platform-mapping.md:455`) renders light on a light-mode OS, and Tailwind's `dark:` variants (`:367`) then disagree with the variables. | P2 | Scope the media block to `:root:not([data-theme="dark"])`. |
| S1-43 | `design-model.yaml:28-30`, `:36` | hue Phase 7 (remove primitives no token references) | brand.100, brand.200, brand.300 and brand.900 are used by no token or component; brand.600 only by `button_primary.active` (`design-model.yaml:246`). Only the library's ramp display shows them (`component-library.html:554`). | P3 | Drop the four unused steps or give them roles; brand.600 gets a semantic home in S1-01. |
| S1-44 | `design-model.yaml:168-169` | hue Phase 7 (semantic values reference primitives) | Elevation rings are raw hex (#C8C5BC, #3A3A36) and rgba(20,20,19,…) instead of references to neutral.300, neutral.700 and neutral.950. The raw values are copied into `references/tokens.md:250-251`, `references/components.md:54` and `references/platform-mapping.md:97-98`, `:129-130`. | P3 | Reference the primitives (or `border_visible`) in the model so a palette change carries through. |
| S1-45 | `references/tokens.md:195-196`; `AGENTS.md:203-204` | hue section 3, Colors (verify contrast) | The published ratios mix surfaces (light `text3` 4.9:1 is on `surface1`, the rest on `background`) and leave out `surface2` and `surface3`, where S1-02 and S1-04 fail. `tokens.md:195` gives `text4` only its dark ratio (2.9:1); in light it is 2.05:1 on `surface1`. | P3 | Publish the full matrix (every text and status token on `background`, `surface1`, `surface2` and `surface3`, both modes) in `tokens.md`. |
| S1-46 | `design-model.yaml:105-108`; `references/platform-mapping.md:18-52`, `:212-268`, `:370-398` | Every semantic colour token emitted in `platform-mapping.md` | `channel_text_light` (ch1 #7F6100, ch2 #0B7385, ch3 #B02F74) is emitted on no platform, and Tailwind lacks `accent-hover`. | P3 | Emit `--ch1-text`, `--ch2-text` and `--ch3-text` (light values; dark can alias the channel colours) and the Tk keys, and add `accent-hover` to Tailwind. |
| S1-47 | `design-model.yaml:177-179`; `references/components.md:508`, `:547`, `:593` | hue section 3, Motion (Mechanical: 120 to 200 ms) | Micro at 100 ms and emphasis at 220 ms sit outside hue's Mechanical band. The tooltip delay (400 ms), toast (2 s) and spinner (900 ms) are not in the model. | P3 | Note 100 and 220 ms in the model as a deliberate exception (or move to 120 and 200 ms), and add the other durations to the motion block. |
| S1-48 | `design-model.yaml:320` | hue Phase 7 (the model is the single source) | The model's noise bands leave out hitch time (0.2 pp) and PC latency (3% median, 5% P95), which `references/components.md:731` and `AGENTS.md` section 5 list. | P3 | Add them to `compare_view.noise`. |
| S1-49 | `SKILL.md:26`; `references/components.md:740` | Principle #3 | Principle 3 puts every unit in `text3`; numbers in prose set the number and its unit in `text1` (`components.md:740`). | P3 | Say "in readouts" in principle 3, or state that a unit in prose follows its number. |
| S1-50 | `references/platform-mapping.md:3` | hue section 3, Platform Mapping (CSS, SwiftUI and Tailwind) | There is no SwiftUI section, and the file doesn't say why. | P3 | One sentence in the intro: SwiftUI is out of scope; Tkinter is the native platform. |

### Count

| Severity | Findings |
|---|---|
| P1 | 5 |
| P2 | 37 |
| P3 | 8 |

The P1s to settle first: S1-01 (light-mode primary hover, also in the app) and S1-02 (`text3`
on `surface2`). S1-03 and S1-35 change rules in `AGENTS.md` section 6, so they wait for
Melvin's call.

## Stage 2: the shipped code against the model (2026-11-30)

Branch `fix/design-audit` at `c73490a` (stage 1). Nothing was changed; this section only
records findings. Question: does the window's code (`frametrace/theme.py`, `gui.py`,
`instruments.py`, `feed.py`, `summary.py`) use what `design-model.yaml` says?

### Method

- Rules: hue `SKILL.md` "Local Codebase" (read the real values from source) and Phase 7 (the
  model is the single source of truth; semantic tokens reference primitives); the design
  system's principles and anti-patterns (`SKILL.md`); `AGENTS.md` section 6.
- Token diff: the model parsed with PyYAML, every `{ramp.step}` resolved, then compared value
  by value with `theme.py`'s `DARK`, `LIGHT`, `FAMILIES`, `TYPE` (points to pixels at 96 DPI:
  px = pt / 0.75), `SPACE` and radii, in both modes.
- Raw values: an AST scan of the four files (and `theme.py`'s own ttk styles) for hex
  literals, font tuples and sizes, numbers in size and padding arguments, and every literal
  inside `px()`. Each hit was read in context, and padding set through a variable (`pad`,
  `gap`, button padding, scope margins) or a canvas text offset was added by hand.
- Type and colour: every text call (`label`, `silk`, `RichText`, `_rich`, `create_text`,
  menus, the text dialog) listed with its font role and colour; every use of `accent`,
  `trace`, `ch1`, `ch2`, `ch3`, `accent_subtle` and `text4` read in context.
- Sizes: buttons, fields, the theme switch and a readout tile measured with Tk 8.6 under Xvfb
  at 96 DPI, with the bundled Plex Sans and Plex Mono registered. Plex Medium and SemiBold
  fall back there, so button heights are also worked out from the fonts: every bundled Plex
  face has a 1.30 em line (`usWinAscent` 1025 + `usWinDescent` 275), 18 px at 10 pt.
- Contrast: WCAG 2.1 ratios from `theme.py`'s values.
- Left out on purpose: 1 px rules, borders and rings (one device pixel at any scale),
  character widths (`width=12` on a combobox counts characters and grows with the font),
  ratios inside drawings (`size * 14 / 22`), hit radii and drag thresholds (behaviour, not
  layout), and positions derived from on-grid steps (the tree guides at `first + px(5)`).
- Paths are relative to the repo. `gui.py`, `instruments.py`, `theme.py`, `summary.py` and
  `hotkey.py` alone mean the files in `frametrace/`; `components.md`, `tokens.md` and
  `platform-mapping.md` the files in `design/frametrace-design/references/`; `SKILL.md` and
  `design-model.yaml` the files in `design/frametrace-design/`. A bare `:n` is a line in the
  file named last in the same cell.

### Token diff

**Colours: all 56 model values match.** The model's 28 colour tokens resolve to the same hex
in `DARK` and in `LIGHT` (`theme.py:24-45`). `theme.py` adds three keys the model lacks, and
the model has three that no platform emits (S1-46); the window never sets a channel colour as
text, so it doesn't need them.

| Token | Model (dark / light) | `DARK` | `LIGHT` | Match |
|---|---|---|---|---|
| `background` | `{neutral.950} / {neutral.50}` | #141413 | #F7F6F2 | yes |
| `surface1` | `{neutral.900} / {neutral.100}` | #1C1C1A | #ECEAE4 | yes |
| `surface2` | `{neutral.800} / {neutral.200}` | #252522 | #DFDDD6 | yes |
| `surface3` | `{neutral.700} / {neutral.300}` | #3A3A36 | #C8C5BC | yes |
| `border` | `{neutral.800} / {neutral.200}` | #252522 | #DFDDD6 | yes |
| `border_visible` | `{neutral.700} / {neutral.300}` | #3A3A36 | #C8C5BC | yes |
| `text1` | `{neutral.100} / {neutral.950}` | #ECEAE4 | #141413 | yes |
| `text2` | `{neutral.400} / {neutral.700}` | #A8A59D | #3A3A36 | yes |
| `text3` | `{neutral.500} / {neutral.600}` | #8C8A83 | #66645E | yes |
| `text4` | `{neutral.600} / {neutral.400}` | #66645E | #A8A59D | yes |
| `accent` | `{brand.500} / {brand.700}` | #F5C518 | #7F6100 | yes |
| `accent_hover` | `{brand.400} / {brand.800}` | #F6CB33 | #5E4800 | yes |
| `accent_subtle` | `{brand.950} / {brand.50}` | #2B2203 | #FEF9E7 | yes |
| `on_accent` | `{neutral.950}` | #141413 | #141413 | yes |
| `trace` | `{brand.500}` | #F5C518 | #F5C518 | yes |
| `ch1` | `{brand.500}` | #F5C518 | #F5C518 | yes |
| `ch2` | `{cyan.400}` | #35C4DC | #35C4DC | yes |
| `ch3` | `{magenta.400}` | #E0559F | #E0559F | yes |
| `screen` | `{neutral.950}` | #141413 | #141413 | yes |
| `graticule` | `{neutral.800}` | #252522 | #252522 | yes |
| `ref` | `{neutral.400}` | #A8A59D | #A8A59D | yes |
| `ref_line` | `{neutral.600} / {neutral.400}` | #66645E | #A8A59D | yes |
| `success` | `{green.500} / {green.700}` | #3FB950 | #1F7A33 | yes |
| `warning` | `{amber.500} / {amber.700}` | #F0883E | #A9541A | yes |
| `error` | `{red.500} / {red.700}` | #F2555A | #B42328 | yes |
| `success_bg` | `{green.900} / {green.50}` | #12381A | #EAF7EC | yes |
| `warning_bg` | `{amber.900} / {amber.50}` | #4A2410 | #FDF1E8 | yes |
| `error_bg` | `{red.900} / {red.50}` | #3D1113 | #FDECEC | yes |
| `accent_pressed` | none: brand.600 is only `button_primary.active` (`design-model.yaml:246`); S1-01 adds `trace_pressed` | #C9A10E | #C9A10E | theme only |
| `screen_text` | none (S1-10) | #8C8A83 | #8C8A83 | theme only |
| `hitch` | none (S1-10) | #F0883E | #F0883E | theme only |
| `channel_text_light.ch1` / `.ch2` / `.ch3` | `{brand.700}` / `{cyan.700}` / `{magenta.700}` | none | none | model only |

**Type: 8 roles in the model, 16 in `TYPE`.** Tk takes whole points and scales them with the
monitor; `theme.py:57` converts at px × 0.75.

| Role | Face (`FAMILIES` key) | Tk | px at 96 DPI | Model | Gap |
|---|---|---|---|---|---|
| `display` | `sans_semibold` (600) | 30 pt | 40.0 | 48 px, 600 | -8.0 px (S1-12); no widget uses it (S2-14) |
| `heading` | `sans_semibold` (600) | 20 pt | 26.7 | 28 px, 600 | -1.3 px (S1-12) |
| `subheading` | `sans_semibold` (600) | 13 pt | 17.3 | 18 px, 600 | -0.7 px |
| `body` | `sans` (400) | 11 pt | 14.7 | 15 px, 400 | -0.3 px |
| `body_sm` | `sans` (400) | 10 pt | 13.3 | 13 px, 400 | +0.3 px |
| `caption` | `sans` (400) | 9 pt | 12.0 | 12 px, 400 | 0 |
| `label` | `sans_medium` (500) | 8 pt | 10.7 | 11 px, 500, 0.08em | -0.3 px; tracking by `theme.track()` |
| `readout` | `mono_medium` (500) | 22 pt | 29.3 | 32 px, 500 | -2.7 px (S1-12) |
| `group`, `button`, `mono`, `mono_sm`, `mono_xs`, `mono_head`, `readout_sm`, `wordmark` | | 10, 10, 10, 9, 8, 9, 16, 12 pt | 13.3, 13.3, 13.3, 12.0, 10.7, 12.0, 21.3, 16.0 | none | not in the model (S1-11) |

Weights match the model wherever the model has the role. Faces: `FAMILIES` (`theme.py:50-56`)
names the bundled TTFs by their GDI family names (`IBM Plex Sans Medm`, `SmBld`, `IBM Plex
Mono Medm`: name ID 1 in the files), with Segoe UI and Consolas as fallbacks, the first
fallbacks the model lists (`design-model.yaml:135`, `:148`). Only when the TTFs fail to load
does Medium become Segoe UI Semibold (600) and Mono Medium plain Consolas (400).

**Spacing.** `SPACE` (`theme.py:76`) holds `2xs` 2 to `2xl` 48 as the model does, and stops
there: no `3xl` 64 or `4xl` 96 (`design-model.yaml:118-119`). The model's primitive 12 has no
step (S1-14). Nothing in the four files reads `SPACE` (S2-01).

**Radii.** `theme.py` has none. Every widget and canvas shape is square (0 px), against
`element` 2, `control` 2, `component` 4 and `container` 4 (`design-model.yaml:121-125`). 0 is
inside the 0 to 4 px range `platform-mapping.md:328` allows; the missing constant is S2-13.

### What passed

- No hex colour in the four files. Every colour is a `theme` key (`t.c[...]`) or `theme.mix()`
  of two keys.
- No font tuple or size. Every font is a `TYPE` role (`t.fonts[...]`). `feed.py` and
  `summary.py` hold no design values apart from the channel keys `summary.py` hands to the
  readouts and the split legend (`summary.py:193`, `:224-226`).
- No radius above 4 px: nothing is rounded.
- Cyan and magenta only for signals: the scope's CH2 and CH3 (`frametrace/instruments.py:848-850`),
  the split bar (`:468`), its legend swatches (`frametrace/gui.py:2462`, from
  `summary.py:224-225`), Compare's "Where the frames waited" (`gui.py:2837-2851`) and the
  scope's channel chips (`gui.py:799`). Never as text.
- Structural sizes outside padding go through `px()`: window, rail, scope (`Scope` scales its
  `height` argument, `instruments.py:622`), bars, lamps, swatches, chevrons, the delta bar
  (`:525`) and the scrollbar (`:957`).
- Numbers in readouts, rail rows, tables, the scope, the report and every `RichText` sentence
  are Plex Mono: `summary.number_runs` splits prose, and `_rich` does the same for headlines.
- `text4` on readable text only where `AGENTS.md:203-204` allows it today (disabled,
  placeholder, empty marker), apart from S2-06 and S2-09. Those sites still fail WCAG: S1-03
  in "Stage 1 findings in the code".

### Findings

Severity as in stage 1.

| ID | Where (file:line) | Rule broken | Evidence | Severity | Proposed fix |
|---|---|---|---|---|---|
| S2-01 | `frametrace/theme.py:76`; every line in "Inventory: off-grid padding and gaps" | hue Phase 7 and Phase 8 (every value from the model); hue section 3, Spacing (8 px grid); `AGENTS.md:204-205` (change the model first) | `SPACE` is defined and never read: the four files write every padding and gap as a literal inside `px()`. 176 of those literals are off the 8 px grid (2 and 4 allowed). 43 are 12 px, a spacing primitive with no semantic step (S1-14); 133 are 1, 3, 5, 6, 7, 9, 10, 11, 14, 17, 18 or 20 px. Most set panel rhythm (14 px panel tops, 10 px gaps, 6 px swatch gaps); some nudge alignment (`frametrace/gui.py:2284` drops a lamp 17 px to meet the text's first line, `:3369` pads a bar 9 px). | P2 | Settle S1-14 first. Then name the steps the window uses (`theme.SPACE` plus any desktop values S1-15 keeps), read them in code instead of literals, and move each literal in the inventory onto a step. Replace nudges with offsets worked out from font metrics, as the rail rows already do (`gui.py:1279-1280`). |
| S2-02 | `frametrace/gui.py:981`, `:1043`, `:1259`, `:1019`, `:1020`, `:1070`; `frametrace/instruments.py:903`, `:827`; `frametrace/theme.py:207`, `:265` | `platform-mapping.md:339` (`theme.px(n)` scales every structural size); `AGENTS.md` section 10, task 3 (125% and 150%) | 12 pixel values on 10 lines skip `px()`. The 2 px accent edge on rail rows, headings and baseline headers (`gui.py:981`, `:1043`, `:1259`) and three offsets that step past it (`:1019`, `:1020`, `:1070`), while `:1271` scales the same edge with `px(2)`. The active tab's 2 px underline (`instruments.py:903`). The hitch marker's dash `(3, 3)` (`:827`). The ttk padding `(8, 5)` of every entry and combobox (`theme.py:207`). The combobox list's scrollbar `arrowsize=10` (`:265`). At 150% the edge and the underline stay 2 px beside a tree step that grows to 24 px, and field text grows by half inside the same 8 by 5 px. | P2 | Wrap each in `px()`, the edge offsets included; size the fields in S2-03. |
| S2-03 | `frametrace/instruments.py:109-113`; `frametrace/theme.py:201-208` | `design-model.yaml:242-243` (primary button 36 px, `0 16px`), `:363` (input 36 px); `components.md:22-25`, `:76-80` | Buttons: `FlatButton` pads its label 14 by 7 px inside a 1 px ring. With Plex SemiBold at 10 pt (an 18 px line) that is 34 px tall with 15 px from edge to text, against 36 and 16 px; measured under Xvfb, where SemiBold falls back, 33 px. Small buttons are 28 px by the fonts (27 measured) with 11 px sides against 12 (`components.md:25`). Fields: ttk padding 8 by 5 px makes entries and comboboxes 32 px tall with `body_sm` and 31 px with `mono_sm` (measured, Plex Sans and Mono loaded) against 36 px, with 9 px from edge to text against 12. The theme switch (`Segmented`) measures 31 px. | P2 | Size buttons and fields to the model (36 px; 16 and 12 px sides; vertical padding worked out from the font's line height, then scaled), or write 34 and 32 px into the model's Tk block (S1-12) if those are the desktop sizes. |
| S2-04 | `frametrace/instruments.py:813`, `:836-837`, `:848-855` | `design-model.yaml:161`, `:285`, `:292` (1.5 px); `components.md:663-665`; `platform-mapping.md:332` (`width=1.5`) | The model, the component spec and the Tk sample draw every trace at 1.5 px. The scope draws CH1, the FPS line and REF at `max(2, px(2))` (2 px at 100%, 3 px at 150%) and CH2 and CH3 at `px(1)`. The bloom is a 4 px line mixed 35% into the screen (`instruments.py:854`) where the spec says a 4 px blur at 35%. Tk on Windows can't draw a 1.5 px line, so these are fair choices, but none is written down. | P2 | Write the Tk widths into the model's Tk block and `platform-mapping.md:332` (CH1, FPS and REF 2 px; CH2 and CH3 1 px; bloom a 4 px line at 35%), or draw every channel at one width. |
| S2-05 | `frametrace/gui.py:4107` (with `:4099-4103`), `:4071` (with `:3945`), `:2350`, `:2352`, `:2356`, `:2408`, `:2434`, `:438-440` (with `frametrace/hotkey.py:55`), `frametrace/gui.py:4357-4358` (with `:1962`, `:2120`, `:2132`) | `SKILL.md:50`, `:85` (every number, identifier and hotkey in Plex Mono); `components.md:741` excepts only digits inside names | Five places set numbers, identifiers or hotkeys in Plex Sans. The top bar's hint is a plain caption label: "in game to start a 100 s capture" (`gui.py:4107`) and "Downloading PresentMon 2.6.0…" (`:4071`, `:3945`). The tab hint is silk: "3 SELECTED · CTRL+G GROUP · DEL · ESC" (`:2350`, specified so at `components.md:792`) and "CTRL+CLICK A SECOND CAPTURE…" (`gui.py:2352`, `:2356`). The verdict says "Press F10 to stop" (`:2408`, `:2434`): `summary.number_runs` (`summary.py:429-433`) won't match digits after a letter, so F10 stays Sans while "100 s" in the same sentence turns mono. The hotkey note is a caption label ("F12 alone is reserved…", `hotkey.py:55`). The text dialog's title and prompt are plain labels: "Rename (3 runs)", "The scene 3 runs benchmarked", "the group of 3 captures". | P2 | Set these through `RichText` or `_rich`; teach `number_runs` the hotkeys (F1 to F24 and modifier chords) or tick them; set the tab hint's count and keys in `mono_xs` beside the silk words, or draw keys as `KeyCap`s as the top bar does. |
| S2-06 | `frametrace/gui.py:1788`, `:1890`, with `:100-110`, `:1975-1977` | `AGENTS.md:203-204` (a label someone reads is `text3` or stronger); WCAG 1.4.3 | Two menu entries that carry information are drawn disabled, so `Menu.dim()` paints them `text4`: the multi-selection menu's title "3 selected · 5 runs" (`gui.py:1788`, a "disabled title" in `components.md:792`), and under Measure against ▸ the baseline the rows already have, "✓ Shadows medium", disabled because picking it again does nothing (`gui.py:1890`). `text4` on `surface1` is 2.88:1 in dark and 2.05:1 in light. WCAG excuses inactive controls, but these are read as a heading and as the current value. | P2 | Make the title a normal entry with no command, coloured `text2`, or drop it (the tab hint shows the count). Keep the current baseline enabled, with its tick and a command that does nothing. |
| S2-07 | `frametrace/instruments.py:1127`; `frametrace/gui.py:723`; `frametrace/instruments.py:411-412`, `:475-507` | Principle 1 (`SKILL.md:24`); `AGENTS.md:200`; `tokens.md:134`, `:165` (`accent_subtle` is for accent tags) | Three yellows in the code are in no spec. The wordmark's trace glyph is drawn in `ch1` (`instruments.py:1127`), so the top bar shows two yellow marks (glyph and Start capture) before any capture. Selected text in the report and in every `RichText` gets an `accent_subtle` ground (`gui.py:723`, `instruments.py:411-412`), a token meant for accent tags. `instruments.Progress` fills a bar with `accent` (`:506`), but nothing creates one: the recording line is drawn by `gui.py:4116-4125`. | P2 | Decide whether the wordmark's glyph counts as the trace and say so in principle 1, or draw it in `text1`. Select text on `surface2`, as the report's inactive selection already does (`gui.py:724`). Delete `Progress`. |
| S2-08 | `frametrace/gui.py:1776` (with `:1723`), `:1787-1788`, `:1814`, `:1822-1823`, `:1913`, `:1918`, `:1996`; `:1978` | `SKILL.md:85` | Context menus set counts and shortcuts in their one font, `body_sm` Plex Sans (`gui.py:1978`): "Delete (5 runs)…", "3 selected · 5 runs", "Delete 5 runs…" with Del, "New group…" with Ctrl+G, "Measure the rest of … against it (4)", "Release the baseline (2 rows …)", "Delete all 12 captures…". A Tk menu has one font for every entry and accelerator. | P3 | Name native menus as an exception in `SKILL.md` and the model's Tk block, or drop the counts from menu labels (the tab hint and the delete banner carry them). |
| S2-09 | `frametrace/gui.py:2888`, `:2931` | `AGENTS.md:203-204` | The arrow between old and new values in System changes and In-game settings changed is `text4`: 2.88:1 in dark and 2.05:1 in light on `surface1`. It reads "changed to", and it is not disabled text, a placeholder or an empty marker. | P3 | `text3`, or keep `text4` under S1-03's wording, which allows decorative separators. |
| S2-10 | `frametrace/instruments.py:777-780`, `:786-789`, `:875-879`, `:353-355` | `components.md:651` (readout sub-line: caption, 12 px, mono), `:670` (scope axis: mono caption) | The scope's axis and time labels, the worst hitch's label and the readout's sub-line use `mono_xs` (8 pt, 10.7 px); the specs say caption size, 12 px (`mono_sm`). S1-21 found 10 px in the app-screen proof. | P3 | Use `mono_sm`, or write `mono_xs` into those specs once S1-11 names the role. |
| S2-11 | `frametrace/gui.py:3000-3003` | `design-model.yaml:307` (A in `text2`) | Compare's delta rows set capture A's value in `text3`; the model's `delta_row` says `text2`. Both pass on `surface1` (`text3` 4.94:1 dark, 4.92:1 light). | P3 | Make them agree. `text3` reads as "the older run", so changing the model may be the better fix. |
| S2-12 | `frametrace/theme.py:3-6`, `:24-45`; `tests/test_gui_parts.py:203-207` | hue Phase 7 (one source of truth) | `theme.py` says its values come from the model, and today all 56 match, but nothing checks it: the only palette test compares key sets and the mode-fixed values. A model change can leave the window behind with every test green. | P3 | A test that resolves the model's colour tokens and compares them with `DARK` and `LIGHT` (and `TYPE` with the Tk block once S1-12 adds it). PyYAML isn't a dev dependency (`pyproject.toml:23`): read the flat subset by hand, or ask Melvin before adding it. |
| S2-13 | `frametrace/theme.py:76`; `platform-mapping.md:324-325`, `:328` | hue Phase 8 (platform mapping matches the model and the code) | `platform-mapping.md:324-325` shows the Tk constants as `SPACE` with `3xl` 64 and `4xl` 96, plus a `RADIUS` dict. `theme.py:76` stops at `2xl` and has no `RADIUS`; every corner is square (0 px), which `platform-mapping.md:328` allows. | P3 | Make them agree: add `3xl`, `4xl` and `RADIUS` to `theme.py`, or say in `platform-mapping.md` that the window draws 0 px corners and keeps no radius constant. |
| S2-14 | `frametrace/theme.py:58-75`, `:109-111` | hue section 3, Type Scale (every token used, tracking specified) | `display` (30 pt) is defined, but no widget uses it. Tk has no letter-spacing: `track()` gives silk labels their 0.08em, but display's -0.02em, heading's -0.01em, caption's 0.01em and the tag's 0.04em (`design-model.yaml:150-155`, `:369`) are not applied. Whole points move subheading, body and label 0.3 to 0.7 px from the model, which is fine at this size. | P3 | Record in the model's Tk block (S1-12) which roles lose their tracking, and drop `display` or mark it as reserved. |

### Stage 1 findings in the code

Where stage 1 findings reach the window. Not counted again.

| Stage 1 | Code | What the code does |
|---|---|---|
| S1-01 (P1) | `frametrace/instruments.py:131-138` | Primary hover is `accent_hover`: light mode turns Start capture (`frametrace/gui.py:357-358`) and the text dialog's Save (`:4376`) brass #5E4800 under #141413 text (2.11:1). Correction to S1-01: Copy report is a secondary button (`:694`), so it doesn't change. |
| S1-02 (P1) | `frametrace/gui.py:990`, `:992`, `:996` (ground `:976`); `:1064`, `:1066` (`:1040`, `:1078`); `:1266`, `:1330-1331`, `:1335`, `:1340-1341`, `:1346`, `:1355` (`:1252`, `:1363`); `:3324`, `:3332`, `:3346`, `:3358`, `:3373`, `:3378` (`:3382`) | `text3` on `surface2` (4.45:1 dark, 4.35:1 light): a heading's metric, count and GROUP while its profile shows; BASELINE and its count while the header is hovered or its page shows; a bundle's runs, changes, BASE, SAME values, dim values and ×N on a selected or hovered row; the baseline page's runs, changes, keys and words on hover. |
| S1-03 (P1) | placeholders `frametrace/gui.py:417-419`, `:467`, `:688` (drawn at `frametrace/instruments.py:1083`); empty markers `instruments.py:349`, `:382-385`, `gui.py:854`, `:1337`; unknown values `gui.py:3135` | `text4` on `background` and `surface1`: 3.12:1 and 2.88:1 in dark, 2.28:1 and 2.05:1 in light. |
| S1-04 (P1) | `frametrace/gui.py:3484-3488`, `:3550-3556` (profile changes in `success` or `warning`), `:3645-3659` (Runs warnings in `warning`) | In light mode on `surface1`: success 4.49:1, warning 4.40:1, under 4.5:1. The hotkey note (`gui.py:438-440`, 4.89:1 on `background`) and the report's markers (`:736-737`) pass. |
| S1-06 (P2) | `frametrace/instruments.py:947` (tab underline); `frametrace/gui.py:1257-1259` (selected row's edge), `:981`, `:1043` (heading and baseline header while their page shows), `:1464`, `:1473` (drop target name and ring), `:4125` (recording line), `:781`, `:799`, `:2673` (CH1 swatches on the Average tile, the FPS and CH1 chips and Compare's B) | At rest the Summary shows the trace, Start capture, the active tab's underline, the selected row's edge and three CH1 swatches; with S2-07's glyph that is seven yellow marks, against one per screen (`AGENTS.md:200`). |
| S1-09 (P2) | `frametrace/instruments.py:21`; `frametrace/gui.py:2275-2276` | The info lamp is `text3`; an info banner is `surface1` with a `text3` edge. Both follow S1-09's proposed fix already. |
| S1-10 (P2) | `frametrace/theme.py:31` | `screen_text` and `hitch` live only in `theme.py`. |
| S1-11 (P2) | `frametrace/theme.py:66-71`, `:73-74` | Eight roles outside the model, listed in the type diff. |
| S1-12 (P2) | `frametrace/theme.py:58-75`; `frametrace/instruments.py:109` | The point sizes. Buttons are frames padded 14 by 7 px, not the `Primary.TButton` (16, 7) in `platform-mapping.md:293-311`: that sample is not the shipped code. |
| S1-15 (P2) | `frametrace/gui.py:514` (7 px grip), `:391`, `:1113` (10 px chevrons), `:2376` (tag padding 7 px), `:4356` (dialog padding 20 and 18 px), `:4359` (prompt gaps 6 and 14 px) | The off-scale component values `components.md` specifies, as shipped. |
| S1-22 (P2) | `frametrace/gui.py:345` | The top bar is 52 px, as the app-screen proof; `components.md:148` says 48. |
| S1-23 (P2) | `frametrace/theme.py:201-208` | Fields measure 31 to 32 px with 9 px sides (S2-03). |
| S1-24 (P2) | `frametrace/gui.py:2375-2377` | Header tags: `mono_xs` 400 at 10.7 px, padding 7 by 3 px, no tracking, 20 px tall by the fonts: a fourth variant. |
| S1-31 (P2) | `frametrace/instruments.py:79`, `:168` | The key cap's edge on the primary button mixes 35%. |
| S1-33 (P2) | `frametrace/gui.py:799`, `:803`, `:865` | Chips `CH1 FRAME`, `CH2 GPU`, `CH3 CPU`; title `FPS AND FRAME TIME` or `FRAME TIME`. |
| S1-35 (P2) | `frametrace/gui.py:4276-4297` | A copy confirms for 2 s in a box in the action row (lamp, "Report copied to the clipboard.", mono character count), not a floating toast. |
| S1-37 (P2) | `frametrace/gui.py:405`, `:426`, `:444`, `:460` | The rail's keys are `body_sm` in `text2`. |

### Inventory: off-grid padding and gaps (S2-01)

Every off-grid literal used as padding or a gap, by value. ×2: two on one line.

| px | Count | Where (files in `frametrace/`) |
|---|---|---|
| 12 | 43 | `gui.py` 353, 385, 480, 707, 794, 806, 811, 978, 2284, 2288, 2290 ×2, 2372, 2511, 2600, 2679, 2714, 2761, 2764, 2788, 2794, 2806, 2811, 2825, 2842, 2862, 2900, 2943, 2945, 3018 ×2, 3119, 3233, 3243, 3456, 3532, 3557, 3598, 3650, 3659, 4285; `instruments.py` 336, 624 |
| 1 | 2 | `gui.py` 3376; `instruments.py` 83 |
| 3 | 9 | `gui.py` 870, 2377, 2772; `instruments.py` 352, 410, 765 ×2, 883 ×2 |
| 5 | 12 | `gui.py` 987, 1072, 1333, 1342, 2740, 2748, 2842, 3476, 3486, 3551; `instruments.py` 83; `theme.py` 207 |
| 6 | 44 | `gui.py` 453, 475, 490, 801, 872, 984, 1034, 1267, 1277, 1327, 1357, 2234, 2378, 2462, 2528, 2532, 2679, 2736, 2747, 2774, 2775, 2998, 3021, 3215, 3286, 3289, 3309 ×2, 3333, 3336, 3338, 3347, 3357, 3376, 3456, 3487, 3613, 3636, 4359; `instruments.py` 344, 778, 876 ×2; `theme.py` 308 |
| 7 | 8 | `gui.py` 870, 2376, 2771, 2881, 2922, 4286; `instruments.py` 109, 787 |
| 9 | 2 | `gui.py` 3369; `instruments.py` 1095 |
| 10 | 29 | `gui.py` 496, 654, 662, 707, 794, 811, 842, 978, 1327, 2532, 2732, 2761, 2825, 2830, 2868, 2882, 2911, 2923, 3472, 3476, 3546, 3551, 3607, 4289, 4293; `instruments.py` 109, 118, 230, 348 |
| 11 | 3 | `gui.py` 496, 993, 1067 |
| 14 | 16 | `gui.py` 349, 385, 725, 759, 761, 2520, 2732, 2867, 2910, 3203, 3206, 3466, 3544, 4359; `instruments.py` 109, 624 |
| 17 | 1 | `gui.py` 2284 |
| 18 | 2 | `gui.py` 654, 4356 |
| 20 | 5 | `gui.py` 348, 3219, 3614, 3631, 4356 |

### Count

| Severity | Findings |
|---|---|
| P1 | 0 |
| P2 | 7 |
| P3 | 7 |

No new P1: the contrast failures in the code are stage 1's S1-01 to S1-04, all four live in the
window (see "Stage 1 findings in the code"). The biggest new item is S2-01: spacing never goes
through `theme.py`, and 176 literals sit off the grid. S2-05 and S2-06 are the user-visible
rule breaks: hotkeys and counts in Plex Sans, and two menu entries people read drawn in
`text4`.

## Stage 3: component tear-down (2026-11-30)

Branch `fix/design-audit` at `273443d` (stage 2). Nothing was changed; this section only
records findings. Question: for every component the window ships, does `gui.py` and
`instruments.py` draw what `components.md` specifies?

### Method

- Rules: hue `SKILL.md` Phase 2 (Component Inventory: a Tear-Down Sheet for every component
  the product has, with its observed values and states; a Derived Design for every component
  the spec lacks, justified by named principles); `components.md` as the spec; the design
  system's principles (`SKILL.md` section 1, numbered 1 to 7), craft rules and anti-patterns
  for the derivations.
- Inventory: every widget class in `instruments.py` and every function in `gui.py` that builds,
  renders, fills or pops up something (`_build_*`, `render_*`, `fill_*`, `_*_menu`,
  `show_note`, `TextDialog`), matched to a `components.md` section. A component counts as
  documented when a section names it.
- Values read from the code: colour keys, font roles (`theme.TYPE`, points to pixels at
  96 DPI), padding, borders (`highlightthickness`), and every state the code paints (hover,
  pressed, selected, focus, disabled, empty, no data). Radius rows are left out of the
  sheets: every corner the window draws is square (0 px), already recorded once as S2-13.
- Sizes: measured with Tk 8.6 under Xvfb at 96 DPI with the bundled Plex fonts registered.
  Plex Medium and SemiBold don't load under Linux Tk, so their roles were measured with Plex
  Regular of the same family: every Plex face has the same 1.30 em line, so heights hold and
  widths run slightly narrow. Windows rounds line heights from the font's metrics and can
  differ by 1 px (`mono_sm`: 17 px measured, 16 px by the fonts).
- Sheets: one per component. Match is `yes`; `no` with the finding that records it (an S3 row
  below, or the stage 1 or 2 ID it repeats, not counted again); or `—` where `components.md`
  says nothing (the code's value is recorded). A `yes` can still name an earlier finding
  that touches the same property, such as a contrast failure.
- Paths as in stage 2. In a sheet's `components.md` column, a bare `:n` is a line of
  `components.md`; in the Code column, a bare `:n` is a line in the file named last in the
  same cell.

### Inventory

| `components.md` section | Drawn by | Sheet |
|---|---|---|
| 1 Buttons | `FlatButton` (`instruments.py:88-203`) | T01 |
| 3 Inputs | `ttk.Entry`, `placeholder()` (`theme.py:201-216`, `instruments.py:1076-1114`) | T02 |
| 13, 36 Select and chevron; 7 Dropdown | `ttk.Combobox` and its list (`theme.py:218-311`) | T03 |
| 10 Checkbox | `Check` (`instruments.py:269-323`) | T04 |
| 5, 16 Tabs | `Tabs` (`instruments.py:888-947`), tab hint (`gui.py:657-659`) | T05 |
| 5 Navigation bar, 8 Loading | top bar and recording line (`gui.py:343-364`, `:4056-4125`) | T06 |
| 37, 38 Rail order, 47 | rail controls and the goal row (`gui.py:372-476`, `:661-701`) | T07 |
| 38 List header | `gui.py:484-506` | T08 |
| 38 Heading and shelf | `_group_head` (`gui.py:970-1004`) | T09 |
| 4, 38 Row, bundle, a bundle's runs | `_rail_row` (`gui.py:1235-1395`) | T10 |
| 48 Baseline layer | `_layer_head`, `_tree_gap`, `_well_foot` (`gui.py:1007-1094`) | T11 |
| 27 Readout | `Readout`, `_group_readouts` (`instruments.py:326-387`, `gui.py:818-843`) | T12 |
| 28 Scope, 31 Reference trace | `Scope` (`instruments.py:603-885`), scope panel (`gui.py:789-811`, `:861-903`) | T13 |
| 29 Lamp, 19 Status dot | `Lamp` (`instruments.py:59-71`) | T14 |
| 30 Split bar | `SplitBar` (`instruments.py:446-472`), legend (`gui.py:2453-2480`) | T15 |
| 6 Tags | header tags (`gui.py:2374-2378`) | T16 |
| 7 Dropdown / Popover (context menus) | `Menu`, `_menu` (`gui.py:91-114`, `:1972-1979`) | T17 |
| 39 Text dialog, 7 Modal | `TextDialog` (`gui.py:4341-4397`) | T18 |
| 8 Error, 21, 40, 42 Banners | `render_setup` (`gui.py:2257-2291`) | T19 |
| 22 Toast | `show_note` in the action row (`gui.py:4276-4305`) | T20 |
| 32 Delta row | `_delta_row`, `DeltaBar` (`gui.py:2987-3030`, `instruments.py:510-557`) | T21 |
| 3 Multiline, 14 Textarea | the report viewer (`gui.py:710-738`, `:3052-3072`) | T22 |
| 35 Scrollbar | `ThinScrollbar`, `ScrollFrame` (`instruments.py:950-1073`) | T23 |
| 34 Numbers in prose | `RichText`, `_rich` (`instruments.py:390-443`, `gui.py:2970-2985`) | T24 |
| 33 Compare view, 43 | `fill_compare` (`gui.py:2659-2963`) | T25 |
| 45 Runs | `_fill_runs` (`gui.py:3587-3660`) | T26 |
| 46 Game profile | `render_profile`, `fill_profile` (`gui.py:3417-3585`) | T27 |
| 50 Baseline page | `render_layer`, `fill_layer` (`gui.py:3145-3413`) | T28 |
| 4 Data row, 41 Game tab | `_fill_sections`, `_section_box` (`gui.py:3086-3141`) | T29 |
| 49 Summary page | `_build_summary`, `fill_summary`, `_fill_checks` (`gui.py:748-859`, `:2397-2536`) | T30 |
| 38 Rail order, 42 Foot row | `_render_foot` (`gui.py:2218-2234`) | T31 |
| 8 State patterns, 25 Skeleton | empty, recording, analysing, error and disabled views | T32 |

Drawn, but no `components.md` section describes it (Derived Designs below): the segmented
control (D3-01), the key cap (D3-02), the wordmark (D3-03), the channel chip's states (D3-04),
the readout's step-down size (D3-05), the rail's empty state (D3-06), the scope's other
messages (D3-07), the capture header (D3-08), the report viewer's markup (D3-09).

In `components.md`, not drawn by the window: the destructive button (section 1), featured and
compact cards (2), the bottom sheet and the modal backdrop (7), selected and status tags (6),
the toggle (9), radio (11), slider (12), editable textarea (14), the table's sort indicator
(15), breadcrumb (17), avatar sizes (18: one 36 px tile instead, S3-18), badges (19), tooltip
(20), the floating toast (22: an action-row note instead, T20), the 4 px progress bar with
labels (23: `instruments.Progress` exists but nothing creates it, S2-07), the spinner (24) and
the accordion (26). Section 44 (the answer block) is drawn by the AI, not the window.

### Tear-down sheets

#### T01 Buttons (section 1): `FlatButton`

Measured: primary 34 px, primary with its key cap 34 px, secondary 34 px, ghost 34 px, small
28 px.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Primary fill, text | `--trace`, `--on-accent` (`:11`) | `trace`, `on_accent` (`instruments.py:137`, `:156`) | yes |
| Secondary fill, text, border | `--surface2`, `--text1`, 1px `--border-visible` (`:12`) | the same (`instruments.py:140`, `:159`, `:149`) | yes |
| Ghost fill, text, border | transparent, `--text2`, none (`:13`) | the parent's ground, `text2`, a ring in the fill colour (`instruments.py:141`, `:158`, `:146`) | yes |
| Height | 36px; ghost 32px; small 28px (`:11-13`, `:22-23`) | 34 px for primary, secondary and ghost alike; small 28 px (`instruments.py:106`, `:109`) | no: S2-03 (36), S3-12 (ghost 32) |
| Padding | 0 16px, small 0 12px (`:24-25`) | 14 by 7 px plus the 1 px ring; small 10 by 4 (`instruments.py:109`) | no: S2-03 |
| Font | Plex Sans 600, 13px (`:26`) | `button`: Plex Sans SemiBold 10 pt, 13.3 px (`theme.py:67`) | yes |
| Hotkey cap | mono key cap in `--on-accent` at 60% (`:29`) | `KeyCap` in `mono_xs`, `on_accent` text, ring `on_accent` mixed 35%, 10 px from the right edge (`instruments.py:78-79`, `:118`, `:168`) | no: S1-31 |
| Hover | primary brand.400; secondary `--surface3`; ghost `--text1` on `--surface2` (`:35`) | `accent_hover` (brand.400 dark, brand.800 light); `surface3`; `text1` on `surface2` (`instruments.py:131-141`, `:157-159`) | no in light mode: S1-01 |
| Pressed | primary brand.600; secondary `--surface1`; 100ms ease-out (`:36`) | `accent_pressed` #C9A10E (brand.600); `surface1`; at once (`instruments.py:133`, `:140`) | no (timing): S3-14 |
| Disabled | `--text4` text, `--surface1` fill, `--border` border; primary loses its yellow (`:37`) | the same; a ghost keeps its parent's ground; the key cap goes `text4` with a `border_visible` ring (`instruments.py:129-130`, `:147-148`, `:153-154`, `:171`) | yes |
| Focus | 1px `--accent` outline, 2px offset (`:38`) | Tk's highlight ring: 1 px `accent` at 0 px, drawn in place of the border (`instruments.py:106-107`) | no: S3-04 |
| The primary per view | Start capture; Copy report in the report view; "Stop" while recording (`:16`) | Start capture on every view; Copy report is secondary (`gui.py:357-358`, `:694`); "Stop capture" (`:4086`); "Analyzing", still lit, while analysing (`:4093`) | no: S3-28, S3-02 |

Conclusion: colours and the disabled state follow the spec. Size, focus, timing, and the
button's label and state while analysing don't.

#### T02 Text field (section 3): `ttk.Entry`, `Mono.TEntry`

Measured: 32 px with `body_sm`, 31 px with `mono_sm`.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | 36px (`:76`) | 32 or 31 px (`theme.py:207`) | no: S2-03 |
| Background | `--background` (`:77`) | `background` (`theme.py:202`) | yes |
| Border | 1px `--border-visible` (`:78`) | `border_visible` (`theme.py:204`) | yes (contrast: S1-05) |
| Padding | 0 12px (`:80`) | 8 by 5 px plus the border: 9 px to the text (`theme.py:207`) | no: S2-03 |
| Font | Plex Sans 400 13px; Plex Mono for technical values (`:81`) | `body_sm` 13.3 px for the user's words, `mono_sm` 12 px for the exe and the target (`gui.py:411`, `:462`, `:682`) | yes |
| Text | `--text1` (`:83`) | `text1` (`theme.py:203`) | yes |
| Placeholder | `--text4` (`:82`) | `text4` in the field's font, 9 px in (`instruments.py:1083`, `:1095`) | yes (contrast: S1-03) |
| Label | silk 11px `--text3`, 8px above the field (`:86`) | the rail's key column: `body_sm` `text2` left of the field (`gui.py:405`, `:426`, `:444`, `:460`) | no: S1-37 |
| Hover | border `--text4` (`:93`) | `text4` (`theme.py:212`) | yes |
| Focus | border `--accent`, no glow (`:94`) | `accent` (`theme.py:212`) | yes |
| Error | border `--error`, helper text in `--error` with a warn lamp (`:95`) | no error border; the hotkey's note is a caption in `warning` with no lamp (`gui.py:438-441`, `:4003`, `:4010`) | no: S3-03 |
| Disabled | `--surface1` fill, `--text4` text (`:96`) | no entry is ever disabled | — |

Conclusion: colours and the hover and focus states follow; size, padding, labels and the
error state don't.

#### T03 Select, chevron and list (sections 13, 36, 7): `ttk.Combobox`

Measured: 32 px with `body_sm`, 31 px with `mono_sm`.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | 36px (`:333`) | 32 or 31 px (`theme.py:207`, `:218`) | no: S2-03 |
| Background, border | `--background`, 1px `--border-visible` (`:334-335`) | the same (`theme.py:202`, `:204`, `:218`) | yes |
| Value font | Plex Mono for hotkeys and seconds (`:337`) | `mono_sm` for the hotkey and the length; `body_sm` for the goal, benchmark, advice and group fields (`gui.py:432`, `:451`, `:671`, `:411`, `:2955`, `:4363`) | yes |
| Chevron | `ti-chevron-down` 16px in `--text3`, `--text1` on hover, inside the field (`:338`, `:755`) | a 16 px image in `text3`, `text1` on hover and press, `text4` disabled; its strokes are 2 px (`theme.py:284-309`) | no (stroke): S3-09 |
| Hover | border `--text4` (`:345`) | `text4` (`theme.py:221`) | yes |
| Open | border `--accent`, the chevron turns 180deg in 100ms (`:346`) | the chevron goes `text1`; it doesn't turn | no: S3-14 |
| Focus | border `--accent` (`:347`) | `accent` (`theme.py:221`) | yes |
| Disabled | `--surface1`, `--text4` (`:348`) | `surface1` field, `text4` value and chevron (`theme.py:222-223`, `:304`) | yes |
| Error | border `--error` (`:349`) | none: the hotkey field keeps its border | no: S3-03 |
| After a pick | plain `--text1`, no selection, focus back to the window (`:350`) | `_settle` clears the selection and moves focus; read-only selection colours mapped (`theme.py:165-173`, `:226-227`, `:276`) | yes |
| List ground, hover | `--surface1`; item hover `--surface2` (`:196`, `:201`) | listbox `surface1`; the active item `surface2` with `text1` (`theme.py:268-271`) | yes |
| List font | — (words are Plex Sans: `SKILL.md:50`) | `mono_sm` for every list (`theme.py:272`): goal names, benchmark tags and AI names in Plex Mono | no: S3-05 |
| List item | 32px tall, 0 12px (`:199-200`) | one line of `mono_sm` (16 to 17 px), no side padding (listbox rows) | no: S3-06 |
| List ring | level 2 ring (`:197`) | not styled in `theme.py`: clam's popdown frame | no: S3-06 |
| List scrollbar | section 35: 6px, no arrows (`:748`) | `Vertical.TScrollbar`: 10 px arrows, `surface2` thumb (`theme.py:256-267`) | no: S3-07 |

Conclusion: the field follows the spec apart from its size and the error state; the list
under it is a plain Tk listbox in the wrong family, size and scrollbar.

#### T04 Checkbox (section 10): `Check`

Measured: 20 px tall (16 px box, 18 px label line, 1 px ring).

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Size | 16x16px (`:258`) | `px(16)` (`instruments.py:278`) | yes |
| Border | 1px `--border-visible` (`:260`) | `border_visible` outline (`instruments.py:322-323`) | yes (contrast: S1-05) |
| Checked fill | `--text1` (`:261`) | `text1` (`instruments.py:315`) | yes |
| Checkmark | 2px `--background` strokes, butt ends (`:262`) | a 2 px `background` line, butt caps, miter joins (`instruments.py:317-320`) | yes |
| Label | `--body-sm`, 8px gap (`:263`) | `body_sm` `text1`, 8 px (`instruments.py:283-284`) | yes |
| Hover | border `--text3` (`:273`) | `text3` while unchecked (`instruments.py:322`) | yes |
| Focus | 1px `--accent` outline, 2px offset (`:274`) | a 1 px `accent` Tk ring at 0 px around box and label (`instruments.py:275-276`) | no: S3-04 |
| Indeterminate, disabled | `:275-276` | not drawn: no checkbox is mixed or disabled | — |

Conclusion: matches the spec apart from the focus ring.

#### T05 Tabs and tab hint (sections 5, 16): `Tabs`

Measured: 33 px (8 + 14 + 8 px label, 2 px underline, 1 px rule).

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Names | `SUMMARY`, `REPORT`, `COMPARE` (`:135`) | Summary, Report, Game, System, Compare (`gui.py:86`) | no: S3-28 |
| Height | 36px (`:136`, `:406`) | 33 px (`instruments.py:902-903`, `:911`) | no: S3-13 |
| Labels | `--label` style (`:136`, `:407`) | silk (`instruments.py:901`) | yes |
| Gap | 24px (`:136`, `:408`) | 24 px (`instruments.py:900`) | yes |
| Bottom rule | 1px `--border` (`:136`) | `rule()` in `border` (`instruments.py:911`) | yes |
| Active | `--text1` and a 2px `--accent` underline, full label width, butt ends (`:142`, `:409`, `:416`) | `text1` and a 2 px `accent` frame as wide as the label (`instruments.py:941`, `:947`) | yes (2 px unscaled: S2-02) |
| Inactive, hover, disabled | `--text3`, `--text2`, `--text4` (`:143-145`, `:417-420`) | the same; an arrow cursor when disabled (`instruments.py:943-946`) | yes |
| Focus | 1px `--accent` outline around the label (`:419`) | none: tabs don't take focus; Ctrl+Tab cycles them (`gui.py:231-236`) | no: S3-04 |
| Hint | silk `--text3` right of the tabs, only when it fits whole (`:410`) | silk `text3`, `_fit_hint` (`gui.py:657-659`, `:2574-2584`) | yes (Sans keys: S2-05) |

Conclusion: colours and states follow; the bar is 3 px short, the tab list in the spec is out
of date, and the tabs can't be focused.

#### T06 Top bar and recording line (sections 5, 8, 23)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | 48px (`:148`) | 52 px (`gui.py:345`) | no: S1-22 |
| Ground | `--background` (`:148`) | `background` (`gui.py:345`) | yes |
| Left | the wordmark (`:148`) | the wordmark 20 px in, then a 1 px `border` rule with 24 px either side (`gui.py:348-349`) | yes |
| Status | lamp and state text, centre left (`:148`) | lamp, silk word in `text1` (Ready, Rec, Analyzing, Setup), a caption hint in `text3` with a key cap (`gui.py:350-355`, `:4061-4112`) | yes (S2-05) |
| Right | the primary action (`:148`) | Start capture 16 px from the edge, and the Dark / Light segmented switch 16 px left of it (`gui.py:357-364`) | no: S3-28 |
| Recording | lamp `--error` with `REC`; elapsed / length in mono; a 2px `--accent` line for a fixed length (`:215`, `:579`) | lamp `error`, silk Rec, `00:12 / 00:30` in `mono_sm` `text1`, "press F10 to stop" with a key cap; a 2 px `accent` line under the bar, none for a manual capture (`gui.py:4076-4086`, `:4116-4125`, `:328-331`) | yes |
| Analysing | lamp `--info` with `ANALYZING` (`:216`) | lamp `info` (`text3`), silk Analyzing and a caption sentence (`gui.py:4087-4092`) | yes |

Conclusion: matches apart from the height and the theme switch the spec doesn't list.

#### T07 Rail controls and the goal row (sections 37, 38, 42, 47)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| RECORDING | silk title with a chevron; folds; mono summary `F10 · 30 s · auto` when folded; opens when the hotkey needs attention (`:774`) | silk, a 10 px `text3` chevron, `mono_xs` `text3` summary on the right (`gui.py:389-398`, `:583-603`) | yes (stroke: S3-09) |
| Benchmark field | first row, 8px under the title; key in `--text2`; editable select in `--body-sm`; hint in `--text4` in Plex Sans (`:894`) | 8 px; `body_sm` `text2` key; `body_sm` combobox; `body_sm` `text4` hint (`gui.py:402-419`) | yes (S1-03, S1-37) |
| Length | a segmented control for Fixed / Manual (`:300`) | `Segmented`, a `mono_sm` combobox and `s` in `mono_sm` `text3` (`gui.py:445-457`) | yes (control: D3-01) |
| Checkboxes | Beep on start and stop, then Share (`:836`) | Beep 8 px below, Share 6 px below it (`gui.py:468-475`) | yes |
| Goal | action row: silk `GOAL`, the select, a 1px `--border` rule 16px either side, then Copy (`:763`) | silk Goal, 8 px, a read-only `body_sm` select, a rule 16 px either side, Copy (`gui.py:665-695`) | yes |
| Target | 6-character mono field, `FPS` in `--text3`, placeholder `Hz` in `--text4` mono (`:765`) | `Mono.TEntry` 6 wide, `FPS` in `mono_sm` `text3`, `Hz` in `mono_sm` `text4` (`gui.py:678-689`) | yes (S1-03) |

Conclusion: matches; the gaps are the field sizes and labels in T02 and T03.

#### T08 Captures list header (section 38)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Title | silk `CAPTURES` and the run count in mono `--text3` (`:776`) | silk, `mono_xs` `text3`, 6 px apart (`gui.py:488-490`) | yes |
| Column heads | silk `--text3`: the goal's metric with its unit, `VS BASE` over the change column (`:776`) | silk `text3`, right edges matched to the rows' columns (`gui.py:491-505`, `:915`) | yes |
| While dragging | the heads give way to what the drop does, in mono `--text1` (`:776`) | `mono_xs` `text1`, cut to fit (`gui.py:506`, `:1426-1442`) | yes |

Conclusion: matches.

#### T09 Heading and shelf (section 38)

Measured: 28 px (an 18 px name with 5 px above and below).

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Shelf | 1px `--border` above every heading but the first, 12px above, 4px below, inset 8px left and 10px right (`:777`) | `rule()` in `border`, inset 8 and 10, 12 px above, the heading's 4 px below (`gui.py:977-980`) | yes |
| Chevron | 10px, 1.5px stroke, square caps, `--text3`; right folded, down open (`:778`) | a 10 px canvas, stroke `max(1, px(1.5))` = 2 px, projecting caps, `text3` (`gui.py:1110-1122`) | no: S3-09 |
| Name | Plex Sans Medium body-sm (`group`), `--text1`, ellipsis (`:778`) | `group`, `text1`, `_fit` (`gui.py:985-987`) | yes |
| Right | count in mono `--text3`, or the metric in silk `--text3`; `GROUP` in silk `--text3` before it (`:778`) | `mono_xs` `text3` or silk `text3`; GROUP 8 px before (`gui.py:988-998`) | yes |
| Spacing | 4px above, 2px below (`:778`) | `pady=(4, 2)` (`gui.py:980`) | yes |
| Profile shown | `--surface2` and the 2px `--accent` edge (`:778`) | `surface2`, a 2 px `accent` frame (`gui.py:976`, `:981`) | yes (S1-02, S2-02) |
| Hover | — | none; rows and baseline headers turn `surface2` | — (S3-11) |
| Drop target | a yellow name (`:784`) | the name in `accent` (`gui.py:1461-1464`) | yes (S1-06) |

Conclusion: matches apart from the chevron's stroke; the missing hover is a spec gap.

#### T10 Rows: run, bundle, a bundle's run (sections 4, 38)

Measured: 30 px with a Plex Sans name, 29 px with a mono one (28 px by the fonts).

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | a 28px row, taller for a long name (`:782`) | one line's height times the lines, plus 6 px above and below (`gui.py:1275-1278`) | no: S3-10 |
| Gutter | 6px + 16px per level + a 10px chevron and 8px (`:782`) | `first + step * level + px(18)` (`gui.py:1267-1268`) | yes |
| Guides and ticks | heading and bundle guides in `--border-visible`, a baseline's in `--ref-line`; ticks; the last guide stops at its tick (`:781`) | the same (`gui.py:928`, `:944`, `:962`, `:1291-1300`) | yes |
| Bundle chevron | at the bundle's own step (`:781`) | `text3`, 2 px stroke (`gui.py:1301-1310`) | no: S3-09 |
| Name | label `body_sm`, change or time in mono; `--text1` named, `--text2` a time, `--text3` a bundle's run; wraps to 3 or 2 lines (`:785`) | the same (`gui.py:1171`, `:1265-1266`, `:1350-1352`) | yes |
| ×N | mono `--text3` right after the name (`:786`) | `mono_xs` `text3`, 6 px after (`gui.py:1354-1358`) | yes |
| Value | mono `--text1`, right-aligned, fixed column (`:787`) | `mono_sm` `text1`; `text3` for a bundle's run or no value (`gui.py:1343-1348`) | yes |
| No value | `---` in `--text4` (`:605`) | `---` in `text3` (`gui.py:1343-1346`) | no: S1-03 (the code already uses the proposed `text3`) |
| Change | lamp and `mono_xs`; number `--text2`, `--text3` for `SAME`; silk `BASE`; `n/a` in `--text4`; empty when alone (`:788`) | the same, the lamp 5 px before (`gui.py:1327-1342`) | yes (S1-02, S1-03) |
| A bundle's run | its difference in `--text3`, no lamp; or a warning lamp and `out` in `--text2` (`:783`) | the same (`gui.py:1328-1333`) | yes |
| Hover | `--surface2` (`:122`) | `surface2`, edge included (`gui.py:1360-1372`) | yes |
| Selected | `--surface2` and the 2px `--accent` left edge (`:782`) | the same (`gui.py:1252-1259`) | yes (S2-02) |
| Several selected | the row clicked last keeps the accent; the others a 2px `--border-visible` edge (`:792`) | the same (`gui.py:1257-1258`) | yes |
| A / B | mono (`:782`) | `mono_xs` `text1` on the heading's guide, on a 10 by 14 px plate (`gui.py:1311-1316`) | yes |
| Drop ring | a 1px `--accent` ring over the row's edges (`:782`) | four 1 px `accent` frames, placed (`gui.py:1465-1475`) | yes |
| Drag | starts after 6px (`:784`) | `px(6)` (`gui.py:1415`) | yes |

Conclusion: the tree, colours and states follow; rows are 1 to 2 px taller than specified,
and a Sans row and a mono row differ.

#### T11 Baseline layer (section 48)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Well | `--surface1` from under the heading's name to the edge; 4px of well under the last row; 4px of housing above the header and below the well (`:907`) | `surface1` from `_well_x()`; 4 px gaps (`gui.py:1007-1009`, `:1023-1025`, `:1033`) | yes |
| Header | 28px (`:908`) | `px(28)` (`gui.py:1036`) | yes |
| Chevron | at the layer's step; folds the layer (`:908`) | `text3`, 2 px stroke (`gui.py:1052-1061`) | no: S3-09 |
| Swatch | 8px `--ref` (`:908`) | `swatch(row, t, "ref")`, 8 px before the word (`gui.py:1062-1063`) | yes |
| BASELINE | silk `--text3` (`:908`) | silk `text3` (`gui.py:1064`) | yes |
| Name | `--text2`, Plex Sans for words, mono for a change (`:908`) | `text2`, `body_sm` or `mono_sm` (`gui.py:1069-1072`) | yes |
| Count | mono `--text3`, right (`:908`) | `mono_xs` `text3` (`gui.py:1066-1067`) | yes |
| Hover | `--surface2` (`:908`) | `surface2` (`gui.py:1075-1081`) | yes (S1-02) |
| Page shown | `--surface2` and the 2px `--accent` edge (`:908`) | the same (`gui.py:1040`, `:1043`) | yes (S2-02) |
| Guide | 1px `--ref-line` from under the chevron, a tick to each row (`:909`) | `ref_line` (`gui.py:1053-1054`, `:944`) | yes |
| Rows | bound rows newest first, then the baseline with silk `BASE` (`:910`) | the same (`gui.py:942-945`, `:1334-1335`) | yes |
| Colour | tone and the REF neutral only (`:914`) | `surface1`, `ref`, `ref_line` and text tokens | yes |

Conclusion: matches apart from the chevron's stroke.

#### T12 Readout and its group legends (section 27)

Measured: 112 px with a value and a sub-line.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Container | `--surface1`, 1px `--border`, padding 12px 16px (`:647`) | the same (`instruments.py:330-337`) | yes |
| Label | silk `--text3`, an optional 8px channel swatch (`:648`) | silk `text3`; the swatch 6 px before it (`instruments.py:342-346`) | yes (6 px: S2-01) |
| Value | `--readout` 32px Plex Mono 500, `--text1` (`:649`) | `readout`: Plex Mono Medium 22 pt, 29.3 px, `text1` (`theme.py:72`) | no: S1-12 |
| Value too wide | — | steps down to `readout_sm`, 21.3 px (`instruments.py:365-374`) | — (D3-05) |
| Unit | `--caption` `--text3`, 4px after the value (`:650`) | `mono_sm` (Plex Mono 12 px) `text3`, 4 px after (`instruments.py:351-352`) | no: S3-16 |
| Sub-line | `--caption` `--text3` mono (`:651`) | `mono_xs` 10.7 px `text3` (`instruments.py:353-356`) | no: S2-10 |
| Empty | `---` in `--text4` (`:652`) | `---` and the unit in `text4` (`instruments.py:382-385`) | yes (contrast: S1-03) |
| Groups | a silk legend and a 1px `--border-visible` rule, 8px above the tiles, 16px between groups, 8px between tiles (`:653`) | the same; the rule starts 10 px after the word (`gui.py:818-843`) | yes |

Conclusion: matches apart from the type sizes, which stages 1 and 2 recorded, and the unit's
family.

#### T13 Scope, legend and reference trace (sections 28, 31)

Measured from the code: margins 14 px top, 26 px bottom; 312 px split, 184 px alone.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Background | `--screen` in both modes (`:659`) | `screen` (`instruments.py:622`) | yes |
| Split screen | 16px between the panes; both 4 divisions of 32px; the FPS pane adds 128px (184 → 312) "so frame time keeps its size" (`:660`) | a 16 px gap, `SPLIT_EXTRA` 128: panes of 128 px split, but frame time alone is 144 px (`instruments.py:618-628`, `:692-697`) | no: S3-22 |
| Fit | each pane fits only what's on (`:661`) | `peak_ms()` (`instruments.py:656-672`) | yes |
| Graticule | 1px `--graticule`; 4 divisions down; across 10 empty, else one per half time step; five minor ticks a division on the centre line (`:662`) | the same; ticks −2 to +3 px in `screen_text` mixed 45% into the screen (`instruments.py:709-727`, `:744-754`) | yes (tick colour: S3-23) |
| FPS line | one 1.5px `--ch1` line, no band or bloom; round steps from 0; unit on the top label (`:663`) | 2 px `ch1` (`instruments.py:813`, `:837`); steps (`:572-581`) | no: S2-04 |
| Traces | `--ch1`, `--ch2`, `--ch3`, 1.5px, butt caps (`:664`) | CH1 2 px, CH2 and CH3 1 px, butt caps (`instruments.py:848-855`) | no: S2-04 |
| CH1 band | in the layer order (`:668`); no fill given | `ch1` mixed 18% into the screen (`instruments.py:839-846`) | — (S3-23) |
| Bloom | a 4px blur at 35% (`:665`) | a 4 px line mixed 35% (`instruments.py:854`) | no: S2-04 |
| Hitch marker | a 1px dashed `--warning` line down both panes; above 20, a 6px `--warning` rug (`:666`) | `hitch` (amber.500 in both modes) mixed 70% into the screen, dash (3, 3); the rug in full `hitch` (`instruments.py:820-827`) | no: S1-10, S2-02, S3-23 |
| Hitch tick | the worst 20, 1px, CH1 at 50%; the worst in full CH1 with a mono label; a 6px caret off the pane (`:667`) | the same; the label `mono_xs` in `hitch` orange on a screen-coloured plate (`instruments.py:859-885`) | no: S2-10 (size), S3-23 (colour) |
| Layers | bottom to top as listed (`:668`) | the same order (`instruments.py:814-855`) | yes |
| Legend | chips `FPS`, `CH1 FRAME`, `CH2 GPU`, `CH3 CPU` with 8px swatches; title `FPS AND FRAME TIME` or `FRAME TIME` (`:669`) | the same (`gui.py:798-804`, `:861-866`) | yes (S1-33 against the model) |
| Chip states | — | on, off, no data (`gui.py:889-903`) | — (D3-04) |
| Axis | each pane's values on the left in mono `--caption` `--text3`; a margin of at least 46px; time once (`:670`) | `mono_xs` in `screen_text`; `max(46, widest + 12)` (`instruments.py:737-790`) | no: S2-10, S1-10 |
| Scale | mono `--caption` beside the legend; steps aside when it doesn't fit (`:671`) | `mono_xs` `text3`; `_fit_scope_head` (`gui.py:805`, `:2586-2602`) | no: S3-24 |
| Empty message | a centred mono line (`:211`) | `mono_sm` in `screen_text` on a screen-coloured plate (`instruments.py:756-769`) | yes |
| REF | `--ref`, a 1.5px median, no band; legend `REF A` then `CH1 B`; one scale (`:698-701`) | `ref` at 2 px in both panes (`instruments.py:835-836`, `:851-852`); two static chips (`gui.py:2765-2776`) | no: S2-04 (width), S3-25 (chips) |

Conclusion: the screen's structure follows the spec. Widths, label sizes, the split's
arithmetic and several drawn values don't, or aren't written down.

#### T14 Lamp (sections 19, 29): `Lamp`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Size | 8x8px (`:678`) | `px(8)` (`instruments.py:63`) | yes |
| Radius | 1px (`:679`) | 0 | no: S1-13 |
| Colours | `--success` ok, `--warning` warn, `--error` error or recording, `--text4` idle (`:680`) | the `LAMP` map, plus info in `text3` (`instruments.py:21`) | yes (info: S1-09) |
| Pairing | always followed by a word or a sentence (`:681`) | every lamp has one; in the rail's change column, a mono number (`gui.py:1341-1342`) | yes |
| Truth | the lamp carries the status (`SKILL.md:30`) | the copy note's lamp is always ok, failures included (`gui.py:4289`) | no: S3-01 |

Conclusion: matches apart from the radius and the copy note's lamp.

#### T15 Split bar and legend (section 30): `SplitBar`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | 8px (`:687`) | `px(8)` (`instruments.py:450`) | yes |
| Segments | `--ch2` GPU, `--ch3` CPU, `--text4` waiting (`:688`) | the same (`instruments.py:468`) | yes |
| Gaps | 1px `--background` between segments (`:688`) | 1 px of the canvas's own ground (`surface1`); the last segment also stops 1 px short (`instruments.py:471`) | no: S3-19 |
| Ends | butt, radius 0 (`:689`) | rectangles (`instruments.py:471`) | yes |
| No GPU busy data | silk `NO GPU BUSY DATA` in `--text3` and the CPU's busy time (`:690`) | Summary: an empty `surface2` bar, silk `text3`, `mono_xs` CPU busy (`instruments.py:464-466`, `gui.py:2472-2480`); Compare: "no GPU busy data" in lower-case `mono_xs`, no bar (`gui.py:2852-2855`) | no: S3-19 |
| Legend | swatch, label, mono %, the median time in mono `--text3`; 24px apart, one a line when narrow (`:690`) | swatch 6 px before a caption `text3` label, `mono_xs` % in `text1`, `mono_xs` `text3` time; `_flow` 24 px, 4 px between stacked lines (`gui.py:2459-2471`, `:2608-2629`) | yes |
| Place | inside the verdict panel, full width under the sentence (`:691`) | 16 px sides, 16 px below (`gui.py:762-767`) | yes |

Conclusion: matches apart from the gap colour and the two no-data forms.

#### T16 Tag (section 6): the header's display-path tags

Measured: 20 px.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Height | 20px (`:157`) | 20 px | yes |
| Padding | 0 6px (`:158`) | 7 by 3 px (`gui.py:2376-2377`) | no: S1-24 |
| Font | Plex Mono 500, 11px, uppercase, 0.04em (`:159`) | `mono_xs`, 400, 10.7 px, upper case from `summary.tags`, no tracking (`gui.py:2376`) | no: S1-24, S2-14 |
| Fill, text | `--surface2`, `--text2` (`:160-161`) | the same (`gui.py:2376`) | yes |
| Selected and status variants | `:165-169` | not drawn | — |

Conclusion: the colours match; the size and type are stage 1's fourth tag variant.

#### T17 Context menus (section 7, Dropdown / Popover): `Menu`, `_menu`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Background | `--surface1` (`:196`) | `surface1` (`gui.py:1975`) | yes |
| Ring | level 2 ring (`:197`) | `bd=1, relief="flat"`: drawn in the menu's own colour, so no ring (`gui.py:1976`) | no: S3-08 |
| Item height, padding | 32px, 0 12px (`:199-200`) | not set: Tk sizes items from the font | no: S3-08 |
| Font | — | `body_sm` for labels and accelerators (`gui.py:1978`) | — (S2-08) |
| Hover | `--surface2` (`:201`) | `activebackground` `surface2`, `text1` (`gui.py:1976-1977`) | yes |
| Checked item | a leading 8px square in `--accent` (`:202`) | `✓ ` before the label in the item's text colour; four spaces before the others (`gui.py:1888`, `:1941`) | no: S3-08 |
| Divider | 1px `--border`, 4px vertical margin (`:203`) | Tk's separator, not styled | no: S3-08 |
| Disabled | `--text4`, set on each entry as the menu opens (`:204`) | `Menu.dim` and `disabledforeground` `text4` (`gui.py:100-114`, `:1977`) | yes (S2-06) |

Conclusion: colours and the disabled fix follow; ring, item size, dividers and the checked
mark are Tk's or a text glyph.

#### T18 Text dialog (sections 39, 7): `TextDialog`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Window | native title bar in the housing's colours, `--background`, not resizable, centred a third down (`:801`) | the same (`gui.py:4350-4354`, `:4385-4388`) | yes |
| Width | section 7: 440px (`:180`); section 39 gives none | follows the prompt: at most about 420 px (380 + 2 × 20) | no: S1-25 |
| Padding | 18px top, 20px sides, 16px bottom (`:802`) | the same (`gui.py:4356`) | yes (S1-15) |
| Title | `--subheading`, `--text1` (`:803`) | `subheading` `text1` (`gui.py:4357`) | yes (S2-05) |
| Prompt | `--body-sm` `--text2`, wraps at 380px, 6px above, 14px below (`:804`) | the same (`gui.py:4358-4360`) | yes |
| Field | input in `--body-sm`; a select with the user's groups (`:805`) | `Entry` or `Combobox` in `body_sm` (`gui.py:4362-4366`) | yes (size: S2-03) |
| Actions | right-aligned, 16px above: Cancel (ghost), Save (primary, last); Enter, Esc (`:806`) | the same, both small (28 px), 8 px apart (`gui.py:4374-4383`) | yes (S1-01 in light mode) |

Conclusion: matches section 39.

#### T19 Banners: setup, error, confirm, consent (sections 8, 21, 40, 42)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Layout | lamp, a one-line message, one action button right-aligned (`:519`) | lamp, `RichText`, buttons on the right (`gui.py:2284-2290`) | yes |
| Ground | status `-bg`; the info variant `--surface1` (`:520`, `:835`) | `error_bg`, `warning_bg`, else `surface1` (`gui.py:2275`) | yes |
| Border | 1px of the status colour at 40% (`:521`) | `mix(fg, bg, 0.4)`; info `text3` (`gui.py:2276-2282`) | yes |
| Padding | 12px 16px (`:523`) | 16 px left; text 12 px above and below; buttons 8 px above and below, 12 px from the right edge (`gui.py:2284-2290`) | no: S3-20 |
| Text | `--body-sm` `--text1` (`:524`) | `body_sm` `text1`, numbers in `mono_sm` (`gui.py:2285`) | yes |
| Buttons | one fix button (`:219`); confirm: two secondary (`:816`); consent: three secondary (`:835`) | small secondary; the admin error carries two fix buttons (`gui.py:3917-3926`) | no: S3-20 |
| Variants | Error: "Download PresentMon", "Restart as administrator" (`:219`) | PresentMon missing is a warning (`gui.py:3899-3906`); download failed is an error with Retry (`:4248-4252`); downloading is info with no button (`:3945`) | no: S3-20 |
| Confirm | warning; names what goes and where; Delete and Cancel; above other banners (`:814-817`) | the same (`gui.py:2147-2172`, `:2261-2264`) | yes |
| Consent | info, three buttons, lowest priority (`:835`) | the same (`gui.py:2268`, `:3782-3797`) | yes |

Conclusion: colours and the confirm and consent banners match; the setup banners differ in
variant, button count and right inset.

#### T20 Copy confirmation (section 22 Toast, section 42 Thanks): `show_note`

Measured: 34 px.

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Use | confirmations that have no other home: "Report copied" (`:543`) | copies, "Sharing is on. Thank you!", deleted captures and shared data, and two failures: "Couldn't save 1 of 2.", "… couldn't be deleted." (`gui.py:1603`, `:2199`, `:2216`, `:3802`, `:4227`, `:4272`) | no: S3-01 |
| Position | bottom right of the window, 16px inset, floating (`:544`) | the right end of the action row, inside its 24 px gutter (`gui.py:662`, `:702-703`) | no: S1-35 |
| Ground | `--surface1`, level 2 ring (`:545`) | `surface1`, 1 px `border_visible` (`gui.py:4280-4287`) | yes |
| Padding | — | 12 by 7 px | — (S2-01) |
| Duration | 2s, fades out in 160ms (`:547`) | 2 s, then gone at once (`gui.py:118`, `:4297`, `:4299-4305`) | no: S3-14 |
| Font | `--body-sm` and a lamp (`:548`) | `body_sm` `text1` and a `mono_xs` `text3` detail (`gui.py:4290-4294`) | yes |
| Lamp | success, warning, error or info by variant (`:552-557`) | always ok (`gui.py:4289`) | no: S3-01 |

Conclusion: it looks like the spec's toast in place; it reports every outcome as a success.

#### T21 Delta row (section 32): `_delta_row`, `DeltaBar`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Metric | `--body-sm` `--text2` (`:707`) | `body_sm` `text2` (`gui.py:2997`) | yes |
| A | Plex Mono `--text2`, right (`:708`) | `mono_sm` `text3` (`gui.py:3000-3003`) | no: S2-11 |
| B | Plex Mono `--text1`, right (`:709`) | `mono_sm` `text1` (`gui.py:3004`) | yes |
| Bar | an 8px canvas, at least 120px, stretching; metric column at least 150px; a 1px `--text4` centre line; full width at 25% (`:710`) | a 10 px canvas holding an 8 px track and a 10 px centre line; `minsize` 120 and weight 1; the metric column 150 (`instruments.py:523`, `:541-557`; `gui.py:2796-2797`, `:3008`) | no: S3-26 |
| Track | — | `surface2` mixed 60% into the row's ground (`instruments.py:543-545`) | — (S3-26) |
| Fill | the status colour mixed 55% into `--surface1`; same and changed `--text4` (`:711`) | the same (`instruments.py:547-548`) | yes |
| Change | Plex Mono (`:712`) | `mono_sm`, `text1` for better or worse, else `text3` (`gui.py:3009-3018`) | yes |
| Status | lamp and word (`:713`) | lamp and silk, `text1` or `text3` (`gui.py:3019-3030`) | yes |
| Group labels, heads | silk `--text3` (`:715`) | silk `text3` (`gui.py:2800-2812`) | yes |

Conclusion: matches apart from A's tone and the bar's undocumented track and height.

#### T22 Report viewer (sections 3 Multiline, 14 Textarea)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Well | `--background`, 1px `--border`, at most 920px wide, scrollbar right beside (`:99`) | the same (`gui.py:711-719`, `:722`) | yes |
| Font | Plex Mono 12px (`:99`) | `mono_sm` (`gui.py:722`) | yes |
| Line height | 1.5 (18 px) (`:99`) | the font's line plus 2 px above and below: 20 to 21 px line to line, 18 to 19 px for wrapped lines (`gui.py:726`) | no: S3-17 |
| Padding | 16px (`:99`) | 16 px sides, 14 px top and bottom (`gui.py:725`) | no: S2-01 |
| Read-only | `--border` border, no caret, selection `--accent-subtle` (`:363`) | disabled text; selection `accent_subtle`, inactive `surface2` (`gui.py:723-724`, `:3070`) | yes (S2-07) |
| Markup | — | heads in `mono_head`, `[!]` and `[ok]` in status colours, notes in `text3` (`gui.py:734-738`, `:3052-3069`) | — (D3-09) |

Conclusion: matches apart from the line pitch and the padding.

#### T23 Scrollbar (section 35): `ThinScrollbar`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Width | 6px, no arrows, no trough (`:748`) | `px(6)` canvas, a thumb only (`instruments.py:956-957`, `:983-989`) | yes |
| Thumb | `--surface3`; `--text4` on hover or drag; square ends; at least 24px (`:749`) | the same (`instruments.py:979`, `:988`) | yes |
| Gutter | always reserved, 8px gap and 6px (`:750`) | `padx=(px(8), 0)` (`instruments.py:1041`) | yes |
| Hidden | nothing drawn when everything fits (`:751`) | `needed` (`instruments.py:969-971`, `:985-986`) | yes |

Conclusion: matches. The dropdown list's scrollbar is another one (T03, S3-07).

#### T24 Numbers in prose (section 34): `RichText`, `_rich`

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Words | Plex Sans in the line's own size and colour (`:739`) | `body_sm` by default; `heading` in headlines (`instruments.py:401`, `gui.py:2388`) | yes |
| Numbers | Plex Mono at the matching size, `--text1`, with the unit (`:740`) | sentences: 12 px `mono_sm` beside 13.3 px words; notes: 10.7 px beside 12 px; headlines: 29.3 px `readout` beside 26.7 px words (`instruments.py:401-402`, `gui.py:2388`, `:2749`) | no: S3-15 |
| Names | digits inside names stay Sans (`:741`) | `number_runs` (`summary.py:429-433`) | yes (hotkeys: S2-05) |
| Wrapping | a no-break space between number and unit (`:742`) | `NBSP` (`instruments.py:424`, `gui.py:2977`) | yes |

Conclusion: the split into Sans and Mono follows; the sizes pair differently from "matching".

#### T25 Compare view (sections 33, 43)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Order | chips, verdict, settings, scope, deltas, bottleneck, system (`:721-727`) | the same (`gui.py:2665-2891`) | yes |
| Capture chips | A with a neutral swatch, B yellow; title, time, length and average FPS in mono; the value keeps its place; an ellipsis before `avg FPS` (`:721`) | `ref` and `ch1` swatches; silk `A · REFERENCE`, `A · BASELINE`, `B · NEW RUN`; title `body_sm` or `mono_sm`; `mono_sm` value right; `mono_xs` `text3` line cut before `avg FPS` (`gui.py:2670-2724`) | yes |
| Verdict | headline; lamp, word, metric, mono change; notes in `--text3` (`:722`) | headline as T24; lamp and silk word in `text1`; notes: info lamp and a caption in `text3` (`gui.py:2731-2752`) | yes (S3-15) |
| Settings changed | info lamp, key mono `--text2`, A `--text3`, arrow `--text4`, B `--text1`; or one lamp and a sentence (`:723`) | the same (`gui.py:2894-2935`) | yes (S2-09) |
| Changes suggested by | after a 1px rule: a `--text2` label and a read-only select; shown when settings changed or weren't read (`:843`) | the same (`gui.py:2913-2914`, `:2934-2963`) | yes |
| Scope | REF A under CH1 B, B's hitches (`:724`) | CH2 and CH3 off; two legend chips drawn like lit toggles (`gui.py:2757-2781`) | no: S3-25 |
| Bottleneck | two split bars, A then B, labelled, with percentages (`:726`) | A and B in `mono_sm` `text2`, bar, legend (`gui.py:2821-2856`) | yes (no data: S3-19) |
| System changes | an info lamp row per difference, or an ok lamp and a sentence (`:727`) | the same, silk keys (`gui.py:2858-2891`) | yes (S2-09) |

Conclusion: matches apart from the scope's legend chips.

#### T26 Runs panel (section 45)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Panel | `--surface1`, 1px `--border`; silk `RUNS`; mono `mean of N` in `--text3`; between readouts and scope (`:866`) | the same (`gui.py:3597-3604`, `:3660`) | yes |
| Columns | silk heads in `--text3`, a 1px `--border` rule; mono values, STARTED left, numbers right; newest first (`:867`) | the same (`gui.py:3606-3632`) | yes |
| Status | lamp and silk: `COUNTS` (success, `--text3`) or `LEFT OUT` (warning, `--text2`; numbers `--text3`) (`:868`) | the same (`gui.py:3628`, `:3633-3639`) | yes |
| Not the same | a `--warning` sentence (`:869-870`) | `RichText` in `warning` (`gui.py:3644-3659`) | yes (contrast: S1-04) |
| Menu | Open folder, Copy this run's report / Take out of the bundle, Delete this run… (`:872`) | the same (`gui.py:3662-3680`) | yes |

Conclusion: matches; the warning sentence is stage 1's contrast finding.

#### T27 Game profile (section 46)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Header | initials tile, the game's name, mono subtitle (`:880`) | a 36 px tile, `subheading`, `mono_xs` `text3` (`gui.py:3422-3427`, `:2368-2382`) | no: S3-18 |
| Best panel | silk title, mono run count; the name in mono or `subheading`; silk, readout number and unit; lamp and change `vs the base`; a `--text2` sentence (`:881`) | the same; the unit in `mono_xs`; the change in `success` or `warning` (`gui.py:3453-3508`) | no: S3-16 (unit), S1-04 (colour) |
| Changes from the base | section box, mono keys, the base's name right (`:883`) | `_section_box(..., mono=True, note=...)` (`gui.py:3515-3526`) | yes |
| Changes tested | lamp, name, change in status colour, `×a → ×b` (`:884`) | the same (`gui.py:3548-3562`) | no: S1-04 |
| Settings | section box, `N read` (`:885`) | the same (`gui.py:3564-3568`) | yes |
| Notes | captions in `--text3` (`:886`) | the same (`gui.py:3581-3584`) | yes |

Conclusion: matches apart from the tile size, the readout's unit and stage 1's coloured
changes.

#### T28 Baseline page (section 50)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Header | avatar, name, sub-line with benchmark, changes, runs, times, goal (`:934`) | a 36 px tile (`gui.py:3150-3172`) | no: S3-18 |
| Verdict | headline, sentence, the REF line: swatch, silk, silk and mono values, runs right (`:935`) | the same (`gui.py:3199-3222`) | yes (S3-15) |
| Ranking | silk title, mono note; silk heads in `--text3`; bar a third at 64 to 320px (`:936`, `:939`) | the same (`gui.py:3230-3290`, `:3249-3252`) | yes (S1-28) |
| Change | mono, `--text1` for better or worse, else `--text3` (`:936`) | the same (`gui.py:3371-3373`) | yes |
| Rows | the baseline first in `--text2` with a REF swatch and silk `BASE`; a rule; best first; changes in mono `--text3` (`:937`) | the same (`gui.py:3299-3330`, `:3394-3397`) | yes |
| Hover | `--surface2` (`:937`) | `surface2`, the bars follow (`gui.py:3381-3386`) | yes (S1-02) |
| Widths | one line a row from 720px, 84px more a metric; two lines narrower (`:939`) | the same (`gui.py:3339-3351`, `:3410-3413`) | yes |

Conclusion: matches apart from the tile size.

#### T29 System and Game tabs (sections 4 Data Row, 41)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Sections | bordered `--surface1` sections, 1px `--border` rules between rows (`:821`) | the same (`gui.py:3111-3141`) | yes |
| Keys | silk; config keys mono `--text2` (`:825-826`) | silk, or `mono_sm` `text2` under In-game settings (`gui.py:3130-3133`) | yes |
| Values | Plex Mono `--text1`, right (`:127`) | `mono_sm` `text1`, left-aligned after the key column (`gui.py:3128-3139`) | no: S3-27 |
| Unknown | `--text4` (`:825`) | `text4` (`gui.py:3135`) | yes (S1-03) |

Conclusion: matches section 41; the values sit left where section 4 puts them right.

#### T30 Summary page (section 49)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Order, gaps | verdict, readouts, runs, scope, checks; 16px apart (`:918-924`) | the same (`gui.py:748-816`) | yes |
| Verdict | the one heading-size headline, a sentence, the split bar (`:920`) | `heading` with `readout` numbers; `RichText`; the split bar (`gui.py:756-767`, `:2388`) | yes (S3-15) |
| Scope title | `FRAME TIME` (`:923`) | `FPS AND FRAME TIME` with the FPS pane on (`gui.py:865`) | no: S1-33 |
| Scope notes | silk `HITCHES`, mono count, `worst 11.2 ms` in `--text3`, 24px, silk `NOT DISPLAYED` and a share (`:923`) | silk, `mono_sm` `text1`, `mono_xs` `text3`, 24 px (`gui.py:845-859`) | yes |
| Checks | warnings in `--text1`, a 1px rule, the rest in `--text2`, closer together (`:924`) | the same, 5 and 3 px (`gui.py:2505-2536`) | yes |

Conclusion: matches.

#### T31 Rail foot (sections 38, 42)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Rows | lamp, name, mono value (`:837`) | lamp 8 px before a caption `text2` name, `mono_xs` `text3` value on the right (`gui.py:2225-2230`) | yes |
| Delete my shared data | a small ghost button under the system plate (`:838`) | a small ghost button under the status rows; there is no plate (`gui.py:2231-2234`) | no: S3-28 |

Conclusion: matches; the spec names a plate the rail no longer has.

#### T32 State patterns (sections 8, 25)

| Property | `components.md` | Code | Match |
|---|---|---|---|
| Empty: main | a flat scope with `NO CAPTURES YET`; below it, one `--text2` sentence and the primary button (`:211-212`) | the scope's message; the sentence sits in the verdict panel above the readouts, under a heading-size "No captures yet.", and no button (`gui.py:2425-2451`) | no: S3-21 |
| Empty: readouts | `--- FPS` in `--text4` (`:611`) | `---` in `text4`, sub-line "no data" (`gui.py:2438-2439`) | yes (S1-03) |
| Empty: table rows | not rendered (`:613`) | the runs panel is hidden (`gui.py:2447`) | yes |
| Empty: rail | — | two lines of text (`gui.py:919-925`) | — (D3-06) |
| Recording | empty graticule with a static message; lamp `--error`, `REC`; elapsed / length in the top bar (`:215`) | the same, plus a REC header, "Recording." and `---` readouts (`gui.py:2305-2310`, `:2402-2423`, `:2492-2503`) | yes |
| Analysing | lamp `--info`, `ANALYZING`, a static scope message, never a shimmer (`:216`) | the same; the primary button reads "Analyzing" and stays lit and clickable (`gui.py:4087-4093`) | no: S3-02 |
| Reading a trace | — | `READING FRAMES`, `NO TRACE FOR THIS CAPTURE` on the screen (`gui.py:3738`, `:3743`, `:3042`, `:3046`) | — (D3-07) |
| Error | an `--error-bg` banner, a one-line cause, one fix button (`:219`) | T19 | no: S3-20 |
| Disabled | `--text4`, borders drop to `--border`, primary loses its yellow (`:222`) | buttons, tabs, selects, menu entries (`instruments.py:129-154`, `:943`; `theme.py:222-223`; `gui.py:100-114`) | yes |

Conclusion: the loading and disabled states match; the empty and analysing states don't.

### Derived designs

hue Phase 2's Derived Design for each component the window draws that `components.md` doesn't
describe: what the code draws, the design it implies, and the principles that justify it. Open
points name what the derivation can't settle; none is counted as a finding unless it has an
S3 ID.

**D3-01 Segmented control.** Source: none (`components.md:300` only prefers it over radios).
Drawn: the Dark / Light switch in the top bar and Fixed / Manual in the rail
(`instruments.py:206-266`; `gui.py:362-364`, `:447`). A `background` well with a 1 px
`border_visible` ring and 2 px inside; items in `caption` (Plex Sans 12 px), 10 by 4 px, 2 px
apart; selected `surface3` and `text1`, hover `surface2` and `text1`, the rest `background`
and `text3`. Measured 31 px. Derived design: a control-layer well with one neutral step up
for the selection. Justified by: craft rule 2.1, Control row (`SKILL.md:42`: a `--background`
well, 1 px `--border-visible`); principle 5 (depth by one surface step, no light); principle 1
(the selection isn't yellow, as the checkbox's `text1` fill isn't). Open: `tokens.md:124` calls
`surface2` the segmented track, the code draws `background`; 31 px is on no size of the system
(36 or 28); no focus or keyboard (S3-04).

**D3-02 Key cap.** Source: `components.md:29` covers only the cap on the primary button. Drawn:
`KeyCap` in the top bar's hint (`instruments.py:74-85`; `gui.py:4084`, `:4098`): `mono_xs`
`text1` on `surface2`, a 1 px `border_visible` ring, 5 by 1 px; 18 px tall. Derived design: a
key drawn as a small secondary control. Justified by: `SKILL.md:50` and `:85` (hotkeys in Plex
Mono); craft rule 2.1, Control row (`surface2`, 1 px `border_visible`, like a secondary
button, because a key is a control). Open: 5 and 1 px are off the grid (S2-01).

**D3-03 Wordmark.** Source: none. Drawn: a 22 by 14 px glyph, one stroke with a spike in `ch1`
at 2 px with butt caps and miter joins, 8 px, then "Frametrace" in Plex Sans SemiBold 12 pt
(16 px) `text1` (`instruments.py:1117-1131`; `gui.py:348`). Derived design: the trace as the
mark, the name in the heading family. Justified by: the philosophy (`SKILL.md:18`: one yellow
trace that is the measurement itself) and the anti-pattern on caps (`SKILL.md:86`). Open:
whether the glyph counts as the trace under principle 1 (S2-07).

**D3-04 Channel chip states.** Source: `components.md:669` names the chips; their states are
nowhere. Drawn (`gui.py:868-903`): a 1 px ring, 7 by 3 px, an 8 px swatch, 6 px, a `mono_xs`
label; 22 px tall. On: `surface2`, ring `text3`, label `text1`, swatch in its channel colour.
Off: `surface1`, ring `border_visible`, label `text3`, swatch `text4`. No data: label `text4`,
swatch `surface3`, an arrow cursor, a click does nothing. No hover, no focus. Derived design:
a toggle that lights its swatch. Justified by: principle 2 (the channel colour lives only in
the 8 px swatch and goes out with the channel); principle 5 (on is one surface step up);
`AGENTS.md:203` (`text4` for disabled). Open: the ring uses a text token (`text3`); no
keyboard (S3-04); 7 and 3 px (S2-01); Compare's static chips look the same (S3-25).

**D3-05 Readout step-down.** Source: none. Drawn: when a value and its unit don't fit the
tile, the value drops to `readout_sm`, Plex Mono Medium 16 pt, 21.3 px
(`instruments.py:365-374`, `theme.py:73`). Derived design: a second readout size, used only
to keep a number whole. Justified by: principle 3 (every number is a readout, so it is never
cut) and craft rule 2.2 (readouts have their own size, not body text). Open: `readout_sm` is
not in the model (S1-11).

**D3-06 The rail's empty state.** Source: section 8 covers the main column only. Drawn:
"No captures yet." in `body_sm` `text2`, then "Each capture is saved here, newest first." in
`caption` `text3`, 2 px below, 8 px in (`gui.py:919-925`). Derived design: one claim and one
quieter line, no illustration. Justified by: the voice (`SKILL.md:88`: write the claim);
section 8's empty state (a sentence, never a picture); principle 4's sentence case for prose.

**D3-07 Scope messages.** Source: section 8 gives `NO CAPTURES YET` and the analysing message.
Drawn: `READING FRAMES`, `NO TRACE FOR THIS CAPTURE`, `NO TRACE FOR CAPTURE B` and the
recording message, each in `mono_sm` `screen_text`, centred on a screen-coloured plate 8 by 3 px
over the empty graticule (`instruments.py:756-769`; `gui.py:2497-2503`, `:3042`, `:3046`,
`:3738`, `:3743`). Derived design: every state of the screen is a message on the screen.
Justified by: principle 6 (the screen stays dark: its messages belong to it); section 8
(a static message, never a shimmer); section 25 (an empty graticule stands in for a scope).

**D3-08 Capture header.** Source: sections 46 and 50 describe the profile's and the baseline
page's headers; the capture's isn't described. Drawn (`gui.py:2297-2337`, `:2368-2382`): a
36 px initials tile (`surface2`, 1 px `border`, `mono_sm` `text2`), 12 px, the title in
`subheading` `text1`, a `mono_xs` `text3` subtitle 2 px under it, tags on the right. Empty:
a `--` tile, "Ready when you are", "Captures are saved to <path>". Recording: a `REC` tile and
"Recording" or "Analyzing". Derived design: the same header for every main-column view.
Justified by: section 18 (a game stands in for an avatar: mono initials, no logos); principle 3
(the subtitle is data, in mono); section 6 (display-path tags are neutral). Open: 36 px is
not one of section 18's sizes (S3-18).

**D3-09 Report viewer markup.** Source: none. Drawn (`gui.py:734-738`, `:3052-3072`): the
first line and `##` heads in `mono_head` (Plex Mono Medium 12 px) `text1`; `[!]` in `warning`
and `[ok]` in `success`, both `mono_head`; lines starting `(` or `Detected via` in `text3`; the
rest `text1`. Derived design: the report as it is copied, its structure shown by weight and two
status markers. Justified by: section 44 (copied text carries its structure in plain text);
principle 7 read narrowly: only the three- or four-character marker takes the status colour,
like a lamp, and the sentence stays `text1`. Stage 1 measured the markers: they pass (S1-04).

### Findings

Severity as in stage 1. Each row is new; repeats of stage 1 and 2 are only named in the sheets.

| ID | Where (file:line) | Rule broken | Evidence | Severity | Proposed fix |
|---|---|---|---|---|---|
| S3-01 | `frametrace/gui.py:4289`, with `:1603`, `:2199` | Principle 7 (`SKILL.md:30`: status is a lamp); `components.md:552-557` | `show_note` always draws an ok lamp. Two of its callers report failures: "Couldn't save 1 of 2." when a `result.json` write fails (`gui.py:1603`), and "Deleted 0 captures. 1 couldn't be deleted." (`:2199`). The green lamp says the opposite of the sentence beside it. | P1 | Give `show_note` a level (ok, warn, error) and pass warn or error from those two callers. |
| S3-02 | `frametrace/gui.py:4087-4093`; `frametrace/capture.py:90-94` | `components.md:216` (analysis is shown by a lamp and a static message); `:37` (a button that does nothing loses its yellow); principle 7 | While PresentMon stops and the frames are read, the primary button's label becomes "Analyzing", and it stays yellow, enabled, with a hand cursor. A click does nothing: `Recorder.toggle` acts only when idle or recording. The status already shows in the lamp, the silk word and the scope. | P2 | Keep the label "Start capture" and disable the button while stopping and analysing (it loses its yellow, as `components.md:37` says), or keep it enabled with a working label. |
| S3-03 | `frametrace/gui.py:438-441`, `:4003`, `:4010`, `:4026`; `frametrace/theme.py:210-230` | `components.md:95` (error: border `--error`, helper in `--error` with a warn lamp), `:349` (select error: border `--error`, with the F12 example); principle 7 | When a hotkey is refused ("F12 alone is reserved by Windows for debuggers"), the field's border stays `border_visible` (`accent` while focused) and the message is a caption in `warning` orange under it, with no lamp: coloured text where the spec asks for an error border and a lamp. | P2 | Map an invalid state to an `error` border on the hotkey combobox, and draw the note as a lamp plus a `text1` sentence (S1-04's pattern). |
| S3-04 | `frametrace/instruments.py:106-107`, `:275-276`, `:229-235`, `:898-908`; `frametrace/gui.py:868-887` | `components.md:38`, `:274`, `:419` (focus: 1px `--accent` outline, 2px offset); WCAG 2.1 2.1.1 (every control reachable by keyboard) | `FlatButton` and `Check` show focus with Tk's highlight ring: 1 px `accent` at 0 px, drawn in place of the control's own border. Tabs, the segmented controls (Dark / Light, Fixed / Manual) and the scope's channel chips don't take focus at all: Tab skips them, and only the tabs have a key (Ctrl+Tab). The theme, the capture length mode and the channels can't be reached from the keyboard. | P2 | Let the segmented control, the chips and the tabs take focus, with Space and the arrow keys; draw focus as a 1 px `accent` ring 2 px outside the control (a frame around it), or write Tk's 0 px ring into the model's Tk block. |
| S3-05 | `frametrace/theme.py:272` | `SKILL.md:50` (Plex Sans for words); `components.md:894` (a field's hint takes the field's font: Sans for the user's words) | `option_add("*TCombobox*Listbox.font", fonts["mono_sm"])` sets every dropdown list in Plex Mono. The goal list ("Higher 1% lows"), the benchmark tags ("Mirage Benchmark"), the AI list ("A guide or video") and the user's groups open in Mono under a field that shows the same words in Plex Sans. | P2 | Default the list to `body_sm` and set `mono_sm` only on the hotkey and length lists, through the popdown's listbox (`ttk::combobox::PopdownWindow`). |
| S3-06 | `frametrace/theme.py:268-273` | `components.md:197-200` (level 2 ring; items 32px, 0 12px) | The dropdown lists are Tk listboxes: each item is one line of `mono_sm` (16 to 17 px) with no side padding, against 32 px and 12 px. `theme.py` doesn't style the popdown frame, so its edge is clam's default, not the level 2 ring. | P3 | Set the listbox's spacing and the popdown frame's border in `theme.apply`, or write the listbox's size into the model's Tk block as a desktop exception. |
| S3-07 | `frametrace/theme.py:256-267` | `components.md:748` (6px, no arrows, no trough) | The dropdown list scrolls with `Vertical.TScrollbar`: 10 px arrows and a `surface2` thumb, the one ttk scrollbar left in the window. Every other page uses `ThinScrollbar`. | P3 | Give the ttk style no arrows (`arrowsize=0` and a layout without the arrow elements) and a 6 px `surface3` thumb, or write it down as the list's exception. |
| S3-08 | `frametrace/gui.py:1972-1979`, `:1888`, `:1941` | `components.md:197-203` | Context menus are Tk menus: `bd=1` with a flat relief draws in the menu's own colour, so there is no level 2 ring; item height and padding come from the font, not 32 px and 12 px; separators are Tk's; a checked entry is a `✓ ` glyph in the item's text colour, with four spaces before the others, not an 8 px `--accent` square. | P3 | Write the native menu into `components.md` as the desktop's popover (no ring, native items and separators, the neutral `✓` glyph, which also suits S1-06's yellow budget), or use `checkbutton` entries with a neutral `selectcolor`. |
| S3-09 | `frametrace/gui.py:1061`, `:1121`, `:1309`; `frametrace/theme.py:280-292` | `components.md:778` (1.5px stroke); section 13's `ti-chevron-down` (Tabler's 1.5 px outline) | Every chevron draws 2 px. `max(1, px(1.5))` is `round(1.5)`, which Python rounds to 2, at 100%, 125% and 150%. The select's chevron image is two pixels thick (`max(2, px(2))`), though its docstring says 1.5 px. Tk on Windows can't draw 1.5 px. | P3 | Write 2 px into `components.md:778` and the model (as S2-04 does for the traces), or draw 1 px. |
| S3-10 | `frametrace/gui.py:1275-1278` | `components.md:782` (a 28px row) | A row is its name's line height times its lines, plus 6 px above and below. One-line rows measure 30 px with a Plex Sans name (`body_sm`, 18 px line) and 29 px with a mono one (28 px by the fonts), so labelled rows and change rows differ in height in one list, and both differ from the 28 px heading and baseline header. The comment beside it says "a 28px row". | P3 | Fix one-line rows at 28 px (centre the name), or write 30 px and the rule into section 38. |
| S3-11 | `frametrace/gui.py:979-1003`, with `:1360-1372`, `:1075-1081` | Internal consistency (hue section 3, Components: every state specified) | Rows and baseline headers turn `surface2` under the pointer; a heading, which also opens a page on click, doesn't change. `components.md` section 38 gives the heading no hover state. | P3 | Add the `surface2` hover to headings and write it into section 38. |
| S3-12 | `frametrace/instruments.py:109` | `components.md:13` (ghost: 32px) | Ghost buttons use the large padding (14 by 7 px), so Open folder and Compare in the action row are 34 px, like Copy report. | P3 | Give the ghost its own vertical padding (or `small`), or make the spec's ghost the large height. |
| S3-13 | `frametrace/instruments.py:902-903`, `:911` | `components.md:136`, `:406` (36px) | The tab bar measures 33 px: 8 px, a 14 px silk line, 8 px, the 2 px underline and the 1 px rule. | P3 | Pad the labels 10 and 9 px (or 11 and 10 with the underline inside), or write 33 px into the spec. |
| S3-14 | `frametrace/instruments.py:161-181`; `frametrace/theme.py:295-311`; `frametrace/gui.py:4297`, `:4299-4305` | `components.md:36` (press 100ms ease-out), `:346` (the chevron turns in 100ms), `:547` (fade out 160ms); `design-model.yaml:172-180` | None of the drawn motion exists: a press, an open select and the copy note change at once. Tk has no transitions; nothing in the model or `platform-mapping.md` says the desktop drops them. | P3 | Say in the model's Tk block (S1-12) that desktop state changes are instant and the only motion is the recording line; or step the note's fade with `after()`. |
| S3-15 | `frametrace/instruments.py:401-402`; `frametrace/gui.py:2388`, `:2731`, `:2749`, `:3204` | `components.md:740` (numbers in Plex Mono "at the matching size") | `RichText` sets 13.3 px words with 12 px numbers (`body_sm` and `mono_sm`), and notes 12 px words with 10.7 px numbers (`caption` and `mono_xs`): one step smaller. Headlines set 26.7 px words with 29.3 px numbers (`heading` and `readout`): one step larger. | P3 | Write the pairs into section 34 (body_sm with mono_sm, caption with mono_xs: Plex Mono runs wider, so one step down matches by eye), and set headline numbers at a heading-sized mono, or name the readout pairing there too. |
| S3-16 | `frametrace/instruments.py:351`; `frametrace/gui.py:3479` | `components.md:650` (unit: `--caption` `--text3`); `SKILL.md:50` (units in Plex Mono) | The readout tile sets its unit in `mono_sm` (Plex Mono 12 px), which follows `SKILL.md:50` but not `--caption`, a Plex Sans role. The game profile's readout sets its unit in `mono_xs` (10.7 px), so the two readouts in the app disagree. | P3 | Say "caption size, Plex Mono" in section 27, and use `mono_sm` for the profile's unit. |
| S3-17 | `frametrace/gui.py:726` | `components.md:99` (line height 1.5) | `spacing1`, `spacing2` and `spacing3` of 2 px on a 12 px Plex Mono with a 16 to 17 px line give 20 to 21 px from one report line to the next (1.67 to 1.75) and 18 to 19 px between wrapped lines. 1.5 is 18 px. | P3 | Set `spacing1` and `spacing3` to 0 and 1 (18 px from line to line), or write the pitch into the spec. |
| S3-18 | `frametrace/gui.py:2370` | `components.md:444-446` (avatar sizes 20, 28, 40px) | The header's initials tile is 36 by 36 px on every main-column view (capture, profile, baseline page). | P3 | Use 40 px (lg), or add 36 px to section 18 as the header size. |
| S3-19 | `frametrace/instruments.py:464-471`; `frametrace/gui.py:2472-2480`, `:2852-2855` | `components.md:688` (1px `--background` gap), `:690` (no data: silk `NO GPU BUSY DATA`) | Segments are separated by 1 px of the canvas's own ground (`surface1`), not `--background`, and the last one stops 1 px short of the right edge. Without GPU busy data the Summary draws an empty `surface2` bar (nowhere in the spec) with the silk words; Compare writes "no GPU busy data" in lower-case `mono_xs`, with no bar. | P3 | Decide the gap (the panel's ground reads as a cut; `--background` as a notch) and write it; draw the last segment to the edge; use the silk form on Compare and say whether an empty bar shows. |
| S3-20 | `frametrace/gui.py:2286-2290`, `:3899-3906`, `:3917-3926` | `components.md:219` (an error banner with one fix button, "Download PresentMon" among them), `:519`, `:523` (12px 16px) | The admin banner carries two fix buttons, Restart as administrator and One-time setup. PresentMon missing is a warning banner where section 8 lists it as an error. The buttons sit 12 px from the banner's right edge, the lamp 16 px from its left. | P3 | Allow two fix buttons in section 21 (both are real fixes) and call PresentMon missing a warning in section 8 (nothing failed yet), or change the code; pad the buttons 16 px from the right. |
| S3-21 | `frametrace/gui.py:2425-2451` | `components.md:211-212` | With no captures, the sentence sits in the verdict panel, above the readouts and the scope, under a heading-size "No captures yet.", and no button follows it. Section 8 puts the sentence and the primary button under the scope. The code keeps one primary on the screen (principle 1, Start capture in the top bar). | P3 | Change section 8 to what the window draws. |
| S3-22 | `frametrace/instruments.py:618-628`, `:692-697` | `components.md:660` (the FPS pane adds 128px "so frame time keeps its size"); `design-model.yaml:278` | With the 14 and 26 px margins, the 184 px screen gives frame time 144 px (4 divisions of 36 px). Split, 312 px gives two 128 px panes (4 of 32 px). Hiding the FPS pane grows frame time by 16 px: adding a 128 px pane and a 16 px gap needs 144 px, not 128. The code follows the spec's numbers; the spec's claim doesn't hold. | P3 | Pick one: a 168 px screen alone (frame time 128 px in both), or `SPLIT_EXTRA` 144 (frame time 144 px in both). Write the result into the model and section 28. |
| S3-23 | `frametrace/instruments.py:744`, `:765`, `:820`, `:844`, `:878-883` | hue Phase 8 (every drawn value from the model); `components.md` section 28 | Values the scope draws that section 28 doesn't give: the CH1 band (`ch1` mixed 18% into the screen), the minor ticks (`screen_text` at 45%, 2 px up and 3 px down), the dashed hitch line (`hitch` at 70%), the worst hitch's label colour (`hitch` orange, on a screen-coloured plate 3 px each side) and the message plate (8 by 3 px). | P3 | Put each in the model's scope block and section 28. |
| S3-24 | `frametrace/gui.py:805`, `:2763` | `components.md:671` (scale: mono `--caption`) | The scale beside the scope's title (`200 FPS/div · 1 ms/div · …`) is `mono_xs`, 10.7 px. S2-10 lists the axis labels, not this one. | P3 | `mono_sm`, or write `mono_xs` into section 28 with S2-10's fix. |
| S3-25 | `frametrace/gui.py:2765-2776` | Internal consistency: one look, one behaviour (D3-04) | Compare's scope legend draws `REF A` and `CH1 B` as chips exactly like a lit channel toggle (`surface2`, a `text3` ring), but they don't respond to a click, and CH2 and CH3 are off with no chip to turn them on. | P3 | Draw the legend as swatch and mono label with no chip ring (section 31's legend), or make the chips toggles like the Summary's. |
| S3-26 | `frametrace/instruments.py:523`, `:541-557` | `components.md:710` (an 8px canvas), `design-model.yaml:307` (160x8) | `DeltaBar` is a 10 px canvas: an 8 px track inset 1 px, and a centre line the full 10 px. The track (`surface2` mixed 60% into the row's ground) is in neither the spec nor the model. | P3 | Write the track and the 10 px centre line into section 32 and the model's `delta_row`. |
| S3-27 | `frametrace/gui.py:3128-3139` | `components.md:127` (data row: value right in Plex Mono) | On the System and Game tabs, the value sits left, in a column after the keys; section 4's Data Row puts it right. Section 41 says "same layout as the System tab" without an alignment. | P3 | Write the left-aligned value column into section 4 (it keeps long values next to their keys), or right-align. |
| S3-28 | `design/frametrace-design/references/components.md:16`, `:135`, `:148`, `:838` | hue Phase 8 (the spec matches the product) | Four places describe an older window: Copy report as the report view's primary and "Stop" while recording (`components.md:16`; the window keeps Start capture as the primary on every view, Copy report is secondary at `frametrace/gui.py:694`, the label is "Stop capture" at `:4086`); three tabs (`components.md:135`; five in `frametrace/gui.py:86`); a top bar with no theme switch (`components.md:148`; `platform-mapping.md:357` has the switch); a Delete button under "the system plate" (`components.md:838`), which the rail no longer has (`:774`). | P3 | Update the four lines to the window. |

### Count

| Severity | Findings |
|---|---|
| P1 | 1 |
| P2 | 4 |
| P3 | 23 |

| Measure | Count |
|---|---|
| Tear-down sheets (components drawn that `components.md` documents) | 32 |
| Properties and states compared | 250 |
| Match `yes` | 161 |
| Match `no` | 76: 52 cite an S3 finding, 24 repeat a stage 1 or 2 finding |
| Match `—` (the spec says nothing) | 13 |
| Components drawn with no section (Derived Designs D3-01 to D3-09) | 9 |
| Parts of `components.md` the window doesn't draw | 17 |

The P1 is S3-01: the copy note's lamp reports failures as successes. The P2s are user-facing:
the lit "Analyzing" button (S3-02), the hotkey error drawn as orange text (S3-03), controls
the keyboard can't reach (S3-04) and dropdown lists in Plex Mono (S3-05). Most P3s are places
where the window and `components.md` both work but disagree; S3-28 and the Derived Designs are
where the spec has fallen behind the window.

## Stage 4: the window on the dev PC (2026-11-30)

Branch `fix/design-audit` at `fb92d25` (stage 3). Nothing in the app or the design system was
changed; this section only records findings. Question: on real hardware, in light mode and at
125% and 150% (dark mode at 100% was audited earlier the same day, `AGENTS.md` section 2), does
the window pass hue's screenshot review and the design system's own checks?

### Method

- Rules: hue `SKILL.md` Phase 14 step 2 (screenshot self-review, four questions, both modes),
  adapted to Frametrace: (a) IBM Plex or a fallback font; (b) the squint test (`SKILL.md:46`)
  and principles 1, 2 and 7 (`SKILL.md:24-30`); (c) clipped, cramped, or content stranded
  above dead space; (d) rendered colours against `design-model.yaml`. Then quick validation
  (`SKILL.md:74`) and workflow step 6, the extremes (`SKILL.md:102`).
- Machine: the dev PC (`AGENTS.md` section 8), 2560 × 1440 primary OLED, HDR on, Windows 11
  26H2. The primary display's scale was set in Settings to 100%, 125% and 150% in turn, then
  back to 100%. Tk picked each one up without signing out: 96, 120 and 144 DPI,
  `theme.SCALE` 1.0, 1.25 and 1.5.
- Code: the dev PC's `~\frametrace` checkout. Its `gui.py`, `instruments.py`, `theme.py` and
  `tools/window_shots.py` equal `main` at `3a2d7e1`; this branch only adds documents.
- Synthetic views: `python tools/window_shots.py` run unchanged at 100% (S4-01, S4-16 come from
  that run). Then, at each scale, a wrapper (`shots\stage4\stage4.py` on the dev PC, not
  committed) that registers the bundled Plex with `theme.load_fonts()` as
  `python -m frametrace` does and calls `window_shots.shots()`: 35 views × 2 modes × 3 scales,
  210 shots. The wrapper closes the rename dialog itself (S4-16). Looked at: all 35 light views
  at 100%, the views that change most with width at 125% and 150% (Summary, its narrow shot,
  Compare, the wide rail, the rename dialog), and dark wherever the real window didn't cover it.
- Extremes, built with `window_shots`' own `frames()` and `write_capture()`: 30 FPS (60 s),
  1000 FPS (30 s), 3600 s at 60 FPS (223,412 frames), 60 s without GPU columns, and an empty
  captures folder. Each in both modes: Summary top and bottom, Report for the long capture,
  Compare 30 against 1000 FPS. 12 × 2 × 3 = 72 shots.
- The real window: `Frametrace.bat` on Melvin's 76 real captures, with his saved settings (the
  rail dragged to 553 px, so the main column is about 620 px at 100%). At each scale, in both
  modes: Summary top and bottom, Report, Game, System, Compare top and bottom, the baseline
  page, the CS2 profile, a row's menu, the goal list; at 100%, Rename (cancelled). A watcher
  (`shots\stage4\watch.py`) saved the window's pixels each time they changed: 179 grabs, 49
  looked at. The theme was put back to dark at the end; no capture was changed.
- (a) The font each type role resolves to, read from Tk (`tkfont.Font.actual()`) at each scale,
  and whether the five Plex families are installed system-wide. (b) The Summary in both modes
  and a CPU-limited run blurred 6 px at 100%; at 125% and 150%, the same views by eye (the
  layout only scales). (d) Every colour counted and matched to the nearest token resolved from
  `design-model.yaml` in the Summary at 100% and 125% and Compare at 150%, both modes, and in
  real-window grabs at 100%; trace, primary button, selected edge, tab underline, split bar,
  screen and panels sampled by hand.
- Caveats. While Claude holds the screen, the desktop app draws an orange glow at the screen's
  edges; it tints the left and top edges of the unchanged tool run at 100%, the first dark shots
  at 125% and the bottom of the 150% real window (none of the findings rests on it). With HDR on,
  the computer-use screenshots show light mode washed out; the PNG grabs don't (pixels in (d)).
  `window_shots.py`'s "narrow" shot asks for 900 px, which the window's minimum size turns into
  1250 px at 125% and 1500 px at 150%.
- Paths: screenshots are relative to `docs/project/audits/`; code paths as in stage 2.

### The four questions

| Scale | Mode | (a) Plex | (b) Squint, principles 1, 2, 7 | (c) Clipped, cramped, stranded | (d) Pixels |
|---|---|---|---|---|---|
| 100% | light | Window: yes. `window_shots.py`: no (S4-01) | S4-10, S4-12; 1, 2 and 7 hold | S4-02 to S4-07, S4-14 | Match |
| 100% | dark | Window: yes. `window_shots.py`: no (S4-01) | S4-10 | S4-02 to S4-07, S4-14 (extremes and real captures) | Match |
| 125% | light | Yes | S4-10, S4-12 | S4-02 to S4-06 | Match |
| 125% | dark | Yes | S4-10 | S4-02 to S4-07 | Match |
| 150% | light | Yes | S4-10, S4-12 | S4-02, S4-04, S4-06, S4-07, S4-09 | Match |
| 150% | dark | Yes | S4-10 | S4-02 to S4-07, S4-09 | Match |

- (a) In the window every role resolves to its Plex face at all three scales (`IBM Plex Sans`,
  `Sans Medm`, `Sans SmBld`, `Mono`, `Mono Medm`); none is installed system-wide, so only
  `theme.load_fonts()` brings them in.
- (c) Stranded content: pages top-align and the shorter ones (the baseline page with two
  changes, the Game tab of a game without a reader, System) leave the lower half of the column
  empty. That reads as an instrument page, not as a layout fault, so it isn't a finding.
- (d) In every shot and grab, at every scale and in both modes, the large areas are the model's
  exact values: `background`, `surface1` to `surface3`, `text1` to `text4`, `accent` (#F5C518
  dark, #7F6100 light), `trace` #F5C518 in both, `ch2`, `ch3`, `screen`, `graticule`,
  `success`. Off-model colours are only ClearType's fringes on text (under 0.1% each), the CH1
  band (#3C3414, #635215: S3-23), the glow above, and the desktop showing through the real
  window's invisible resize border.

### Quick validation and extremes

| Check | Result |
|---|---|
| Cover the labels | Readouts pass: every value has `FPS` or `ms`, the scope's top axis labels carry the unit, Compare's A and B columns carry theirs. The rail fails (S4-11). |
| Cover the numbers | Passes under "Higher average FPS" (every synthetic and real view): FRAME RATE (average, 1% low, CPU-side 1% low or 0.1% low), LATENCY (PC latency, P95), the scope's legend and the checks describe a complete panel. Fails under "Hit a target FPS" (S4-13). |
| 30 FPS | Readouts and scope (15 FPS/div, 20 ms/div) fit; the P95 tile's note wraps at 100% (S4-07). |
| 1000 FPS | The average drops to `readout_sm`, as designed; the rail clips it (S4-02); Compare's card prints it differently (S4-15); +3378.6% bars stop at the edge as they should. |
| 3600 s | 223,412 frames trace and report without trouble; 24 hitch markers stay legible; the scale is dropped at 100% (S4-14). |
| Zero captures | Passes: `---` and `no data` in every readout, `NO CAPTURES YET` on the screen, Copy report disabled, Start capture the only yellow. |
| No GPU columns | Passes: "No bottleneck data.", `NO GPU BUSY DATA` under an empty bar (S3-19), the CH2 chip disabled. |

Earlier findings seen on screen, not counted again: S1-03 (the `text4` placeholders and the
disabled Compare tab, faint in light mode), S1-04 (the profile's `+11.2%` in green text on
`surface1`), S1-05 (the unchecked "Share captures with the dataset" box in light mode), S1-06
(dark mode at rest: trace, Start capture, selected-row edge, active-tab underline), S3-19, S3-25
(Compare's legend chips), S3-23.

### Findings

Severity as in stage 1. Evidence is the screenshot; the text after it says what it shows.

| ID | Where (file:line) | Rule broken | Evidence | Severity | Proposed fix |
|---|---|---|---|---|---|
| S4-01 | `tools/window_shots.py:493-506`; `frametrace/gui.py:4417`; `frametrace/theme.py:127-138`; `AGENTS.md:72-75` | hue Phase 14 step 2 (a); `SKILL.md:50` (Plex Sans for words, Plex Mono for numbers) | `shots/s4-01-fonts.png`. `window_shots.py` never calls `theme.load_fonts()` (only `gui.main()` does), and Plex isn't installed system-wide on the dev PC, so every shot the tool takes there renders Segoe UI and Consolas: the verdict, the body and every number. The README images (`docs/images/window-*.png`) are the same fallback: `AGENTS.md:74-75` has them taken on the dev PC because "this Linux Tk can't load Plex", but the tool can't load it there either. With Plex, the same view is wider (S4-04 only shows with Plex). | P1 | Call `theme.load_fonts()` in `window_shots.main()` before the first `tk.Tk()`, print the family each role resolves to, and fail when a role falls back. Take the README images again. |
| S4-02 | `frametrace/gui.py:965-968` | Principle 3 (`SKILL.md:26`); hue (c) | `shots/s4-02-rail-1000fps.png`. The rail's value column is measured for `0000.0`, but values print with a thousands separator: `1,021.8` shows as `ι,021.ℓ`, cut at both ends, at 100%, 125% and 150% in both modes. | P1 | Measure the column for `0,000.0` (or the widest value in the list). |
| S4-03 | `frametrace/gui.py:2987-3030` | Principle 7 (`SKILL.md:30`: a lamp plus a word); hue (c) | `shots/s4-03-compare-verdicts.png`. In Compare's table the columns before the verdict have fixed widths (11, 11, 9 characters) and the word comes last, so when the main column narrows (the real window, rail at 553 px) the grid cuts it: `BETTER` → `BET` at 100%, `BE` at 125%; `WORSE` → `WOR`/`WO`; `SAME` → `SAM`/`SA`; `CHANGED` → `CHA`. | P1 | Let the bar column give way first (a minimum of 48 px), then drop the A column, before the verdict loses a letter. |
| S4-04 | `frametrace/gui.py:2368-2381` | `components.md:785` ("The header always shows the full name"); hue (c) | `shots/s4-04-header.png`. The tags pack first, so the title and the meta line get what's left and are cut with no ellipsis. With Plex the meta line ends `… 49,488 frames · first` at 100%, `first 1 s s` at 150%; with the real window's rail the title ends `+2 mo`. | P2 | Wrap the title to two lines before cutting it; end the meta line with an ellipsis (`_fit`, as Compare's cards do); move the tags under the title when they don't fit. |
| S4-05 | `frametrace/gui.py:2757-2777` | Principle 2 (a channel is named by its swatch and label); `components.md` section 31 | `shots/s4-05-compare-legend.png`. Compare's scope head packs its scale with no fit check (the Summary has one, `frametrace/gui.py:2586-2602`), so with a narrower column the last-packed chip loses: the real window shows only `CH1 B` at 100% and a sliver of `REF A` at 150%. The grey trace then has no legend. | P2 | Use `_fit_scope_head`'s rule here: drop the scale before a chip. |
| S4-06 | `frametrace/gui.py:2586-2602` | hue (c) | `shots/s4-06-scope-title.png`. When even the title and the chips don't fit, pack squeezes the title from both sides: `AND FRAME TIME · NEWEST RUN THAT COU` in the 900 px shot, `ND FRAME TIME · NEWEST RUN THAT CO` in the real window at 100%; the same at 125% and 150%. | P2 | Drop the title's suffix (`· newest run that counts`) first, then put the chips on their own line. |
| S4-07 | `frametrace/instruments.py:352-362`; the notes' text in `frametrace/gui.py` | `SKILL.md:52` (a unit sits beside its value, separated by a thin space); principle 3 | `shots/s4-07-unit-wrap.png`. A readout's note wraps at any space, so `median 2.08 ms` breaks into `median 2.08` / `ms` at 100% and 150% in the narrow shots, and `median 1.24` / `ms` in the real window at all three scales. | P2 | Join a number and its unit with a no-break space (U+00A0, or U+202F for the thin space the rule asks for) in every note. |
| S4-08 | `frametrace/gui.py:4385-4388` | hue (c); `components.md` section 39 (a modal over the window) | `shots/s4-08-rename-dialog.png`. Rename opens at the screen's top-left corner, (0, 0), while the window sits at (312, 312); every `window_shots` dialog shot shows the same. The centring code runs, but the dialog lands at the corner. | P2 | Read the window's position after `update_idletasks()` on the root too, and set the geometry after the dialog is mapped (`after_idle`), then check it on Windows. |
| S4-09 | `frametrace/gui.py:183-187` | hue (c) | `shots/s4-09-window-150.png`. At 150% the window asks for 1230 px plus its title bar; the cap is 88% of the screen height (1267 px), not of the work area. Windows placed it at y = 154, so its frame reaches the screen's bottom edge, y = 1440 (`watch.log`: rect 228, 154, 2050, 1440): the window runs behind the taskbar, and on the dev PC the action row ends just above it and the rail foot meets it. | P2 | Cap the height by the work area (`SystemParametersInfoW(SPI_GETWORKAREA)` on Windows) and place the window inside it. |
| S4-10 | `SKILL.md:46`, `:25`; `references/components.md` section 30 | Squint test (`SKILL.md:46`) | `shots/s4-10-squint-split-bar.png`. Blurred, three things stay bright: the trace, Start capture and the split bar, a full-width cyan bar on a GPU-limited run (magenta on a CPU-limited one), at every scale in both modes. Principle 2 allows the colour; the squint test says to remove it. | P2 | Melvin decides: keep the bar's colour and name it in the squint test as the one allowed exception, or draw the bar's segments in neutral tones with only the 8 px channel swatches in colour. |
| S4-11 | `frametrace/gui.py:504-505`, `:915`; `frametrace/feed.py:63-69` | Principle 3 ("A number without a unit or label is a bug"); quick validation (`SKILL.md:74`) | `shots/s4-11-cover-labels.png`. With the column heads covered, the rail's numbers have no unit: `499.9`, `+11.2%`; under "Hit a target FPS", `100`, `+0 pp` and `40`. The unit lives only in the column head (`AVERAGE FPS`, `AT TARGET %`). | P2 | Add the unit to each heading's row in `text3` (`FPS`, `%`), or after the value on the selected row (`499.9 FPS`). |
| S4-12 | `SKILL.md:46` | Squint test; principle 6 (`SKILL.md:29`) | `shots/s4-12-squint-light.png`. In light mode the strongest mass in the blurred view is the scope screen, dark on paper; the test only speaks of bright things, so it has no answer for light mode. | P3 | Add a light-mode line to the test: "in light mode the screen is the one dark mass; beyond it only the trace and the primary button may stand out." |
| S4-13 | `frametrace/gui.py` readout row (`self.readouts`); `frametrace/goals.py` | Quick validation (`SKILL.md:74`: the labels describe a complete panel) | `shots/s4-13-target-readouts.png`. Under "Hit a target FPS" the rail ranks rows by `AT TARGET %`, but the Summary has no readout for time at target, so the panel's labels don't name the goal's own measure. | P3 | Under the target goal, show `AT TARGET` (percent of seconds at or above the target) in the readout row, in place of the CPU-side 1% low. |
| S4-14 | `frametrace/instruments.py:685-690`; `frametrace/gui.py:2586-2602` | hue (c) | `shots/s4-14-3600s.png`. A 3600 s capture prints `3599.0 s` in the header and the scale, and at 100% the scale (`25 FPS/div · 7.5 ms/div · 300 s/div · 3599.0 s`) no longer fits beside the chips and is dropped; it fits at 125% and 150%. | P3 | Print lengths of 10 minutes or more as `59:59` (and `s/div` as `5 min/div`), which keeps the scale short enough to stay. |
| S4-15 | `frametrace/gui.py:2692` | Internal consistency (one number, one format) | `shots/s4-15-number-format.png`. Compare's capture card prints the average as `1021.8`; the readout, the rail and the report print `1,021.8`. | P3 | Format the card's value like the readout. |
| S4-16 | `tools/window_shots.py:350-355` | `AGENTS.md` section 6 (`window_shots.py shots` is the check for UI work) | `shots/s4-16-shots-hang.png`. On the dev PC the light pass stopped at the rename dialog in both runs: the Escape sent to `root.focus_get()` didn't reach the dialog, so the run waited until the dialog was cancelled by hand. | P3 | Close the dialog by destroying its toplevel after the grab (the stage 4 wrapper does this). |

### Count

| Severity | Findings |
|---|---|
| P1 | 3 |
| P2 | 8 |
| P3 | 5 |

| Measure | Count |
|---|---|
| Synthetic shots taken / looked at (35 views, 2 modes, 3 scales) | 210 / 51 |
| Extreme shots taken / looked at (12 views, 2 modes, 3 scales) | 72 / 17 |
| Unchanged `window_shots.py` run at 100% | 70 shots |
| Real-window grabs saved / looked at | 179 / 49 |
| Hue's four questions answered (3 scales × 2 modes) | 6 rows, 24 answers |

The P1s to settle first: S4-01, because every screenshot the project publishes depends on it,
and S4-02 and S4-03, where a number and a verdict become unreadable. Most P2s are one cause:
the main column narrower than the layouts assume (a dragged rail, 125% and 150%), which
`window_shots.py` doesn't reach at its default width. S4-10 changes a design rule, so it needs
Melvin's call. The shots are on the dev PC in `~\frametrace\shots\` (untracked, safe to
delete); the committed evidence is in `docs/project/audits/shots/`.

## Stage 5: fix and hand over (2026-11-30)

Branch `fix/design-audit` at `b3b829f` (stage 4). Scope from Melvin: fix every P1 and P2, and
every P3 whose fix is a docs line; model first (`design-model.yaml`, then the references and the
four HTML proofs, then `theme.py`, then the app). Where the model and the app disagree and
either could be right, nothing was picked: those are under "For Melvin" with both options.

### Method

- Rules: hue `SKILL.md` "Remix" (edit the model first, then regenerate only the affected
  files; Phase 14 isn't optional) and Phase 14 (validator, screenshot review of every changed
  artifact in both modes, manual cross-checks of accent, spacing and components).
- Before starting: `git fetch` and the open PRs. Only #32 was open (community data, touches
  `skills/frametrace-cs2/SKILL.md` only), so nothing overlapped `gui.py`, `theme.py` or
  `instruments.py`.
- Model and references edited by exact-match replacements, checked by hue's validator and a
  contrast script that resolves the model (the matrix in `tokens.md` comes from it).
- Proofs: every CSS value scanned against the model's scales (a script listing off-scale
  spacing, radii and type), then screenshots with headless Chrome and Playwright, both modes,
  every library category, with the bundled Plex installed so the fonts render.
- App spacing (S2-01): an AST pass rewrote every `px(N)` inside `padx`, `pady`, `ipadx` and
  `ipady` to `sp("step")` (316 values read as steps, 103 of them moved onto the scale); the
  nudges were replaced by offsets from font metrics (`instruments.mid`, `baseline_gap`) before
  the pass ran. Spacing outside those arguments (spacers, the tree's gutter, the header's column
  pads) was edited by hand.
- Gates: `node <hue>/scripts/validate.mjs design/frametrace-design` exits 0; `pytest` 172 pass,
  1 skip under `xvfb-run` (162 pass, 11 skip without a display); `ruff check .` clean;
  `tools/window_shots.py shots --allow-fallback` (all 35 views, dark and light, 70 shots, looked
  at), plus targeted shots: the narrow Summary and Compare, a 553 px rail, the hotkey error,
  the analysing state. Linux Tk can't load Plex Medium and SemiBold, so those roles fall back
  in these shots (the tool now says so, S4-01); light mode was judged on them by eye.

### Outcome

Of 108 findings: 78 fixed; 2 fixed in part with the rest for Melvin (S2-07, S3-04); 22 for
Melvin, in 17 decisions; 6 won't fix here (P3 code changes, outside this stage's brief).
After Melvin's review on PR #33 all 17 decisions are applied (below, "Melvin's decisions,
applied") and S2-12 is fixed, so 5 won't-fix findings remain (S3-07, S3-11, S4-13, S4-14,
S4-15).

| ID | Sev | Outcome | What changed |
|---|---|---|---|
| S1-01 | P1 | fixed | `trace_hover` {brand.400} and `trace_pressed` {brand.600}, mode-fixed, in the model, docs, proofs and `theme.py`; `FlatButton` uses them, so Start capture and Save stay yellow on hover in light mode. `accent_hover` is brass text only |
| S1-02 | P1 | fixed | Rule in the model, `tokens.md` and `SKILL.md` 2.4: `text3` on `surface2`/`surface3` reads `text2`. Rail rows, headings, baseline headers and the baseline page's rows lift their `text3` parts while hovered, selected or shown |
| S1-03 | P1 | fixed | `text4` is for disabled controls and decorative separators only; placeholders, hints and empty markers (`---`, `n/a`, `unknown`, `Hz`) are `text3` in the model, docs, proofs and the app. This changes the rule in `AGENTS.md` section 6, updated in this PR |
| S1-04 | P1 | fixed | No status colour on text: delta cells, the bundle warnings and the profile's changes are a lamp plus a `text1`/`text2` number or sentence (spec, library helper text, `gui.py`) |
| S1-05 | P1 | fixed | `border_control` (neutral.575 #6A6862 dark, 3.06:1; neutral.525 #88867F light, 3.03:1) for inputs, selects, checkboxes and radios; their hover border is `text3` (the old `text4` hover was fainter than the new edge) |
| S1-06 | P2 | for Melvin | Decision A. Only the indeterminate checkbox's yellow, which contradicted the neutral checked fill, was corrected |
| S1-07 | P2 | fixed | The landing header's Download is secondary |
| S1-08 | P2 | fixed | `goal_select` rewritten from section 37; the goal left the app screen's rail in `content_seed` |
| S1-09 | P2 | fixed | Lamp `info` = `text3` in the model; Info alert `surface1` + `text3` lamp; Info badge neutral; `--info` removed from section 8 |
| S1-10 | P2 | fixed | `screen_text` and `hitch` in the model, emitted on every platform; the scope spec and the proofs use them |
| S1-11 | P2 | fixed | `typography.roles`: every role tied to a step and a family; tables in `tokens.md` and `platform-mapping.md` |
| S1-12 | P2 | fixed | `platforms.tk` block: point sizes, why heading, readout and display drop, tracking, corners, motion, menus, lists. Readout corrected to 22 pt; the `Primary.TButton` sample (not shipped) replaced. Button padding stays with decision B |
| S1-13 | P2 | fixed | Radii primitive 1 and `indicator: 1` for lamps, swatches, thumbs, the radio dot and segmented items |
| S1-14 | P2 | fixed | Semantic `sm_plus: 12` ("inner padding of controls, tiles, menu items and banners") |
| S1-15 | P2 | fixed | Onto the scale: tag and badge padding 8, toggle inset 2, rail grip 8, shelf inset 8, row gutter 8, dialog 16/24/16, prompt 8/16. The 10 px chevron is an icon size (`iconography.sizes.chevron`) |
| S1-16 | P2 | fixed | Component dimensions in the model: modal, checkbox, tag, toggle thumb, tooltip, toast, spinner, slider, menu, rows |
| S1-17 | P2 | fixed | `iconography.sizes` and `focus` (1 px, 2 px offset) in the model; the proofs' 14, 20 and 24 px icons dropped |
| S1-18 | P2 | fixed | `preview.html`: spacing on the scale, display at 48 px, indicator radii, hitch and screen tokens, 4 px bloom, wordmark tracking removed |
| S1-19 | P2 | fixed | `component-library.html`: spacing on the scale, type floors, indicator radii, the 44 px button and the 1400 ms bar removed |
| S1-20 | P2 | fixed | `landing-page.html`: section headings, quote, price and CTA on the type scale, readouts 32 px, spacing on the scale; the hero clamp kept |
| S1-21 | P2 | fixed | `app-screen.html` on the scale and the model's tokens; the top bar, field and tab heights left as the window ships them (decision B) |
| S1-22 | P2 | for Melvin | Decision B |
| S1-23 | P2 | for Melvin | Decision B |
| S1-24 | P2 | fixed | Tag: 20 px, `0 8px`, Plex Mono 500 11 px uppercase 0.04em in the model and all three proofs; the window's tags 20 px with 8 px sides (Tk note: `mono_xs` 400, no tracking) |
| S1-25 | P2 | fixed | Modal 440 px in the model and the library; the text dialog's prompt wraps at 392 px between 24 px sides |
| S1-26 | P2 | fixed | Library menu items 12 px |
| S1-27 | P2 | fixed | Bloom `{blur: 4px, opacity: 0.35}` in the model; the proofs blur 4 px |
| S1-28 | P2 | fixed | One delta-bar rule in the model and sections 32 and 50 (stretches; gives way to 48 px; a third at 64-320 px on the baseline page) |
| S1-29 | P2 | fixed | Panels 16 px and readouts 12 × 16 px in the proofs |
| S1-30 | P2 | fixed | Section 4 points capture rows at section 38 |
| S1-31 | P2 | fixed | Key cap ring 35% in the model and the spec |
| S1-32 | P2 | fixed | The large button dropped from the library and the landing page; "no larger size" in the model |
| S1-33 | P2 | for Melvin | Decision D. Section 49's scope title now says `FPS AND FRAME TIME` |
| S1-34 | P2 | fixed | `SKILL.md` quotes the rail rule |
| S1-35 | P2 | for Melvin | Decision E |
| S1-36 | P2 | fixed | Type budget rewritten in `SKILL.md`, the model and `tokens.md` |
| S1-37 | P2 | for Melvin | Decision F |
| S1-38 | P2 | fixed | Channel edges removed from tags |
| S1-39 | P2 | fixed | Pricing checks in `text2` |
| S1-40 | P2 | fixed | Indeterminate bar, button spinner and the 24 and 32 px spinners removed |
| S1-41 | P2 | fixed | Shadows in the `[data-theme="light"]` block |
| S1-42 | P2 | fixed | Media block scoped to `:root:not([data-theme="dark"])` |
| S1-43 | P3 | fixed (docs) | brand.100, 200, 300 and 900 dropped; brand.600 is `trace_pressed` |
| S1-44 | P3 | fixed (docs) | Elevation references primitives |
| S1-45 | P3 | fixed (docs) | Full contrast matrix in `tokens.md`, both modes, four grounds |
| S1-46 | P3 | fixed (docs) | `--ch1-text`..`--ch3-text` and Tk keys; `accent-hover` in Tailwind |
| S1-47 | P3 | fixed (docs) | 100 and 220 ms noted as deliberate; tooltip, toast and spinner durations in the model |
| S1-48 | P3 | fixed (docs) | Hitch-time and PC-latency noise bands in the model |
| S1-49 | P3 | fixed (docs) | Principle 3: readouts vs prose |
| S1-50 | P3 | fixed (docs) | One sentence on SwiftUI |
| S2-01 | P2 | fixed | `theme.SPACE` (with `sm_plus`, `3xl`, `4xl`) and `theme.sp()`; every padding and gap reads a step; nudges from font metrics; rows 28 px (S3-10). The control sizes Melvin is deciding sit in one place, `theme.CONTROL` |
| S2-02 | P2 | fixed | `px()` on the accent edges and their offsets, the tab underline, the hitch dash, the field padding and the list's arrows |
| S2-03 | P2 | for Melvin | Decision B |
| S2-04 | P2 | for Melvin | Decision C |
| S2-05 | P2 | fixed | `summary.number_runs` knows F-keys and chords; the top bar's hints, the hotkey note, the tab hint (`SilkHint`), the copy note and the text dialog's prompt set numbers and keys in Plex Mono; counts left the dialog titles. Menus are a written Tk exception (S2-08) |
| S2-06 | P2 | fixed | The selection menu's title is a normal `text2` entry; the current baseline keeps its tick, enabled, doing nothing |
| S2-07 | P2 | fixed, glyph for Melvin | Text selection on `surface2`; `instruments.Progress` deleted; the wordmark glyph goes with decision A |
| S2-08 | P3 | fixed (docs) | Native menus written down as the desktop's popover |
| S2-09 | P3 | fixed (docs) | The arrow is a separator under S1-03's rule, named so in section 33 |
| S2-10 | P3 | for Melvin | Decision G |
| S2-11 | P3 | for Melvin | Decision H |
| S2-12 | P3 | fixed (after review) | Won't fix in stage 5 (P3 code); Melvin asked for it on PR #33: `tests/test_design_model.py` |
| S2-13 | P3 | fixed (docs) | `platform-mapping.md` shows the shipped `SPACE` and `sp()`, and says there is no radius constant |
| S2-14 | P3 | fixed (docs) | Tk block: which roles lose tracking; display reserved |
| S3-01 | P1 | fixed | `show_note(level=)`: a failed save is an error lamp, a partial delete a warning lamp |
| S3-02 | P2 | fixed | While stopping and analysing, Start capture keeps its label and is disabled (no yellow) |
| S3-03 | P2 | fixed | The hotkey field shows an error border (ttk `invalid` state) and the note is an error lamp plus a `text1` sentence |
| S3-04 | P2 | fixed, ring for Melvin | Tabs, the segmented controls and the scope's chips take focus; arrows and Space work. How the ring looks is decision I |
| S3-05 | P2 | fixed | Dropdown lists in Plex Sans; the hotkey and length lists in Plex Mono (`theme.list_font`) |
| S3-06 | P3 | fixed (docs) | The Tk listbox written down as the list's desktop form |
| S3-07 | P3 | won't fix | The list's ttk scrollbar is a code change (P3) |
| S3-08 | P3 | fixed (docs) | Section 7 describes the native menu |
| S3-09 | P3 | for Melvin | Decision C |
| S3-10 | P3 | fixed | Rows 28 px for one line, as the code's own comment said (with S2-01) |
| S3-11 | P3 | won't fix | A heading hover is a code change (P3); writing it into the spec alone would make the spec wrong |
| S3-12 | P3 | for Melvin | Decision B |
| S3-13 | P3 | for Melvin | Decision B |
| S3-14 | P3 | fixed (docs) | Desktop state changes are instant (Tk block, `tokens.md`) |
| S3-15 | P3 | for Melvin | Decision J |
| S3-16 | P3 | fixed (docs) | Section 27: caption size in Plex Mono. The profile's unit is still `mono_xs` (P3 code) |
| S3-17 | P3 | for Melvin | Decision K |
| S3-18 | P3 | for Melvin | Decision L |
| S3-19 | P3 | for Melvin | Decision M |
| S3-20 | P3 | fixed (docs) | Section 8 and 21: two fix buttons when both are real; PresentMon missing is a warning. The banner's buttons sit 16 px from its edge |
| S3-21 | P3 | fixed (docs) | Section 8 describes the empty state the window draws |
| S3-22 | P3 | for Melvin | Decision N |
| S3-23 | P3 | fixed (docs) | The band, minor ticks, dashed hitch line, label plate and message plate in the model and section 28 (plates on the scale: 4 px) |
| S3-24 | P3 | for Melvin | Decision G |
| S3-25 | P3 | for Melvin | Decision O |
| S3-26 | P3 | fixed (docs) | The 10 px canvas, track and centre line in section 32 and the model |
| S3-27 | P3 | for Melvin | Decision P |
| S3-28 | P3 | fixed (docs) | The four stale lines in `components.md` |
| S4-01 | P1 | fixed | `window_shots.py` registers Plex, prints each role's face, and stops on a fallback unless `--allow-fallback`. The README images still need retaking on the dev PC |
| S4-02 | P1 | fixed | The rail's value column measures `0,000.0` |
| S4-03 | P1 | fixed | The delta bar gives way to 48 px, then the A column goes; the verdict word stays whole |
| S4-04 | P2 | fixed | The header title wraps to two lines, the subtitle ends in an ellipsis, the tags move under the title |
| S4-05 | P2 | fixed | `PanelHead` on Compare's scope: the scale steps aside before a chip |
| S4-06 | P2 | fixed | `PanelHead`: scale, then the title's suffix, then the chips take their own line |
| S4-07 | P2 | fixed | A readout's note joins number and unit with a no-break space |
| S4-08 | P2 | fixed | The text dialog is placed after layout (withdrawn, placed, shown, placed again after idle) |
| S4-09 | P2 | fixed | The window is capped and placed inside the work area (`SPI_GETWORKAREA`) |
| S4-10 | P2 | for Melvin | Decision Q |
| S4-11 | P2 | fixed | Each heading's line shows the list's unit where the values end (`FPS`, `%`) |
| S4-12 | P3 | fixed (docs) | Light-mode line in the squint test |
| S4-13 | P3 | won't fix | A target readout is a code change (P3) |
| S4-14 | P3 | won't fix | `59:59` lengths are a code change (P3) |
| S4-15 | P3 | won't fix | Compare's card format is a code change (P3) |
| S4-16 | P3 | fixed | Dialogs are closed by destroying their toplevel: the hang reproduced here and blocked this stage's own screenshot check |

### For Melvin

Each is a place where the model and the window disagree and both are defensible. Nothing was
changed in either direction.

| Decision | Findings | Option 1 | Option 2 |
|---|---|---|---|
| A. The yellow budget | S1-06, S2-07 glyph | Trace (and the swatches that name it), primary button, focus ring, one selection marker; move the tab underline, toggle, slider fill, radio dot, checked menu square, `NEW` badge, spinner, featured edge, recording line and wordmark glyph to `text1` or a neutral | Keep today's yellows and widen principle 1, `tokens.md` and `AGENTS.md` ("one yellow element per screen") to list them |
| B. Desktop control sizes | S1-22, S1-23, S2-03, S3-12, S3-13 (S1-12's button padding) | Size the window to the model: 36 px buttons and fields with 16 and 12 px sides, 32 px ghost, 36 px tabs, a 48 px top bar | Write the shipped sizes into `platforms.tk`: buttons 34 (ghost too), fields 32, tabs 33, top bar 52. Either way it's one edit to `theme.CONTROL` |
| C. Tk stroke widths | S2-04, S3-09 | Write Tk's widths into the model: CH1, FPS and REF 2 px, CH2 and CH3 1 px, bloom a 4 px line at 35%, chevrons 2 px | Draw every channel and chevron at one width (Tk can't draw 1.5 px) |
| D. Scope legend labels | S1-33 | The window's `CH1 FRAME`, `CH2 GPU`, `CH3 CPU` into the model | The model's `CH1 FRAME TIME`, `CH2 GPU BUSY`, `CH3 CPU BUSY` into the window (longer: they move to their own line sooner) |
| E. Toasts | S1-35 | Confirm on Copy's own label ("Copied · 2,184 chars" for 2 s) and drop section 22 | Narrow `AGENTS.md` section 6 to `SKILL.md`'s wording (no toasts for capture results) and keep the action-row note |
| F. The rail's key column | S1-37 | Silk keys (principle 4) | Sentence-case `text2` keys, named as an exception in principle 4 |
| G. Scope label size | S2-10, S3-24 | `mono_sm` (12 px, the spec's caption) | `mono_xs` (10.7 px) written into section 28 |
| H. Compare's A value | S2-11 | `text2` (the model) | `text3` (the window: "the older run") into the model |
| I. Focus ring | S3-04 | A 1 px accent ring 2 px outside the control (a frame around it) | Tk's ring in place of the border, written into `platforms.tk` |
| J. Headline numbers | S3-15 | Numbers at a heading-size mono | The `readout` pairing written into section 34 (with the body pairs: one step smaller, as Plex Mono runs wider) |
| K. Report line pitch | S3-17 | 1.5 (18 px) | 20-21 px written into section 3 |
| L. Header tile | S3-18 | 40 px (section 18's lg) | 36 px added to section 18 |
| M. Split bar gaps and no data | S3-19 | Gaps in `--background` (a notch), the last segment to the edge, the silk no-data form in Compare | Gaps in the panel's ground (a cut), written into section 30 |
| N. Scope heights | S3-22 | A 168 px screen alone (frame time 128 px either way) | `SPLIT_EXTRA` 144 (frame time 144 px either way) |
| O. Compare's legend chips | S3-25 | A plain legend (swatch and mono label, no chip ring) | Toggles like the Summary's |
| P. Data rows | S3-27 | Left-aligned values written into section 4 (they stay next to long keys) | Right-aligned values |
| Q. The split bar in the squint test | S4-10 | Keep its colour and name it as the squint test's one exception | Neutral segments; colour only in the 8 px swatches |

### Melvin's decisions, applied

Melvin decided all 17 on PR #33 (2026-11-30): option 1 for A, O and Q; for the rest, the option that matches what the window ships, written into the model and the references with no window change. Applied model first, on the same branch.

| Decision | Chosen | What changed |
|---|---|---|
| A | Option 1 | Yellow is the trace and the swatches that name it, the primary button, the focus ring and the selected row's edge. Principle 1, the anti-pattern, the squint test's wording, `tokens.md`, `components.md`, the model's colour rules and `AGENTS.md` section 6 say so. Neutral (`text1`) now: the tab underline, the recording line, a drop target's ring (rows, headings and baseline headers alike) and the wordmark's glyph in the window; in the proofs also the switch, radio, checked menu item, slider fill (`text2`), progress, spinner, featured and selected cards, links. `accent_subtle` and `accent_hover` stay in the model (hue requires them) but nothing draws them |
| B | Shipped | `platforms.tk.controls`: buttons 34 px (ghost too), small 28, fields 32, tabs 33, top bar 52; a `top_bar` component (52 px) in the model; `components.md` names the 36 px controls as the web sizes |
| C | Shipped | `platforms.tk.strokes`: CH1, FPS and REF 2 px (3 at 150%), CH2 and CH3 1 px, chevrons 2 px, the bloom a line twice the trace's width at 35% |
| D | Shipped | `CH1 FRAME`, `CH2 GPU`, `CH3 CPU` in the model and every proof |
| E | Shipped | No floating toast in the window: the model's `toast.desktop` and `components.md` section 22 describe the action-row note; the app-screen proof shows it there; `AGENTS.md` section 6 says "no toast popups for capture results" like `SKILL.md` |
| F | Shipped | Principle 4 names the rail's RECORDING keys as its one exception; a `rail_settings` component |
| G | Shipped | `mono_xs` for the scope's scale, axis and time labels, the worst hitch's label and the readout's sub-line (model, section 27, 28, proofs) |
| H | Shipped | Compare's A value `text3` (the older run) |
| I | Shipped | `platforms.tk.focus`: Tk's ring in place of the control's edge; a note under section 1 |
| J | Shipped | Section 34 and `prose_numbers.pairs`: numbers one step below their words, a headline's numbers at readout size |
| K | Shipped | The report's 20-21 px line pitch in section 3 and a `report` component |
| L | Shipped | A 36 px header tile in section 18 and an `avatar` component |
| M | Shipped | Gaps in the panel's ground (a cut), each segment followed by one; the Summary's empty bar and Compare's mono line without data (section 30, a `split_bar` component, the proofs) |
| N | Shipped, neither option | Neither option is what ships: the screen is 184 px alone (one 144 px pane) and 312 px split (two 128 px panes). The model and section 28 now say that, and drop the claim that frame time keeps its size |
| O | Option 1 | Compare's legend is a plain key (swatch and `mono_xs` `text2` label, no chip, no ring), in the window, the model and section 31 |
| P | Shipped | Section 4's data row: the value left-aligned after a key column sized to the longest key; a `data_row` component |
| Q | Option 1 | The squint test (`SKILL.md` 2.1 and section 4 of the workflow) names the split bar as its one exception; section 30 and the model's `split_bar.color` |

Also from the review: S2-12's test (`tests/test_design_model.py`) checks `theme.py`'s colours in both modes, its spacing steps and the top bar against the model, and the channel text tokens have one name in both (`ch1_text`, `ch2_text`, `ch3_text`; the model's `channel_text_light` is gone). The F-key finder no longer sets the `F1` of a name like `F1 25` in Plex Mono.

### Checked on Windows (2026-11-30)

On the dev PC (Windows 11, 1440p OLED, Python 3.15), branch `fix/design-audit` at `0d25fdd`, by
Claude through the Claude desktop app with Melvin running the commands. Evidence in
`shots/s5-*.png`.

| Item | Result |
|---|---|
| `pytest` on Python 3.15 | 176 pass, 1 skip at `c1b9b44`; 177 pass, 1 skip at `0d25fdd` |
| README images (S4-01) | Retaken with `tools/window_shots.py docs/images --readme`: every type role in IBM Plex; committed (`2a72598`) |
| Every view with real Plex | `tools/window_shots.py` at 100%, 125% and 150%, dark and light: 210 shots looked at, nothing clipped or overlapping |
| Work area at 150% (S4-09) | The window opens with its frame above the taskbar; the action row and the rail's foot are whole (`s5-03`) |
| Dialog position (S4-08) | Centred over the window, a third of the way down, at 100%, 125% and 150% (`s5-04`) |
| Hotkey error (S3-03) | A second window, which can't take F10, shows the red field edge, the error lamp and a `text1` sentence on Windows' ttk (`s5-02`) |
| Keyboard focus (S3-04) | The theme and length switches, fields, checkboxes, buttons and chips show their ring. Two failures, both fixed in `0d25fdd` and checked at 125% and 150% (`s5-01`): Tk on Windows draws no highlight ring on a label, so a focused tab showed nothing (the label now sits in a frame that takes focus); and in dark mode the primary button's accent ring was its own yellow fill (its ring is `text1` now) |
| Light mode | Exact in the `window_shots` images (#F7F6F2 ground, #ECEAE4 panels, #F5C518 fill, `s5-05`); a live dark-to-light switch matches a fresh light window. Screenshots taken through computer use on this PC shift colours (HDR: #F5C518 reads #E9F91C, light greys clip to white, `s5-06`), so light mode by eye is still Melvin's to see |

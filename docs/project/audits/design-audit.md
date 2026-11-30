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

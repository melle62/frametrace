# frametrace-design: Components

All components are `source: derived`: Frametrace is a new brand with no prior UI to observe. Every value below comes from `design-model.yaml`.

## 1. BUTTONS

### Variants

| Variant | Background | Text | Border | Radius | Height |
|---------|-----------|------|--------|--------|--------|
| Primary | `--trace` (#F5C518) | `--on-accent` | none | 2px | 36px |
| Secondary | `--surface2` | `--text1` | 1px solid `--border-visible` | 2px | 36px |
| Ghost | transparent | `--text2` | none | 2px | 32px |
| Destructive | transparent | `--error` | 1px solid `--error` | 2px | 36px |

One primary button per screen. In the desktop app it is **Start capture** on every view (it becomes **Stop capture** while recording); Copy report is secondary. There are two sizes, large and small: no larger button. The heights here are the web sizes; the window's buttons are 34px, the ghost too, and small 28px (`platforms.tk.controls`, `theme.CONTROL`).

### Specs

| Property | Value |
|----------|-------|
| Height (large) | 36px |
| Height (small) | 28px |
| Padding (large) | 0px 16px |
| Padding (small) | 0px 12px |
| Font | `IBM Plex Sans` 600, 13px |
| Min touch target | 36px (desktop pointer app; 44px on touch) |
| Icon gap | 8px, icon 16px |
| Hotkey hint | Optional trailing key cap (`mono_xs`), e.g. `F10`: `--on-accent` text, its 1px ring `--on-accent` mixed 35% into the fill |

### States

| State | Change |
|-------|--------|
| **Hover** | Primary: `--trace-hover` (brand.400) fill in both modes, never `--accent-hover`. Secondary: `--surface3`. Ghost: `--text1` on `--surface2` |
| **Active / Pressed** | Primary: `--trace-pressed` (brand.600) fill. Secondary: `--surface1`. 100ms ease-out |
| **Disabled** | `--text4` text, `--surface1` fill, `--border` border; primary loses its yellow |
| **Focus** | 1px `--accent` outline, 2px offset |

**In the desktop app** focus is Tk's highlight ring: 1px `--accent` drawn in place of the control's own edge, 0px offset, because a Tk widget can't draw outside itself (`platforms.tk.focus`). On the primary button that ring is `--text1`, because `--accent` is its own fill in dark mode. Every "1px `--accent` outline, 2px offset" below reads that way in the window.

---

## 2. CARDS / SURFACES

### Standard Card
- Background: `--surface1`
- Border: 1px solid `--border`
- Radius: 4px (machined corner, never more)
- Padding: 16px
- Shadow: none (light) / none (dark)

### Featured Card
- Background: `--surface1` + a 2px `--text1` top edge (used once per screen at most, for the selected capture summary; neutral: yellow is the trace's)
- Radius: 4px
- Shadow: `0 0 0 1px #C8C5BC` (light) / `0 0 0 1px #3A3A36` (dark)

### Compact Card
- Radius: 4px
- Padding: 8px 12px
- Same background and border as standard

### Content Layout
- Title: `--subheading`, `--text1`; or a `--label` silk-screen legend for instrument panels
- Description: `--body-sm`, `--text2`
- Metadata: `--caption`, `--text3`, Plex Mono for any value
- Internal spacing between elements: `--space-sm`
- Press state: interactive cards go one surface step up on hover and show a 2px `--text1` edge when selected (a card isn't a row: yellow marks only the selected row's edge)

---

## 3. INPUTS

### Text Field

| Property | Value |
|----------|-------|
| Height | 36px (the window: 32px, 8px by 5px of padding, `theme.CONTROL`) |
| Background | `--background` (a well, one step below the panel) |
| Border | 1px solid `--border-control` (3:1 against the panel) |
| Radius | 2px |
| Padding | 0 12px |
| Font | Plex Sans 400, 13px; Plex Mono when the value is technical (process names, hotkeys, seconds) |
| Placeholder | `--text3`, in the field's own font |
| Text | `--text1` |

### Label
- `--label` style, 11px uppercase, 0.08em, `--text3`, 8px above the field
- Helper text below: `--caption`, `--text3`

### States

| State | Treatment |
|-------|-----------|
| Hover | Border `--text3` |
| Focus | Border `--accent`, no glow |
| Error | Border `--error`; under the field an error lamp and a `--text1` sentence (status colors never color text) |
| Disabled | `--surface1` fill, `--text4` text |

### Multiline
- The report viewer is a read-only multiline field: `--background` well, Plex Mono 12px (`mono_sm`), 20 to 21px from one line to the next (2px above and below each line) and 18 to 19px between the lines of a wrapped one, 16px padding, 1px `--border`, at most 920px wide with its scrollbar right beside it (long report lines are hard to read across a wide window)
- Editable textareas share the text field border and focus rules, min-height 96px

---

## 4. LISTS / DATA ROWS

### Standard Row

| Property | Value |
|----------|-------|
| Height | 40px, 52px for two lines (rows in the captures rail follow section 38: 28px) |
| Padding | 0 12px |
| Divider | 1px `--border` |
| Primary text | `--body-sm`, `--text1` |
| Secondary text | `--caption`, `--text3`, mono for times and durations |
| Trailing value | Plex Mono, right-aligned, `--text1` |
| Leading | 8px status lamp |

### Interaction States

| State | Treatment |
|-------|-----------|
| Hover | `--surface2` |
| Selected | `--surface2` + 2px `--accent` left edge |
| Multi-selected (compare) | Same as selected; a mono `A` / `B` marker replaces the lamp |

### Data Row (Label + Value)
- Label left in `--label` uppercase `--text3`, in a column sized to the longest label; the value left-aligned after it in Plex Mono `--text1`, so a long value stays next to its key; unit in `--caption` `--text3`
- Used for the system block: `CPU  7800X3D 8C/16T`, `RAM  6000 MT/s`

---

## 5. NAVIGATION / TAB BAR

### Tab Bar
- Desktop app uses underline tabs at the top of the main column: `SUMMARY`, `REPORT`, `GAME`, `SYSTEM`, `COMPARE`
- Height 36px (the window: 33px, 8px, a 14px silk line, 8px, the 2px indicator, the 1px rule), labels in `--label` style, gap 24px, bottom rule 1px `--border`

### Tab States

| State | Treatment |
|-------|-----------|
| Active | `--text1` + 2px `--text1` underline (neutral: the label says which tab) |
| Inactive | `--text3` |
| Hover | `--text2` |
| Disabled | `--text4` (COMPARE until two captures are selected) |

### Navigation Bar
- Window top bar: 52px, `--background`, wordmark left (its trace-shaped glyph in `--text1`: it names the product, it isn't the measurement), status lamp and state text center-left; right: the System tweaks ghost button (opens section 51's page), the Dark / Light segmented switch, then the primary action. A fixed-length recording fills a 2px `--text1` line along its bottom
- Marketing header: 64px, wordmark, four mono links, primary button

---

## 6. TAGS / CHIPS

| Property | Value |
|----------|-------|
| Height | 20px |
| Padding | 0 8px |
| Font | Plex Mono 500, 11px, uppercase, 0.04em (desktop: `mono_xs`, Plex Mono 400, no tracking) |
| Background | `--surface2` |
| Text | `--text2` |
| Radius | 2px |
| Line height | 1 |

### Selected State
- `--surface3` fill, `--text1` text (neutral: yellow is the trace's)

### Status Variants
- `--success-bg` / `--success`, `--warning-bg` / `--warning`, `--error-bg` / `--error`
- Display-path tags (`DXGI`, `INDEPENDENT FLIP`, `VSYNC OFF`) are always neutral

---

## 7. OVERLAYS

### Modal / Dialog

| Property | Value |
|----------|-------|
| Width | 440px |
| Background | `--surface1` |
| Border / shadow | Level 3 |
| Radius | 4px |
| Padding | 24px |
| Title | `--subheading` |
| Backdrop | neutral.950 at 60% (`rgba(20,20,19,0.6)`) |
| Actions | Right-aligned, primary last |

### Bottom Sheet
- Not used in the desktop app. On narrow web layouts: full-width, top radius 4px, `--surface1`, level 3, 16px padding, a 32x2px `--border-visible` grabber

### Dropdown / Popover

| Property | Value |
|----------|-------|
| Background | `--surface1` |
| Border | Level 2 ring |
| Radius | 4px |
| Item height | 32px |
| Item padding | 0 12px |
| Item hover | `--surface2` |
| Checked item | Leading 8px square in `--text1` |
| Divider | 1px `--border`, 4px vertical margin |
| Disabled item | `--text4`, set on each disabled entry (and its submenus') as the menu opens: Windows otherwise draws it in the menu's text colour until hovered, so it looks clickable (`gui.Menu.dim`). Only for entries that do nothing because they can't: a title or the current value is read, so it is a normal entry in `--text2` that does nothing |

**In the desktop app** context menus are native Tk menus (`platforms.tk.menus` in the model): one font for a menu's labels and accelerators (`body_sm`, Plex Sans), so counts and shortcuts in a menu stay Sans; no level 2 ring; Tk's own item height and separators; a checked entry is a `✓` glyph in the item's own colour, with four spaces before the others so labels line up.

---

## 8. STATE PATTERNS

### Empty State
- A flat scope screen with only the graticule and a centered mono line: `NO CAPTURES YET`
- Above it, in the verdict panel: "No captures yet." at heading size and one sentence in `--text2` saying how to start. No second button: Start capture in the top bar stays the one primary on the screen

### Loading
- Recording: the scope shows an empty graticule with a static message, the status lamp is `--error` with `REC`, and the top bar alone shows elapsed / length in mono; a fixed-length capture also fills its 2px `--text1` line (a manual one has no end, so no line)
- Analysis: the status lamp is info (`--text3`) with `ANALYZING`, and the scope shows the static message `ANALYZING · READING THE FRAMES`; never a shimmer. While PresentMon stops and the frames are read, Start capture keeps its label and is disabled (it loses its yellow): a click there would do nothing

### Error
- Alert banner in `--error-bg` with an error lamp, a one-line cause and one fix button, or two when both are real fixes ("Restart as administrator", "One-time setup"); "Retry" after a failed download
- PresentMon missing is a warning banner with "Download PresentMon": nothing has failed yet

### Disabled
- `--text4` text and icons, borders drop to `--border`, primary buttons lose the yellow fill

---

## 9. TOGGLE / SWITCH

### Specs

| Property | Value |
|----------|-------|
| Track | 34x18px, radius 2px |
| Thumb | 12x12px square, `--radius-indicator` (1px), 2px inset |
| Off track | `--surface2`, 1px `--border-visible` |
| Off thumb | `--text3` |
| On track | `--text1` (neutral, like the checked checkbox) |
| On thumb | `--background` |
| Label | `--body-sm` right of the track, 8px gap |
| Motion | thumb slides 100ms ease-out |

### States

| State | Treatment |
|-------|-----------|
| Hover | Off track `--surface3` |
| Focus | 1px `--accent` outline, 2px offset |
| Disabled off | `--surface1` track, `--text4` thumb |
| Disabled on | `--text4` track, `--surface1` thumb |

---

## 10. CHECKBOX

### Specs

| Property | Value |
|----------|-------|
| Size | 16x16px |
| Radius | 2px |
| Border | 1px `--border-control` |
| Checked fill | `--text1` (neutral: yellow is the trace, the primary button, focus and the selected row's edge only) |
| Checkmark | CSS shape, 2px `--background` strokes, butt ends |
| Label | `--body-sm`, 8px gap |

### Variants
- Standalone (Beep on start/stop)
- Group (system checks to include in the report)

### States

| State | Treatment |
|-------|-----------|
| Hover | Border `--text3` |
| Focus | 1px `--accent` outline, 2px offset |
| Indeterminate | `--text1` fill, an 8x2px `--background` bar (neutral, like the checked fill) |
| Disabled | `--surface1` fill, `--text4` label |

---

## 11. RADIO

### Specs

| Property | Value |
|----------|-------|
| Size | 16x16px |
| Shape | Square, radius 2px (a round radio would be the only circle in the system) |
| Border | 1px `--border-control` |
| Selected | 8x8px `--text1` square centered, border `--text1` |
| Label | `--body-sm`, 8px gap |

### States

| State | Treatment |
|-------|-----------|
| Hover | Border `--text3` |
| Focus | 1px `--accent` outline |
| Disabled | `--text4` label, `--border` frame |

Prefer a segmented control over a radio group when there are two or three options (Fixed / Manual).

---

## 12. SLIDER / RANGE

### Specs

| Property | Value |
|----------|-------|
| Track | 4px tall, `--surface3`, butt ends |
| Fill | `--text2` |
| Thumb | 4x16px vertical bar in `--text1`, `--radius-indicator` (a cursor line, like a scope marker) |
| Value | Plex Mono readout above the thumb |
| Ticks | 1px `--border-visible` at labelled stops (30 s, 60 s, 100 s, 300 s) |

### States

| State | Treatment |
|-------|-----------|
| Hover | Fill `--text1` |
| Active | Thumb 6px wide |
| Focus | 1px `--accent` outline around the thumb |
| Disabled | Fill `--text4`, thumb `--text4` |

---

## 13. SELECT / DROPDOWN TRIGGER

### Specs

| Property | Value |
|----------|-------|
| Height | 36px |
| Background | `--background` |
| Border | 1px `--border-control` |
| Radius | 2px |
| Value | Plex Mono for hotkeys and seconds (`F10`, `100 s`) |
| List font | Plex Sans for words (goals, benchmark tags, groups); Plex Mono only for the hotkey and length lists |
| Chevron | `ti-chevron-down` 16px, `--text3` |
| Menu | Dropdown / Popover spec |

### States

| State | Treatment |
|-------|-----------|
| Hover | Border `--text3` |
| Open | Border `--accent`, chevron rotates 180deg in 100ms (desktop: the chevron turns `--text1`) |
| Focus | Border `--accent` |
| Disabled | `--surface1`, `--text4` |
| Error | Border `--error`, and under the field an error lamp and a `--text1` sentence ("F12 alone is reserved by Windows for debuggers.") |
| After a pick | The value stays plain `--text1` on the field, never a selection highlight: Tk selects a read-only combobox's text and keeps it selected while it has focus, so a pick drops the selection and hands focus back to the window |

---

## 14. TEXTAREA

Same as the Multiline input: `--background` well, 1px `--border-visible`, radius 2px, 12px padding, min-height 96px, Plex Mono 12px when the content is report text.

### States

| State | Treatment |
|-------|-----------|
| Focus | Border `--accent` |
| Read-only | Border `--border`, no caret, selection `--surface2` (yellow is not a highlighter) |
| Disabled | `--surface1`, `--text4` |

---

## 15. DATA TABLE

### Header Row

| Property | Value |
|----------|-------|
| Height | 32px |
| Font | `--label` uppercase, `--text3` |
| Border | 1px `--border-visible` bottom |
| Alignment | Text columns left, numeric columns right |
| Sort indicator | `ti-arrow-down` 12px in `--text1` on the sorted column |

### Body Row

| Property | Value |
|----------|-------|
| Height | 36px |
| Text | `--body-sm`, `--text2` |
| Numbers | Plex Mono 13px, `--text1`, tabular figures, right-aligned |
| Divider | 1px `--border` |

### Row States

| State | Treatment |
|-------|-----------|
| Hover | `--surface2` |
| Selected | `--surface2` + 2px `--accent` left edge |
| Better / worse cells (compare) | A lamp carries the status; the mono delta beside the value stays `--text1`: `+3.7`, `-12.1` (section 32) |

---

## 16. TABS

### Specs

| Property | Value |
|----------|-------|
| Style | Underline only. No pill tabs. |
| Height | 36px |
| Font | `--label` uppercase |
| Gap | 24px |
| Indicator | 2px `--text1`, full label width, butt ends |
| Hint | Right of the tabs, silk `--text3` for words, `mono_xs` `--text3` for counts and keys (`CTRL+CLICK A SECOND CAPTURE TO COMPARE`); shown only when it fits whole beside the tabs |

### States

| State | Treatment |
|-------|-----------|
| Active | `--text1` + indicator |
| Inactive | `--text3` |
| Hover | `--text2` |
| Focus | 1px `--accent` outline around the label. Tabs take focus with Tab; ← and → move between them, Ctrl+Tab cycles from anywhere |
| Disabled | `--text4` |

---

## 17. BREADCRUMB

### Specs

| Property | Value |
|----------|-------|
| Font | Plex Mono 12px |
| Separator | `/` in `--text4` |
| Links | `--text3`, hover `--text1` |
| Current | `--text1` |
| Example | `captures / 2026-11-26 / 211402-cs2` |

---

## 18. AVATAR

### Sizes

| Size | Dimensions |
|------|------------|
| sm | 20px |
| md | 28px |
| header | 36px: the capture header's tile, initials in `mono_sm` |
| lg | 40px |

### Specs

| Property | Value |
|----------|-------|
| Shape | Square, radius 2px |
| Fill | `--surface2` |
| Content | Mono initials of the process (`CS`, `DZ`, `FH`) in `--text2` |
| Border | 1px `--border` |

Frametrace has no users, so avatars stand for games. They never show photos or logos of a game.

### Status Dot Colors

| State | Lamp |
|-------|------|
| Capture OK | `--success` |
| Capture with warnings | `--warning` |
| Capture failed | `--error` |
| Not analyzed | `--text4` |

---

## 19. BADGE / STATUS DOT

### Specs

| Property | Value |
|----------|-------|
| Height | 20px |
| Padding | 0 8px |
| Font | Plex Mono 500, 11px, uppercase |
| Radius | 2px |
| Line height | 1 |

### Semantic Variants

| Variant | Fill | Text | Label examples |
|---------|------|------|----------------|
| Neutral | `--surface2` | `--text2` | `DXGI`, `VSYNC OFF` |
| Info | `--surface2` | `--text2` | `NEW` (neutral: info is the quiet tone, never yellow) |
| Success | `--success-bg` | `--success` | `OK` |
| Warning | `--warning-bg` | `--warning` | `CHECK` |
| Error | `--error-bg` | `--error` | `FAILED` |

### Status Dot (icon-only)
- An 8x8px square lamp, `--radius-indicator`. Recording lamp `--error`; ready `--success`; idle `--text4`; info `--text3`. A lamp is always followed by a word.

---

## 20. TOOLTIP

### Specs

| Property | Value |
|----------|-------|
| Background | `--text1` |
| Text | `--background`, `--caption` |
| Radius | 2px |
| Padding | 4px 8px |
| Max width | 240px |
| Delay | 400ms in, 0ms out |
| Arrow | none (instrument labels do not point) |

---

## 21. ALERT / BANNER

### Specs

| Property | Value |
|----------|-------|
| Layout | Lamp, one-line message, one action button right-aligned (two when both are real fixes) |
| Background | status `-bg` token; the info variant `--surface1` |
| Border | 1px solid the status foreground at 40% opacity; info `--text3` at 40% |
| Radius | 4px |
| Padding | 12px 16px |
| Text | `--body-sm`, `--text1` |

### Semantic Variants

| Variant | Example |
|---------|---------|
| Info (`--surface1`, `--text3` lamp) | "Frame generation is on: PresentMon counts generated frames." |
| Success | "PresentMon 2.6.0 verified (SHA-256 matches)." |
| Warning | "RAM runs at 4800 MT/s. The kit is rated 6000. EXPO is off." |
| Error | "PresentMon needs trace permission. Restart as administrator or run the one-time setup." |

---

## 22. TOAST / NOTIFICATION

### Specs

| Property | Value |
|----------|-------|
| Use | Only for confirmations that have no other home: "Report copied" |
| Position | Bottom right of the window, 16px inset |
| Background | `--surface1`, level 2 ring |
| Radius | 4px |
| Duration | 2s, fades out 160ms |
| Font | `--body-sm` + lamp |

### Semantic Variants

| Variant | Lamp |
|---------|------|
| Success | `--success` ("Report copied. 2,184 characters.") |
| Warning | `--warning` |
| Error | `--error` |
| Info | `--text3` |

Capture results never use a toast. They open in the main column.

**In the desktop app** there is no floating toast. A copy confirms in a note at the right end of the action row: `--surface1`, a 1px `--border-visible` ring, 12px by 8px of padding; lamp, the sentence in `--body-sm` with its numbers in `mono_sm`, then the count in `mono_xs` `--text3` (`Report copied to the clipboard. 2,184 chars`). It stays 2 s, then it's gone. Its lamp says how it went: a failure is never a green lamp.

---

## 23. PROGRESS BAR

### Specs

| Property | Value |
|----------|-------|
| Height | 4px |
| Track | `--surface2` |
| Fill | `--text1` |
| Ends | Butt caps, radius 0 |
| Labels | Elapsed left, remaining right, Plex Mono `--caption` |

### Semantic Fill Colors

| Context | Fill |
|---------|------|
| Recording (the top bar's 2px line) | `--text1` |
| Download complete | `--success` |
| Download failed | `--error` |
| Bottleneck split | Segments in `--ch2` (GPU), `--ch3` (CPU), `--text4` (waiting) |

---

## 24. SPINNER

### Specs

| Property | Value |
|----------|-------|
| Form | A 16px square with a 2px `--text1` segment sweeping its perimeter (no circular spinners) |
| Speed | 900ms linear |
| Use | Only for indeterminate waits under 2 s (checking PresentMon, reading system info); one size, 16px; never inside a button (a button that waits is disabled, section 8) |

---

## 25. SKELETON

### Specs

| Property | Value |
|----------|-------|
| Use | Not used. Frametrace shows real state or a determinate bar. |
| Substitute | Readouts show `---` in `--text3` mono until a value exists |

### Common Shapes

| Shape | Substitute |
|-------|-----------|
| Readout | `--- FPS` in `--text3` |
| Scope | Empty graticule |
| Table row | Not rendered until data exists |

---

## 26. ACCORDION

### Specs

| Property | Value |
|----------|-------|
| Header height | 40px |
| Header font | `--label` uppercase, `--text2` |
| Chevron | `ti-chevron-right`, rotates 90deg in 100ms |
| Body padding | 0 0 16px 24px |
| Divider | 1px `--border` |

### States

| State | Treatment |
|-------|-----------|
| Collapsed | `--text2` header |
| Expanded | `--text1` header |
| Hover | `--text1` |
| Focus | 1px `--accent` outline |
| Disabled | `--text4` |

Used for the System block and the raw notes in the report view.

---

## 27. READOUT (instrument part)

| Property | Value |
|----------|-------|
| Container | `--surface1`, 1px `--border`, radius 4px, padding 12px 16px |
| Label | `--label` uppercase `--text3`, with an optional 8px channel swatch |
| Value | `--readout` 32px Plex Mono 500, `--text1`, tabular figures |
| Unit | Caption size in Plex Mono (`mono_sm`), `--text3`, 4px after the value |
| Sub-line | `mono_xs` (label size) in `--text3`, 8px under the value, e.g. `P95 10.5 ms` |
| Empty | `---` in `--text3` |
| Groups | On the Summary page the tiles sit under silk-screen group legends, the compare view's groups: `FRAME RATE` over the FPS tiles, `LATENCY` over the ms tiles. A legend is the silk word then a 1px `--border-visible` rule to the group's right edge, 8px above the tiles; 16px between groups, 8px between tiles |

## 28. SCOPE (instrument part)

| Property | Value |
|----------|-------|
| Background | `--screen` in both modes |
| Split screen | Two panes over one time axis, each on its own scale so both read: FPS on top, frame time under it, 16px of screen between them (the FPS pane's `0` and the frame-time pane's top label never touch). The screen is 184px with frame time alone (one 144px pane, 4 divisions of 36px) and 312px split (two 128px panes, 4 divisions of 32px), inside 16px above and 24px below: frame time gives up 16px while the FPS pane shows. The `FPS` chip hides the pane and the screen returns to 184px of frame time |
| Fit | Each pane fits only what's on. The frame-time pane sizes to CH1's band and median when CH1 is on; with CH1 hidden, to GPU and CPU busy (each without its top 1% of moments), so they fill the pane instead of its bottom fifth; with nothing on, it keeps CH1's screen. REF counts by its median |
| Graticule | 1px `--graticule`; 4 major divisions down each pane. Across: 10 on the empty screen; with a trace, one per half time-label step (about 10), so every time label sits on a line. Minor ticks (five per division) on each pane's horizontal centre line |
| FPS pane | Frames per second in each moment (a trace bucket's frames over the time they took, so it averages like the Average readout): one 1.5px line in `--ch1`, because it is CH1's signal as a rate. No band, no bloom: the frame-time trace stays the one with phosphor. Scale from 0, 4 divisions with round labels (`nice_fps_div`: 50, 100, 200, 400 FPS a division, never 175), sized to the run without its top 1% of moments. The top label carries the unit: `800 FPS` |
| Traces | CH1 frame time `--ch1`, CH2 GPU busy `--ch2`, CH3 CPU busy `--ch3`; 1.5px, butt caps. The window can't draw 1.5px: CH1, the FPS line and REF are 2px (3px at 150%), CH2 and CH3 1px (`platforms.tk.strokes`) |
| Phosphor bloom | CH1 only: a 4px blur copy at 35% opacity under the trace. The window has no blur: a line twice the trace's width, CH1 mixed 35% into `--screen` |
| CH1 band | CH1's spread behind its median: `--ch1` mixed 18% into `--screen` |
| Hitch marker | Every hitch: a 1px `--hitch` line mixed 70% into `--screen`, dashed 3 on 3 off, down the whole screen (both panes, so a dip in FPS lines up with its spike) while there are 20 or fewer; above that a 6px `--hitch` tick on the screen's top edge instead (a rug), so a hitchy run reads as an orange strip, not hatching over the trace. `--hitch` is amber.500 in both modes: the screen stays dark |
| Hitch tick | Frame-time pane only. The worst 20 hitches (`instruments.HITCH_TICKS`): a 1px tick from the median at its moment up to its value, CH1 mixed 50% into `--screen`; the worst one full CH1 with a `mono_xs` label in `--hitch` on a `--screen` plate 4px wider each side: `14.8 ms @ 61.4 s`. A hitch above the pane's top ends in a 6px caret on its top edge |
| Minor ticks | `--screen-text` mixed 45% into `--screen`, 2px above and 3px below each pane's centre line |
| Messages | A centred `mono_sm` line in `--screen-text` on a `--screen` plate with 8px by 4px of padding: `NO CAPTURES YET`, `READING FRAMES`, `NO TRACE FOR THIS CAPTURE` |
| Layers | bottom to top: hitch markers, FPS pane (REF, then the FPS line), CH1 band, CH3, CH2, REF, CH1 bloom and median, hitch ticks (the busy channels sit above the band so they never hide under it) |
| Legend | Chips in the panel head, left to right `FPS`, `CH1 FRAME`, `CH2 GPU`, `CH3 CPU`, each with an 8px swatch (FPS takes CH1's yellow: same signal). Title `FPS AND FRAME TIME`, or `FRAME TIME` with the FPS pane hidden |
| Axis | Each pane's values on its left, `mono_xs` (label size) in `--screen-text` (mode-fixed: the screen is dark in light mode too); the left margin grows to the widest label (`1600 FPS`), never below 46px. Time values once, under the bottom pane |
| Scale | `mono_xs` beside the panel legend: `200 FPS/div · 1 ms/div · 10 s/div · 99.0 s` (no FPS part with the pane hidden). The channel chips have the header's space first. When the head is too narrow, in this order: the scale steps aside (a clipped scale reads wrong), then the title drops its suffix (`· NEWEST RUN THAT COUNTS`), then the chips move to a line of their own under the title. Compare's head follows the same order |
| Radius | 4px |

## 29. LAMP (instrument part)

| Property | Value |
|----------|-------|
| Size | 8x8px |
| Radius | `--radius-indicator`, 1px |
| Colors | `--success` ok, `--warning` warn, `--error` error or recording, `--text4` idle, `--text3` info |
| Pairing | Always followed by a word in `--label` style or a sentence in `--body-sm` |

## 30. SPLIT BAR (instrument part)

| Property | Value |
|----------|-------|
| Height | 8px |
| Segments | GPU-limited `--ch2`, CPU-limited `--ch3`, waiting `--text4`; each followed by a 1px gap in the panel's own ground (a cut, not a notch) |
| Ends | Butt, radius 0 |
| Legend | Below: swatch, label, mono percentage, then the median time behind the share in mono `--text3`: `GPU 99% busy 1.92 ms`, `CPU 1% busy 1.00 ms`, `Waiting 0% in Present 0.10 ms`; 24px between items, or one item a line when the row doesn't fit the panel. Without GPU busy data, on the Summary: an empty `--surface2` bar, silk `NO GPU BUSY DATA` in `--text3` and the CPU's busy time if known; in Compare: no bar, `no GPU busy data` in `mono_xs` `--text3` |
| Colour | The one coloured mass on a page besides the trace and the primary button: the squint test's named exception (`SKILL.md` 2.1), because the share is the verdict's evidence |
| Place | Inside the verdict panel, full width under the sentence it proves |

## 31. REFERENCE TRACE (instrument part)

| Property | Value |
|----------|-------|
| Use | Compare view: capture A as the stored reference (REF A) under capture B, in both panes: A's FPS line under B's, A's frame-time median under B's. A and B share each pane's scale |
| Color | `--ref` `#A8A59D`, both modes (it sits on the dark screen) |
| Line | 1.5px median, butt caps, no band, no bloom |
| Legend | A plain key, not chips: an 8px swatch and a `mono_xs` `--text2` label each, `REF A` (neutral) then `CH1 B` (yellow), 16px apart, no chip ground and no ring, because nothing there toggles (CH2 and CH3 are off in Compare) |
| Time axis | Each capture on its own seconds; the axis spans the longer one |

## 32. DELTA ROW (instrument part)

| Column | Treatment |
|--------|-----------|
| Metric | `--body-sm`, `--text2` |
| A | Plex Mono, `--text3` (the older run), right-aligned |
| B | Plex Mono, `--text1`, right-aligned |
| Bar | A 10px canvas: an 8px track (`--surface2` mixed 60% into the row's ground, 1px in from top and bottom) and a 1px `--text4` centre line the full 10px. Fill grows right for better and left for worse, full width at 25%. It stretches with the panel (the metric column at least 150px); when the panel narrows the bar gives way first, down to 48px, then the A column goes: the status word is never cut |
| Bar fill | status color mixed 55% into `--surface1`: better `--success`, worse `--warning`, same and changed `--text4` |
| Change | Plex Mono: `+4.2%`, or `+0.12 pp` for shares |
| Status | Lamp + word: `BETTER`, `WORSE`, `SAME` (inside run-to-run noise), `CHANGED` (no better direction, e.g. GPU busy), `N/A` |

Rows sit in groups with a silk-screen group label in `--text3`: FRAME RATE, FRAME TIMES, LOAD PER FRAME, LATENCY. The column heads (A, B, CHANGE) are silk `--text3` too.

## 33. COMPARE VIEW (pattern)

Read top to bottom like the summary view:

1. **Capture chips.** `A` (neutral swatch, the older capture) and `B` (yellow swatch), each with its title (the user's label, else the game), time, length and average FPS in mono. The value keeps its place: a long title wraps beside it and the time line ends in an ellipsis before `avg FPS`, never under it.
2. **Verdict, led by the goal.** Headline: "B is better for higher 1% lows.", "B is worse for a higher average FPS." or "No clear change for less stutter." Then one row per deciding metric of the goal (lamp + word + metric + mono change and values), then side effects: other key metrics that moved beyond noise. Notes below in `--text3`, each with an info lamp: settings unchanged but results moved, the limit moved, different lengths. Two notes say A and B aren't one scene (different games, different benchmarks) and take a warning lamp; with sharing on they end "Not shared as a comparison."
3. **In-game settings changed.** One row per changed config key: info lamp, key in Plex Mono `--text2`, A value `--text3`, arrow `--text4` (a separator between the two values), B value `--text1`. Or one lamp and a sentence: ok "No change in the game's settings file." / info "Not read for this game: tell the AI what you changed."
4. **Scope.** REF A under CH1 B, hitch markers of B only.
5. **Deltas.** Delta rows by group.
6. **Bottleneck.** Two split bars, A then B, each labelled and with percentages.
7. **System changes.** One row per difference (`RAM speed  5600 MT/s  6000 MT/s`) with an info lamp, or one ok lamp and "No system differences."

**Against a baseline.** One selected row that is bound to a baseline (section 48) compares on its own, with no second Ctrl+click: A is the baseline, whatever the times, and its chip says `A · BASELINE`; the tab hint says `COMPARE: AGAINST ITS BASELINE`. The settings card then lists every setting changed from the baseline.

Run-to-run noise bands (measured on CS2): average and median 1%, lows and P99 3%, 0.1% low and worst second 5%, max frame time 15%, hitch time 0.2 pp, latency 3% (median) and 5% (P95), seconds at a target 3 pp.


## 34. NUMBERS IN PROSE

| Property | Value |
|----------|-------|
| Where | Verdict sentence, check rows, compare notes, alert banners |
| Words | Plex Sans, the line's own size and color |
| Numbers | Plex Mono, `--text1`, unit included: `2.16 ms`, `93%`, `6000 MT/s`, `~200`. One step below the words, because Plex Mono runs wider: `body_sm` words with `mono_sm` numbers, `caption` with `mono_xs`. A verdict headline is the exception: its numbers are `readout` beside `heading` words, one step above, so the figure the claim rests on reads as an instrument value |
| Hotkeys | Keys and chords are Plex Mono like numbers: `F10`, `Ctrl+G`, `Esc`, `Del`; in silk hints too (`3 SELECTED · CTRL+G GROUP`: the count and keys in `mono_xs`) |
| Not numbers | Digits inside names stay in the sans: `7800X3D`, `DDR5`, `P95`, `SHA-256`, `F1 25` (an F-key followed by a number is a name, not a key) |
| Wrapping | A no-break space between number and unit, so `2.16 ms` never splits across lines |

## 35. SCROLLBAR

| Property | Value |
|----------|-------|
| Width | 6px, no arrows, no trough |
| Thumb | `--surface3`; `--text4` on hover or while dragging; square ends; min 24px |
| Gutter | Always reserved (8px gap + 6px), so a page's right edge does not move when it starts to scroll |
| Hidden | When everything fits, nothing is drawn |

## 36. SELECT CHEVRON

The select trigger's arrow is a `ti-chevron-down` drawn inside the field (`--text3`, `--text1` on hover), with no button, divider or border of its own. In Tk it is an image element in the combobox layout.

## 37. GOAL SELECT (action row)

The goal doesn't change a capture: it only shapes what the AI is asked. So it sits where that text is copied, not in the rail.

| Property | Value |
|----------|-------|
| Place | The main column's action row, left of the Copy button: silk `GOAL`, the select, then a 1px `--border` rule 16px either side before Copy report / Copy comparison / Copy profile |
| Goal | Read-only select (section 36 chevron), `--body-sm`: Higher average FPS, Higher 1% lows, Lower latency, Less stutter, Hit a target FPS |
| Target | Right after the select, only for "Hit a target FPS": a 6-character mono field (`mono_sm`) with the unit `FPS` in `--text3` after it; placeholder `Hz` in `--text3` mono (empty: the display's refresh rate) |
| Effect | The report, the comparison and the profile (their text and the Compare verdict), and the list's metric column and changes against the base. The Summary verdict doesn't mention it: it says what limits the frame rate and which kind of setting moves it. Saved with the next capture |

## 38. CAPTURE LIST (rail pattern): a feed of setups

One row is one run, or one **bundle**: runs the user put together by dragging one onto another (result.json `user.bundle`). Nothing bundles on its own: two runs in a row with the same settings can still be different scenes, so the user decides. A bundle's numbers are its runs combined, and it opens like a folder to show its runs as a tree. Rows the user binds to a **baseline** (section 48) sit inside its layer. Logic: `frametrace/feed.py`.

| Part | Treatment |
|------|-----------|
| Rail order | RECORDING (a silk section title with a chevron: it folds the set-once controls, hotkey, length, game, beep, sharing, and shows a mono summary `F10 · 30 s · auto` when folded; it unfolds on its own when the hotkey needs attention, `settings.json` `capture_open`; the Benchmark field, section 47, stays open under the title), then the list, then the status lamps. No goal (section 37) and no spec plate (the System tab has it). The list gets the height |
| Rail width | A fifth of the screen (in 100% pixels), 320 to 440, so long run names get room on a big monitor. The rail's right edge is an 8px grip around the 1px `--border` rule (cursor: horizontal resize): drag it between 280 and 640 px (at most half the window), double-click for the default. Remembered in `settings.json` `rail_width`; names re-fit when the drag ends |
| List header | Silk `CAPTURES` + run count in `mono_xs` `--text3`; right: the column heads in silk `--text3`, the goal's metric with its unit (`AVERAGE FPS`, `1% LOW FPS`, `LATENCY MS`, `HITCHES %`) ending where the value column ends, and `VS BASE` over the change column. While a row is dragged, the heads give way to what the drop will do (mono `--text1`) |
| Shelf | A 1px `--border` rule above every heading but the first (12px above it, 4px below), inset 8px both sides: the top level reads at a glance in a long list |
| Heading | The list's strongest line: 10px chevron (1.5px stroke, 2px in the window, square caps, `--text3`; right when folded, down when open), click folds. The game or group name in Plex Sans Medium at body-sm (`group`), `--text1`, cut with an ellipsis; click opens the profile (section 46), and while it's shown the heading takes the selected treatment (`--surface2`, 2px `--accent` edge). Right: the row count in `mono_xs` `--text3` in the change column and the list's unit in the value column, or the heading's own metric in silk `--text3` when it differs from the list's column head (a game without Reflex markers under a latency goal); a group the user made also says silk `GROUP` in `--text3` before it. On `--surface2` (profile shown) those `--text3` parts read `--text2`. 4px above (after the shelf rule), 2px below |
| Headings | One per game (captures that only know their exe join the game's heading when another capture of the same exe has the name), or per group the user made (right-click › Move to group) |
| Order | Headings by their newest run; rows newest first, a bundle at its oldest run (so it doesn't jump when a run is added) |
| Tree | Four layers, one 16px step each, like a layers panel: heading (game or group) / baseline / run or bundle / a bundle's runs. A heading at the left edge; its rows and baseline layers one step in; a baseline's rows one more step in, inside its well; an open bundle's runs one step under their bundle. A row's gutter carries a 1px guide under the chevron of each level above it (the heading's and a bundle's in `--border-visible`, a baseline's in `--ref-line`), unbroken from row to row; a baseline's row and a bundle's run add a tick from the guide above them, and the last one's guide stops at its tick (under it, that level's guide is gone, as in any tree). A bundle's chevron sits at its own step, under the name of the level above; a single run leaves that slot empty, so names at one level line up |
| Row | A 28px row, the name centred in it; a name that wraps adds one line height a line. Gutter (8px + 16px per level + a chevron's 10px and 8px), name, `×N`, value, change. The chevron, tick, `×N` and both number columns line up with the name's first line. Selected: `--surface2` plus the 2px `--accent` left edge; A / B in mono when two rows are compared; no selection while a profile is shown. A dragged row's landing spot gets a 1px `--text1` ring laid over the row's edges (no layout shift, guides unbroken) |
| Bundle's runs | Click a bundle's chevron (or its slot) to open it, remembered in `settings.json` `open_bundles`. Its runs follow, newest first, names and values in `--text3` (`--text2` while the row is hovered or selected). A run's change column: its difference from the bundle's number in `--text3` (`0.0%`, `-1.2%`), no lamp; or warning lamp + `out` in `--text2` when it's left out of the bundle's numbers |
| Drag | Press and move 6px to drag a row (a click still selects). Drop on a run or bundle of the same game: bundle them (a bundle moves whole; the target bundle opens and is selected; the runs join the target's baseline layer if it's in one). Drop on a baseline's header: bind it to that baseline (section 48). Drop on its own heading: straight under the heading, out of its bundle and its baseline. Drop on a group's heading: move it there (a run leaves its bundle, a bound row its baseline; a baseline moves with its rows). Drop on its game's heading from a group: back under its game. The target shows a 1px `--text1` ring laid over its edges (a row, a heading or a baseline header); the CAPTURES header says what the drop does (`Bundle with Baseline`, `Measure against Baseline`, `Move to Map`, `Take out of the baseline`) in `--text1` mono, or `Drop on a run, a bundle or a heading` |
| Name | Three tones: a name that says what the row is (`--text1`), a time (`--text2`), a run inside a bundle (`--text3`). The user's label (Plex Sans `body_sm`), else what changed from the setup before in Plex Mono (a bundle made without a label is saved with its one change as its label, which still reads as a change in Mono while it matches; `feed.auto_label`): `shadow_quality 2 → 1` (a key namespace three or more keys share is dropped: `videocfg_`, `sg.`), `+N more` for more changes (keys today's reader no longer reads, like CS2's `cpu_level`, are not changes; a key only the newer run has is: `fps_max - → 200`), `RAM speed 4800 → 5600 MT/s` for a system change, else the capture time (`26 Nov 22:11`). A long name wraps instead of being cut: up to three lines for the user's own names (benchmark names often carry the settings), two for the rest. A change wraps only between its key and its values (`msaa_samples` / `4 → 2`). Only when that isn't enough is it shortened: a change drops its old value (`shadow_quality → 1`), then `+2 more` becomes `+2`, then the last line ends with an ellipsis. The header always shows the full name |
| ×N | `mono_xs` `--text3` right after the name, only for bundles; `×2/3` when a run was left out. Always quiet: a left-out run shows in the tree and the Runs panel, runs that differ in the Runs panel |
| Value | The goal's first deciding metric, runs combined, mono `--text1`, right-aligned in a fixed column measured for `0,000.0` (values print with a thousands separator: `1,021.8`). Its unit is in the column head (`AVERAGE FPS`) and on each heading's line, `mono_xs` `--text3`, ending where the values end (`FPS`, `%`), so a number in the list never stands without its unit |
| Change | Fixed column: lamp + `mono_xs` change against the row's base. The lamp carries the status (success better, warning worse, idle `SAME` inside run-to-run noise); the number stays `--text2` (`--text3` for `SAME`), never coloured, silk `BASE` on a base that other rows are measured against, `n/a` in `--text3`, empty when nothing is measured against it |
| On `--surface2` | While a row is hovered or selected, its `--text3` parts (a bundle's runs, `×N`, `SAME`, `BASE`, `n/a`, a missing value) read `--text2`: `--text3` falls under 4.5:1 on `--surface2` |
| Base | Each row's base is the oldest setup it can be compared with (same benchmark tag, same display, lengths within 25%), unless the user pinned one; a pin replaces the base of its own kind of run. So benchmark runs and long live-match runs each get a base |
| Row menu | Open folder, Copy report / Rename…, Set as base (not inside a baseline layer), Use as my settings (or Stop using…) / Make baseline, Measure against ▸ (the heading's baselines, a ✓ on the row's own, No baseline), or Release the baseline on a baseline / Bundle with <the other selected row> (same game), Unbundle (bundles), Move to group ▸ / Compare with selected / Delete (N runs)… — rename, group and delete act on every run of the row (and of both rows when two are selected). Benchmark ▸ (section 47) sits under Move to group. A run inside a bundle: Open folder, Copy this run's report, Benchmark ▸ / Take out of the bundle, Delete this run…; Rename names its bundle |
| Group menu | Open game profile / Rename group…, Ungroup (user groups) or Move all to a group… (games) / Delete all N captures… |
| Multiple selection | Ctrl+click adds a row (a run, a bundle or a bundled run) to the selection, Ctrl+click on a selected row takes it out; a plain click selects one row again. Two rows compare (A / B); three or more show the row clicked last in the main column, and only that row keeps the 2px `--accent` edge (the others: `--surface2` with a 2px `--border-visible` edge, so a long selection doesn't put a stack of yellow on screen); tab hint `N SELECTED · CTRL+G GROUP · DEL · ESC` (the count and keys in `mono_xs`). Right-click one of them: `N selected · M runs` (a title entry in `--text2` that does nothing), Bundle the selected (one game), Take out of their bundles / Benchmark ▸ / Measure against ▸ / Move to group ▸ (New group… Ctrl+G, Back under their games) / Delete M runs… Dragging a selected row carries them all: onto a run or bundle of the same game bundles them, onto a group's heading moves them, onto their game's heading takes them out of their group |
| Keys | F2 renames the selected row; Delete asks to delete every selected row's runs; Ctrl+G puts them in a new or existing group; Esc drops a multiple selection to the last row clicked; ↑ ↓ follow the rows as shown (folded headings skipped) |

## 39. TEXT DIALOG

The one modal in the app: a single text question (rename a capture, name a group, add a map to an extension's list). Section 7's modal, adapted to Tk.

| Property | Value |
|----------|-------|
| Window | Native title bar in the housing's colours (as the main window), `--background`, not resizable, centred over the main window a third of the way down |
| Width | The modal's 440px: the prompt wraps at 392px between 24px sides |
| Padding | 16px top, 24px sides, 16px bottom |
| Title | `--subheading`, `--text1`; counts in it Plex Mono (`Rename (3 runs)`) |
| Prompt | `--body-sm`, `--text2`, numbers in Plex Mono, 8px above / 16px below |
| Field | Input (section 3) in `--body-sm`; a select with the user's groups when naming a group |
| Actions | Right-aligned, 16px above: Cancel (ghost), Save (primary, last; `Add` when it adds to a list, section 52). Enter saves, Esc cancels |

## 40. CONFIRM BANNER

A question that would be destructive gets the alert banner (section 21) instead of a modal, so it never covers the capture it is about.

| Property | Value |
|----------|-------|
| Variant | Warning (`--warning-bg`, lamp `--warning`) |
| Text | What goes, named and timed, then where: "Delete DayZ from 26 Nov 21:40? The folder goes to the Recycle Bin." |
| Actions | Two secondary buttons, right-aligned: Delete, Cancel (the one place the banner has two actions) |
| Priority | Above setup and error banners until answered |

## 41. GAME TAB

Same layout as the System tab: bordered `--surface1` sections of key/value rows with 1px `--border` rules between rows.

| Section | Rows |
|---------|------|
| CAPTURED GAME | Game, Store (Steam app and build), Executable, Version, Engine, Graphics API; silk keys, mono values, unknown values in `--text3` (a reader reads them) |
| IN-GAME SETTINGS | Read from, Source (silk keys), then one row per setting with the **config key in Plex Mono `--text2`** (config names are data, not labels) and the value in mono `--text1`. Without a reader: one prose row in `--body-sm` saying the report will ask the AI to get them |


## 42. SHARING (consent banner, rail toggle, foot row)

Opt-in sharing with the Frametrace dataset (docs/data.md) reuses existing parts; nothing new is drawn.

| Part | Value |
|------|-------|
| Consent banner | The alert banner (section 21), **info** variant (`--surface1`, lamp `--text3`): it's a question, not a problem. Text says what is sent and what never is, in that order, then that it can be turned off. Three secondary buttons, right-aligned: Share, Don't share, What's sent (opens PRIVACY.md). Lowest priority: setup issues, errors and confirmations go first. Asked once; never again after "Don't share" |
| Rail toggle | A checkbox (section 10) under "Beep on start and stop": "Share captures with the dataset". Hidden when the build has no sharing endpoint |
| Foot row | A third status row under PresentMon and Trace access: lamp + "Sharing" + mono value `off` / `sending` / `12 shared` / `retries later` (`--warning` lamp) |
| Contributor ID | Under the Sharing row, with sharing on or off: no lamp (an ID isn't a state), "Contributor ID" in `caption` `--text2` lined up with the status names, the 16-character ID in `mono_xs` `--text3` at the right like their values. It's a link: hover `--text1`, keyboard focus rings the row in `--accent`. A click copies the ID and opens its page in the dataset, or with nothing shared under it the contributor list, and says so in the action row's note (info lamp: "Nothing is shared under this ID. ID copied."). Never the install ID: that one deletes the data |
| Delete | A small **ghost** button under the status rows, "Delete my shared data", only once something was shared. It asks in the confirm banner (section 40), and deleting also turns sharing off |
| Thanks | The toast (section 22), "Sharing is on. Thank you!" |

## 43. CHANGES SUGGESTED BY (Compare)

The last row of the "In-game settings changed" card, after a 1px `--border` rule: label "Changes suggested by" in `--text2`, then a read-only select (sections 13 and 36) with `—`, Claude, ChatGPT, Gemini, Another AI, A guide or video, My own idea. The choice is saved with capture B (`user.advice`). Shown when settings changed or weren't read; not when nothing changed.

## 44. ANSWER BLOCK (the AI's reply, plain text)

The AI's answer to a report or comparison is the one Frametrace surface drawn outside the app, in whatever chat the user pastes into. It can't carry colour or fonts, so it carries the language: one code-fenced text block (the chat's mono font stands in for Plex Mono), read at a glance between runs. Source of truth: the "Answer format" in `skills/frametrace/SKILL.md`; the report and comparison prompts carry the same templates (`report.REPORT_ANSWER`, `report.COMPARE_ANSWER`, kept equal by a test).

| Part | Value |
|------|-------|
| Width | Every line under 56 characters, so it fits a phone without wrapping |
| Header | `FRAMETRACE · <GAME> · <GOAL>` in capitals, then the run (label or time) and the limit: the verdict line, claim then number |
| Labels | Silk-screen words in capitals at the left edge: `NOW`, `CHANGED`, `FIX`, `KEEP` / `UNDO`, `NEXT`, `NOTE`, `vs BASE` |
| Delta rows | The delta row (section 32) in text: lamp, status word, metric, A → B with unit, change. `■` (U+25A0) for BETTER, WORSE; `□` (U+25A1) for SAME, the idle lamp. The status comes from the comparison, never recomputed. At most four rows |
| vs BASE | One row, no lamp: B against the first run in the chat, so drift across a series shows |
| Numbers | Always with a unit (`FPS`, `ms`, `%`, `pp`); expected effects as ranges with a source (`measured`, `community (N people)`, `guide`, `engine`) |
| Footer | `One change per run. Same scene, same length, then paste the comparison.` |
| Voice | Bench engineer (the Voice line in `../SKILL.md`): no hype, no emoji, no prose around the block unless the user asks why |

## 45. RUNS (Summary, bundles only)

Under the readouts, when the selected row is a bundle: which runs count and each one's numbers, so the combined numbers can be trusted. A run selected inside a bundle shows its own Summary, with `Run i of N` leading the header's subtitle.

| Part | Value |
|------|-------|
| Panel | `--surface1`, 1px `--border`; silk `RUNS`, right: mono `mean of N` (`· M left out`) in `--text3`. Between the readouts and the scope (it explains the numbers above it) |
| Columns | A table across the panel: silk heads in `--text3` (STARTED, LENGTH, AVERAGE, 1% LOW, HITCHES), a 1px `--border` rule under them; values in mono, STARTED left, numbers right in columns that share the width; newest first |
| Status | The last column: lamp + silk word, `COUNTS` (success lamp, `--text3`) or `LEFT OUT` (warning lamp, `--text2`; that run's numbers in `--text3`) |
| Left out | With three or more runs, a run whose goal metric is further from the median than the run-to-run noise band (section 32) is left out, unless most runs disagree. With two that disagree nothing is left out: a warning lamp and a `--text1` sentence ask for another run, or to take one out |
| Not the same | When a bundle's runs differ in settings, system, game or length, a warning lamp and a `--text1` sentence name up to three differences (`msaa_samples 4 → 2, Length 12 s → 40 s`) |
| Combined | Means of the runs that count; max frame time is the longest; per-second FPS is pooled (so seconds at target is over all of them). The scope shows the newest run that counts (`FRAME TIME · NEWEST RUN THAT COUNTS`); the header subtitle says `N runs combined` |
| Menu | Right-click a run: Open folder, Copy this run's report / Take out of the bundle, Delete this run… Double-click opens its folder |

## 46. GAME PROFILE (main column)

Click a heading (or right-click › Open game profile): what the tests of that game add up to, for the goal picked in the action row (section 37). No tabs; the Copy button becomes Copy profile, a text block for the AI (`feed.profile_text`).

| Part | Value |
|------|-------|
| Header | Initials tile, the game's name, mono subtitle `Game profile · N setups · N runs · <goal>` |
| Best panel | Silk `BEST MEASURED` (or `YOUR SETTINGS` when the user picked one with Use as my settings), mono run count right; the setup's name (mono for a change, `subheading` for a label); the metric as silk + readout number + unit (`mono_sm`), then lamp + change `vs the base` in mono `--text1`; one sentence in `--text2`: why this one, and that visual cost isn't measured |
| Best | The user's choice, else the setup that beats the base by the most for the goal, among rows measured against the newest row's base (the kind of run being tuned now), else the base |
| Changes from the base | Section box (mono keys): every in-game setting the best setup differs in, `base → best`; right note: the base's name |
| Changes tested | Lamp + name + change (mono `--text2`; the lamp carries the status) + `×a → ×b` runs, one row per change from a setup to the next that can be compared; newest first. Empty: an invitation to change one setting per run |
| Settings | Section box of the best setup's in-game settings, every key in mono, `N read` right |
| Notes | Captions in `--text3`: runs left out, setups of another kind of run with their own base |

## 47. BENCHMARK TAG (rail, row menu)

The scene a run benchmarked ("Mirage Benchmark", "Anubis DM"), in the user's words, saved as result.json `user.benchmark`. Runs of one benchmark are one kind of run: they share a base, and a row is named after the change from the run of the same benchmark before it. The first run of a benchmark is named after the tag.

| Part | Value |
|------|-------|
| Field | The first row under RECORDING's title, 8px below it, and the one that stays when RECORDING folds (it changes with the scene; the other recording settings are set once): key `Benchmark` in `--text2` in the rail's key column (sentence-case `--body-sm`, like Hotkey, Length and Game: principle 4's one exception), then an editable select (section 3) in `--body-sm`, hint `e.g. Mirage Benchmark` in `--text3` in the same Plex Sans (a field's hint takes the field's font: mono for keys and numbers, Sans for the user's words). Its list: every tag a capture has, newest used first. Enter, picking, or leaving the field saves it (`settings.json` `benchmark`); a tag that matches an existing one apart from case takes that one's spelling. Empty: no tag |
| Status line | When a tag is set: `Press F10 in game to start a 30 s capture of <tag>`, the tag in `--text1` |
| Row name | The first run of a tag: the tag in Plex Sans `body_sm`, `--text1` (like a label). Header subtitle of a selected run: `<tag> · …` unless the title is the tag |
| Row menu | Benchmark ▸ every tag (a ✓ on the tag all the row's runs share), New benchmark… (text dialog with the tags as choices), No benchmark |
| Report | `Benchmark: <tag>` under `Goal:`; a comparison says `Benchmark: <tag>`, or `Benchmark: A <tag> · B <tag>` plus a note when they differ |


## 48. BASELINE LAYER (rail)

The reference for a tuning session: a run or bundle the user made the baseline (right-click › Make baseline), and the rows bound to it (dropped on its header, or right-click › Measure against ▸). Saved as result.json `user.baseline` on the baseline's runs and every bound run: the folder name of one of the baseline's runs, as a bundle's id is. Bound rows are named after what changed from the baseline and measured against it; rows outside a baseline keep the rules of section 38. Logic: `feed.bind_layers()`.

| Part | Value |
|------|-------|
| Well | A recessed `--surface1` area from under the heading's name (the heading's guide stays outside it, on `--background`) to the rail's right edge, holding the header and the layer's rows; 4px of well under the last row, 4px of housing above the header and below the well |
| Header | 28px: chevron at the layer's step (folds it, `settings.json` `collapsed_baselines`; layers start open), 8px `--ref` swatch, silk `BASELINE` in `--text3`, the baseline's name in `--text2` (Plex Sans for the user's words, mono for a change), right: the number of bound rows in `mono_xs` `--text3`. Hover `--surface2`, and with it `BASELINE` and the count read `--text2`. Click opens the baseline's page (section 50): while it's shown the header is `--surface2` with the 2px `--accent` edge, like a heading whose profile is shown. Right-click: Open the baseline's page, Show the baseline run, Rename the baseline… / Measure the rest of <heading> against it (N): every row of the heading of the baseline's game that no baseline holds, for a group that is one session / Release the baseline (its rows stay under the heading) |
| Guide | 1px `--ref-line` from under the header's chevron, a tick to each row, ending at the last row's tick |
| Rows | The bound rows newest first, then the baseline last with silk `BASE`, like a layers panel's base layer. A bundle opens inside the well as usual |
| Order | The layer sits where its newest row is, so binding a new run brings the session to the top; a newer run not bound yet stays above it |
| Drop | On the header: `Measure against <baseline>` (a run picked out of a bundle leaves the bundle; one of the layer's own bundles' runs only leaves its bundle). A baseline that has rows doesn't drop on rows: it moves with its rows |
| Compare | One bound row compares against its baseline on its own (section 33) |
| Color | Tone and the REF neutral only: the baseline is the session's stored reference, as REF A is on the scope. Cyan, magenta and yellow stay signals |

## 49. SUMMARY PAGE (main column)

One reading column, top to bottom, every value next to what it explains. 16px between sections.

1. **Verdict.** Panel: headline (the one heading-size element), one sentence, then the split bar (section 30) full width as its evidence, each share with its median time.
2. **Readouts.** Under `FRAME RATE` and `LATENCY` legends (section 27): FPS tiles first, then ms tiles.
3. **Runs.** For a bundle (section 45).
4. **Scope.** Panel: header (`FPS AND FRAME TIME`, or `FRAME TIME` with the FPS pane hidden; scale; channel chips), the screen, then a line of what it marks: silk `HITCHES` + mono count + `worst 11.2 ms` in `--text3`, 24px, silk `NOT DISPLAYED` + mono share.
5. **Checks.** Full width: what to look at first (warning lamps, `--text1`), a 1px `--border` rule, then the rest (info and ok lamps, `--text2`), closer together. No rules between rows of one kind.

There is no Details panel: GPU and CPU busy and the time blocked in Present sit with the split bar, hitches and frames not displayed under the scope.

## 50. BASELINE PAGE (main column)

What a baseline's header opens: the session at a glance, every row bound to the baseline measured against it. No tabs, one page, like a game's profile (section 46). Logic: `feed.layer_summary()`, `layer_verdict()`, `layer_text()`.

| Part | Value |
|------|-------|
| Header | The game's avatar, the baseline's name, sub-line `Baseline · <benchmark> · N changes · M runs · 26 Nov 22:30 – 22:50 · <goal>` |
| Verdict | Panel: headline counting the rows that beat the baseline for the goal (`2 of 7 changes beat the baseline.`, `No change beats the baseline yet.`, `Nothing is measured against it yet.`), one sentence naming the best (or closest) row and its change, then the rest by status (`5 worse, 1 inside run-to-run noise`). Under it the reference: REF swatch, silk `BASELINE`, each column's metric as silk `--text3` + mono value + unit, right: its runs |
| Ranking | Panel, silk `AGAINST THE BASELINE`, right: `by average · best first` in mono `--text3`. Columns (silk heads in `--text3`, and the row's keys in `--text3` in the two-line layout): SETUP (flexible), RUNS, AVERAGE, 1% LOW and the goal's own metric when it is another (`HITCHES`, `LATENCY`, `AT TARGET`), then `VS BASELINE`: the diverging delta bar (section 32: full width at 25%, or 1 pp for points), a third of the spare width at 64-320px (see Widths), the change in mono (`--text1` for better or worse, `--text3` otherwise), lamp + silk word (BETTER, WORSE, SAME, N/A) |
| Rows | The baseline first in `--text2` with a REF swatch and silk `BASE`, a 1px `--border` rule, then the bound rows by how much they help the goal, best first; rows on another benchmark, display or length last with `n/a`. Under a row's name, everything it changed from the baseline in mono `--text3` (when the name shows only the first change, or is the user's own words), or `same settings as the baseline`. Names and changes wrap, never clip. Hover `--surface2`, which lifts the row's `--text3` parts to `--text2`; a click opens the row (its Summary, and Compare against the baseline) |
| Copy | `Copy baseline`: the page as text for an AI, a table of every row with its numbers, change and what it changed from the baseline |
| Widths | One grid holds the header and every row, so each column sits at the same x down the page whatever a name holds. From 720px of page (84px more for each metric column past two) the table is one line a row: the number columns are fixed, and SETUP and the bar share the rest, the bar a third of it at 64-320px (a ±25% scale needs no more), SETUP the remainder; names and changes wrap to SETUP's width. Narrower, each row is two lines: the name, then the row's values as silk + mono pairs (`RUNS 2  AVERAGE 481.9  1% LOW 361`) with the change and lamp in fixed columns on the right; the column header goes |

## 51. SYSTEM TWEAKS PAGE (main column)

What the top bar's System tweaks button opens: every Windows setting Frametrace can switch, measure and put back (`frametrace/tweaks.py`), and the test queue that benchmarks them one at a time (`frametrace/testqueue.py`). No tabs, one page, like a game's profile (section 46); a click on a row in the rail leaves it.

| Part | Value |
|------|-------|
| Header | Initials `ST`, `System tweaks`, sub-line `22 Windows settings · 1 changed by Frametrace` (`Reading this PC's settings…` until the states are read on a worker) |
| Presets | Panel, silk `PRESETS`, only when `tweaks.PRESETS` has any. A row per preset: its name in body-sm `--text1`, `on` or `partly on` in mono `--text3`; right: its goal as a silk tag (none for a preset for every goal), `Apply` (small secondary; disabled when every tweak is on) and `Restore` (small ghost, when Frametrace switched any of its tweaks). Under it its tweaks' names in `--text2`, then what was measured in `--text3`. Rows split by 1px `--border` rules |
| Test queue, idle | Melvin's: shown only with `"test_queue": true` in settings.json, or while a queue runs. Panel, silk `TEST QUEUE`. First row: silk `TEST WITH` + segmented `Quick test / Benchmark` (the paragraph above it says how that mode works; `BENCHMARK` and the tag show only for Benchmark). One paragraph on how it works in `--text2`; a row: silk `RUNS EACH` + segmented `2 / 3 / 5`, silk `BENCHMARK` + the rail's tag in `--text1` (or `set one in the rail` in `--text3`), right: `N ticked` in mono `--text3` and `Start queue` (secondary; disabled until a tweak is ticked and a benchmark is set); under it ghost `Tick all` and `Clear` (small). Not administrator: a `--text3` line saying Windows asks at each switch, with a small ghost `Run as administrator` |
| Test queue, running | The same panel; right of the silk: `run 7 of 15` in mono `--text3`. A lamp and one sentence in `--text1`: what to do now (`Record run 2 of 3 for Global timer requests off → on: press F10 in Mirage Benchmark.`; `Restart Windows to finish switching …`; `Switching …`). Under it, in `--text3`, why the last run didn't count. Then every step: lamp (done `--success`, now `--text3`, to come `--text4`), its label (`--text1` for the step now, `--text2` otherwise), runs `2/3` in mono `--text3`; tweaks that can't be tested in `--text3`. Buttons: `Restart now` (secondary, when Windows has to restart: Frametrace reopens itself afterwards) or `Retry` (after a failed switch), then ghost `Stop queue`. Done: `Open results` (the baseline page, section 50) and ghost `Close` |
| Quick test, done | Instead of the step list: a row per tested tweak: a lamp (`--success` when everything that moved got better, `--error` when everything got worse, `--warning` for mixed, `--text4` for no clear change), its label in `--text1`, then what moved in `--text2` with numbers in mono `--text1` (`Timer wake-up delay, 99th percentile 61 → 41 µs (−33%, better)`), or `no clear change` in `--text3`. Then the drift line in `--text3`, and `Copy results` (secondary), `Open folder` and `Close` (ghost). The action row's Copy reads `Copy results` |
| Banners | A `--surface1` panel with a lamp and one line: `--warning` when a tweak waits for a restart, `--error` when Windows refused a switch |
| X3D check | Only on a two-CCD X3D CPU (`tweaks.Machine.x3d_dual`). Panel, silk `X3D CHECK`, right: `2 of 4 hold` in mono `--text3`. One sentence in `--text2` (what it is; Frametrace doesn't change these here), then a row per check (`tweaks.x3d_check`: Balanced plan, Game Mode, Xbox Game Bar, AMD's 3D V-Cache Performance Optimizer service): a lamp (`--success` holds, `--warning` doesn't, `--text4` Windows didn't say) and one sentence in `--text1`, with what to do when it doesn't hold. Read-only |
| Groups | One panel per group (POWER, TIMERS, SCHEDULING, GRAPHICS, MEMORY, BACKGROUND), silk head, right: `2 of 8 on` in mono `--text3`; rows split by 1px `--border` rules |
| Row | Checkbox (the queue, only with the setting; empty space when the tweak can't be tested), the toggle (section 9; disabled while the queue runs, when the setting isn't on this PC, or when it's on and Windows' default isn't known), the name in body-sm `--text1` with its state in mono `--text3` when it isn't plain on or off; right: silk tags `UNDOCUMENTED`, `RESTART`, and a small ghost `Restore` beside the row when Frametrace changed it. Under it what Frametrace changes (`--text2`, numbers in mono `--text1`), then, for a tweak not for this PC (`tweaks.gate`: no toggle, an empty cell of its size so the names stay in line, the state `not for this PC`), the one-line reason in `--text2`, then `Guides say: …` and the cost in `--text3`, then, once tested, `Tested 1 Dec · quick test, 5 runs · …` in `--text2` (numbers in mono `--text1`; `Tested on another CPU or GPU` when the hardware changed since); all wrap, line for line. A group's head counts `2 of 8 on · 3 tested` |
| Per game | When a capture recorded its game's exe (`result.json` `game.path`). Panel, silk `PER GAME`, right: `1 game` in mono `--text3`; one sentence in `--text2`; per game (newest first, at most six), after a 1px `--border` rule: its name in body-sm `--text1`, its exe path in mono `--text3` (wraps), then a row (above) for each per-game tweak (`tweaks.GAME_TWEAKS`: fullscreen optimizations, GPU preference), never with a queue checkbox |
| In Windows Settings | Windows 11 only. Panel, silk `IN WINDOWS SETTINGS`; a row: what to set and why Frametrace doesn't switch it (`--text2`), and a small ghost `Open Settings` on the right (`ms-settings:notifications` for the Do Not Disturb game rule) |
| Foot | `Restore all` (secondary) when Frametrace changed anything, and a `--text3` sentence on how restoring works and where `restore-tweaks.cmd` is |
| Copy | `Copy tweaks`: every tweak's state as text, marked where Frametrace changed it. `Open folder` opens `%APPDATA%\Frametrace` (tweaks.json, restore-tweaks.cmd) |
| Colour | Nothing on the page is yellow: a tweak is a setting, not a signal. The toggle when on is `--text1`, like a checked box |


## 52. EXTENSION PANEL (game profile)

An installed extension on its game's profile page (section 46), above the best panel (`gui.App._ext_panel`). Its fields come from the manifest's `options` (`docs/extensions.md`).

| Part | Value |
|------|-------|
| Head | Silk name, mono `vX.Y.Z` in `--text3` right; the purpose in `--text2`, `Touches: …` in `--text3` |
| Row | The options without a group: silk label + field each, left to right; `Start` (secondary) at its right end unless the extension has a preview |
| Group | Silk heading, then its fields in a grid (`gui.flow`, as many columns as fit): a checkbox, or silk label + field. Up to three choices outside a table are a segmented control, more a list field |
| Table | A group whose options name a row and a column: column headings in caption `--text3`, a row heading per row in body-sm `--text2`, each field filling its column so the columns line up; choices are list fields here |
| List the user adds to | A `choice` with `add`: its list field (never a segmented control), then `Add map` (ghost, small) and, while one of the user's own entries is picked, `Remove` (ghost, small). Add opens the text dialog (section 39, primary button `Add`); what's wrong with the text shows above its prompt |
| Checklist field | A `multi` option: a read-only list field showing the ticked values (`2X MSAA, 4X MSAA`, or `–`); a click opens the native menu (section 7, desktop app) with a `✓` per ticked value, and it opens again after each tick so several are picked in one go (a click outside closes it) |
| Preview | When the extension has `preview()`: a `--background` well with a 1px `--border`, its lines in `mono_xs` `--text2`, wrapped to the well; redrawn 200 ms after a field changes. `Start` sits right of it, top-aligned: the plan is the last thing read before starting |
| Running | Lamp + word (`Running`, `Stopping`, `Done`, `Stopped`, `Failed`), the run's arguments in mono `--text3`, `Stop` or `Close` right; the extension's last 14 lines in a `--background` well |

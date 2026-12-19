---
name: vidgrab
description: A native-feeling Mac download manager in Liquid Glass, where the videos are the interface.
colors:
  accent-fill: "#0071e3"
  accent-line: "#0a84ff"
  accent-ink: "#0066cc"
  done-green: "#248a3d"
  failed-red: "#d70015"
  failed-fill: "rgba(215,0,21,.86)"
  ground: "#f5f6f8"
  ink: "#1d1d1f"
  ink-dim: "#5e5e63"
  ink-faint: "#8e8e93"
  hairline: "rgba(0,0,0,.08)"
  hairline-strong: "rgba(0,0,0,.14)"
  field: "rgba(255,255,255,.72)"
  glass: "rgba(255,255,255,.6)"
  glass-strong: "rgba(255,255,255,.8)"
  chip: "rgba(255,255,255,.7)"
  chip-hover: "rgba(255,255,255,.95)"
  ground-dark: "#111214"
  ink-dark: "#f5f5f7"
  ink-dim-dark: "#a1a1a6"
  accent-line-dark: "#409cff"
  accent-ink-dark: "#4da3ff"
  done-green-dark: "#30d158"
  failed-red-dark: "#ff6961"
  glass-dark: "rgba(40,40,44,.58)"
  glass-strong-dark: "rgba(30,30,34,.8)"
typography:
  display:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", \"Segoe UI Variable Text\", \"Segoe UI\", system-ui, sans-serif"
    fontSize: "38px"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "-0.03em"
    fontFeature: "tnum"
  headline:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 600
    letterSpacing: "-0.02em"
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1.25
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"SF Pro Text\", system-ui, sans-serif"
    fontSize: "12.5px"
    fontWeight: 400
    fontFeature: "tnum"
  mono:
    fontFamily: "ui-monospace, \"SF Mono\", SFMono-Regular, Menlo, monospace"
    fontSize: "0.92em"
rounded:
  capsule: "999px"
  tile: "26px"
  panel: "22px"
  lens: "20px"
  menu: "18px"
  row: "14px"
  thumb: "12px"
  field: "10px"
spacing:
  s1: "4px"
  s2: "8px"
  s3: "12px"
  s4: "16px"
  s5: "24px"
  s6: "32px"
components:
  button-primary:
    backgroundColor: "{colors.accent-fill}"
    textColor: "#ffffff"
    rounded: "{rounded.capsule}"
    padding: "0 18px"
    height: "38px"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.capsule}"
    padding: "0 12px"
    height: "38px"
  button-quiet-hover:
    backgroundColor: "{colors.chip}"
  button-chip:
    backgroundColor: "{colors.chip}"
    textColor: "{colors.ink}"
    rounded: "{rounded.capsule}"
    padding: "0 14px 0 12px"
    height: "38px"
  button-chip-hover:
    backgroundColor: "{colors.chip-hover}"
  button-round:
    backgroundColor: "{colors.chip}"
    textColor: "{colors.ink-dim}"
    rounded: "{rounded.capsule}"
    width: "38px"
    height: "38px"
  button-glass:
    backgroundColor: "{colors.chip}"
    textColor: "{colors.ink}"
    rounded: "{rounded.capsule}"
    padding: "0 11px"
    height: "28px"
  input-field:
    backgroundColor: "{colors.field}"
    textColor: "{colors.ink}"
    rounded: "{rounded.field}"
    padding: "0 10px"
    height: "34px"
  tile-lens:
    backgroundColor: "{colors.glass-strong}"
    rounded: "{rounded.lens}"
    padding: "10px 12px 10px 14px"
  status-badge:
    backgroundColor: "{colors.failed-fill}"
    textColor: "#ffffff"
    rounded: "13px"
    padding: "0 12px"
    height: "26px"
---

# Design System: vidgrab

## Overview

**Creative North Star: "The Glass Over the Footage"**

vidgrab is a Mac window, not a web page. The videos you are saving are the interface: every job is a tile whose backdrop is its own thumbnail, and the controls are panes of glass floating over that footage. The ground is a cool, almost-white sheet (dark: near-black graphite), and everything that carries content sits on it as either a picture or a piece of glass.

Glass is a material with a job, not a finish. It appears only where something real moves or sits behind it: the toolbar dock that tiles scroll under, the lens on each tile, the quality menu, the drop target. Where people read and fill in forms (the speed panel, the settings sheet) the surface goes quiet and nearly solid. Shape language is the capsule throughout; type is the system face with tabular figures, so numbers hold still while they change.

Depth is available but never in the way. Advanced controls are discoverable from where people already look: a labelled Options button, an Advanced row that lists what is behind it, and a Fix button on failed tiles whose message names the setting.

**Key Characteristics:**
- Thumbnails (or a single-hue tonal field from the link) as the face of every job.
- Glass only over real content; near-solid surfaces for reading and forms.
- Capsule buttons and soft, large-radius containers.
- One blue: a fill for the primary action, a lighter line for progress and focus.
- Tabular figures on every changing number.

## Colors

A neutral cool ground with one system blue, green for done and red for failed; everything else is footage or translucent white.

### Primary
- **Save Blue** (accent-fill): the filled primary action (Save video) and the selected segment in the settings sheet. White text on it holds 4.7:1. Hover lightens it 12% toward white.
- **Signal Blue** (accent-line; dark accent-line-dark): progress fill and meniscus, the speed trace and its head, focus rings, caret, toolbar status dot, and the 16-18% tint behind toggled chips and pinned picks.
- **Link Blue** (accent-ink; dark accent-ink-dark): blue text on the ground: link buttons, toggled chip labels, menu ticks, the brand mark.

### Neutral
- **Cool Paper** (ground; dark ground-dark): the window ground. Never decorated.
- **Graphite Ink** (ink / ink-dark): primary text.
- **Dim Ink** (ink-dim / ink-dim-dark): secondary text, labels, meta lines, section heads. **Faint Ink** (ink-faint): placeholders only.
- **Hairline** (hairline, hairline-strong): row dividers, inner rings on quiet surfaces, graph gridlines.
- **Glass** (glass, glass-strong and their dark pairs): the translucent material. glass is for live tile lenses and the toolbar; glass-strong for menus, finished-tile lenses, the options panel and dropdown surfaces.
- **Chip** (chip, chip-hover): resting and hover fills for capsule buttons and the Advanced row.

### Status
- **Done Green** (done-green / done-green-dark): the 7px dot beside a finished size. Nothing else.
- **Failed Red** (failed-red / failed-red-dark, failed-fill): failure message text, Stop label, the "Couldn't save" badge, the error toast tint (14% over glass).

### Named Rules
**The One Blue Rule.** Blue means "act" or "moving". It fills exactly one button per view (Save video); everywhere else it is a line, a tint or text.

**The Footage Is the Colour Rule.** Chromatic colour on the page comes from the videos. A tile without a thumbnail gets a single-hue tonal field derived from its link (hue = hash of the URL, saturation 38-42%, lightness 20-62%), never a multi-hue gradient and never grey.

## Typography

**Body Font:** the macOS system face (SF Pro via -apple-system), with Segoe UI and system-ui fallbacks for the browser tab.
**Mono Font:** SF Mono (ui-monospace) for inline code only.

**Character:** native and unbranded on purpose: vidgrab should read as part of macOS. Hierarchy comes from size and weight 600 against 400/500, with slight negative tracking on large numerals.

### Hierarchy
- **Display** (600, 38px, 1.05, -0.03em, tabular): the current aggregate speed figure. Its sibling is the tile percentage (600, 28px, 1, -0.03em, tabular).
- **Headline** (600, 26px, -0.02em, balanced): the empty-state prompt. The settings sheet title sits a step down (600, 20px, -0.01em).
- **Title** (600, 14px, 1.25): tile names (one line on live tiles, two on finished), setting names, Advanced row heading.
- **Body** (400, 15px, 1.45): link field and prose. Controls use 14px at weight 500.
- **Label** (400, 12.5px): field labels, meta lines, hints, switch descriptions. Section heads ("Saving", "Finished") are 13px 600 in Dim Ink, sentence case. Axis labels 11px.

### Named Rules
**The Still Numbers Rule.** Every number that updates (percent, sizes, speed, ETA, axis, table cells) uses tabular figures so it never jitters.

**The Sentence Case Rule.** No uppercase labels, no letter-spaced kickers. Labels are plain sentence-case words.

## Layout

A single centred column, max 1200px, 16px side padding. At the top a sticky dock holds the glass toolbar (a wrapping capsule row: brand mark, link field flexing from 220px, quality pill, Check link, Save video, Options, Settings), plus whatever drops from it (options panel, link check, alert). In the desktop window the dock clears a 28px inset title bar.

Below it, live jobs ("Saving") flow in an auto-fit grid of tiles at least 300px wide and 240px tall (two across at 880px). Finished jobs sit in an auto-fill grid of square tiles at least 160px (four across at 880px). Tile gap is 14px. The aggregate speed panel sits above live tiles as a two-column band (figure, then plot).

Spacing steps are 4/8/12/16/24/32px. Under 640px the toolbar wraps so the link field takes a full row, the picker and Save share the next, live tiles drop to 220px, and the speed panel stacks. Tiles under 200px wide hide the words on icon buttons (kept for assistive tech).

## Elevation & Depth

Depth is material, not stacking. Two layers exist: footage (tile backdrops) and glass over it. Glass is built from a translucent fill, backdrop blur 24px with saturation 180% (30px for menus and the sheet), a 1px lit top edge, a 1px rim ring, and a soft ambient shadow.

### Shadow Vocabulary
- **Ambient** (`0 10px 30px rgba(22,30,48,.12), 0 1px 3px rgba(22,30,48,.08)`; dark `0 10px 30px rgba(0,0,0,.45), 0 1px 3px rgba(0,0,0,.4)`): glass panes, menus, toast, drop target, sheet.
- **Tile** (`0 12px 30px rgba(22,30,48,.16)`; dark `0 12px 30px rgba(0,0,0,.5)`): every job tile.
- **Lit edge** (`inset 0 1px 0` glass-edge) and **rim** (`inset 0 0 0 1px` glass-rim): on every glass surface.
- **Primary glow** (`inset 0 1px 0 rgba(255,255,255,.3), 0 3px 10px` accent at 35%): Save video only.

### Named Rules
**The Something-Behind-It Rule.** Glass appears only where content sits or scrolls behind it: the toolbar dock, tile lenses, menus, drop target. A surface on bare ground is not glass.

**The Quiet Form Rule.** Surfaces people read or fill in stay near-solid: the speed panel is a 4% ink tint with a hairline ring and no blur; the settings sheet is 94% ground with the glass edge only to stay in the world.

## Shapes

Capsules for every button, pill, field-in-toolbar and badge (999px, or half-height). Containers use large continuous-feeling radii that step down as they nest: tiles, toolbar and sheet 26px, speed panel 24px, options panel and link check 22px, tile lens 20px, menu and toast 18px, rows and tables 14px, thumbnails 12px, text fields and selects 10px, menu items 11px. No sharp corners and no hard borders; separation comes from hairline rings and dividers.

## Components

### Buttons
Tactile, rounded and quiet until one matters.
- **Shape:** capsule (999px), 38px tall in the toolbar, 28px on glass.
- **Primary (Save video):** Save Blue fill, white 14px/600 text, 0 18px padding, lit top edge and blue glow. Hover lightens; press scales to 0.97.
- **Quiet (Check link, segmented options):** no fill at rest, chip fill on hover. In segmented controls the chosen segment takes the blue fill.
- **Chip (Options):** chip fill, icon plus a visible word. Toggled on, it takes the 18% blue tint and Link Blue text.
- **Round (Settings):** 38px circle, chip fill, Dim Ink icon.
- **Glass button (Play, Show file, Stop, Fix, Try again):** 28px capsule, 12.5px/500, chip fill with lit edge; Stop is red text. Every one carries a word beside its icon except Show file on narrow tiles.

### Job tile (signature)
- **Backdrop:** the video thumbnail covering the tile, or the single-hue tonal field. Failed and stopped tiles desaturate the backdrop (grayscale .85, brightness .75).
- **Lens:** glass pane inset 10px at the bottom, 20px radius, holding the name, a percentage and a meta line (size, speed, time left, or a plain-English reason). Live lenses use the lighter glass so the footage shows; finished lenses use glass-strong and sit in flow so long messages grow the tile.
- **Liquid fill:** the lens fills left to right with a Signal Blue gradient (35% to 72%) and a bright 2px white meniscus with glow at its leading edge, easing over .7s. Unknown progress shimmers instead (1.6s sheen), never sits empty.
- **Badge:** top-left capsule, 26px, white 12px/600 text on failed-fill ("Couldn't save") or graphite ("Stopped").
- **Motion:** tiles arrive out of soft focus (opacity, 0.96 scale, 8px blur, .4s) and leave the same way.

### Speed panel
Aggregate download speed: the current figure in Display type with its unit, the peak and number saving below, and a 104px area chart. The trace is a 2px Signal Blue monotone cubic over a blue-tinted area, dashed hairline gridlines, a rounded MB/s top (1, 2 or 5 times a power of ten), a 10px head dot ringed in ground colour, and a hover crosshair with a small glass-strong tooltip. A screen-reader summary replaces the picture for assistive tech.

### Inputs / Fields
- **Style:** 34px tall, 10px radius, hairline border, translucent field fill, 14px text. The toolbar link field is a 38px capsule with a faint inner shadow.
- **Focus:** 2px Signal Blue outline, 2px offset (0 on the link field).
- **Checkboxes:** native, tinted Save Blue, each with a title and a one-line Dim Ink description.

### Options panel and the Advanced row
The options panel folds open under the toolbar (grid rows 0fr to 1fr, .3s) as a glass-strong pane holding everyday choices. It ends with the Advanced row: a full-width 14px-radius chip with a bold "Advanced" title, a Dim Ink list of exactly what is inside (sign in with your browser, proxy, speed limit, parallel pieces, file names, container) and a chevron. It deep-links to the Advanced section of the settings sheet.

### Menus
The quality menu drops 8px below its pill: glass-strong with 30px blur, 18px radius, grouped items with a name, a Dim Ink description and a blue tick. Opens from the top-right with a fade and slight scale.

### Settings sheet
Centred, max 580px, 26px radius, 94% ground with the glass edge, over a 16% black, 3px-blur scrim. Rows pair a label (title + description) with a control, separated by hairlines. Advanced is the last section, anchored so other surfaces can link straight to it.

## Do's and Don'ts

### Do:
- **Do** give every job a face: its thumbnail, or the single-hue field from its link.
- **Do** use glass (translucent fill, 24-30px blur, saturation 180%, lit edge, rim, ambient shadow) only over content that sits or scrolls behind it.
- **Do** keep reading and form surfaces near-solid: the speed panel at a 4% ink tint, the settings sheet at 94% ground.
- **Do** make advanced features findable where people look: a labelled Options button, an Advanced row that lists its contents, and a Fix button on failed tiles whose message names the Settings › Advanced field.
- **Do** use capsules for every button and badge, and pair icons with a word.
- **Do** set every changing number in tabular figures.
- **Do** keep Save Blue as the only filled button in a view; use Signal Blue for lines, progress and focus.

### Don't:
- **Don't** put glass on bare ground as a finish; a pane with nothing behind it is a flat card.
- **Don't** show a job as a grey box or a thin bar in a list; progress lives in the lens fill.
- **Don't** let unknown progress sit at 0%; shimmer it.
- **Don't** use multi-hue gradients for fallback backdrops or decoration.
- **Don't** hide power features behind unlabeled icons or menus that don't say what they contain.
- **Don't** use uppercase or letter-spaced eyebrow labels above headings.

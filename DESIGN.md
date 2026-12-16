---
name: Vector Agentic Skills
description: The open catalogue of Agent Skills, set as a published specification.
colors:
  paper: "#ffffff"
  tint: "#f6f6f4"
  tint-2: "#efefec"
  tint-3: "#e3e3df"
  zebra: "#fafaf8"
  code-bg: "#f4f4f1"
  ink: "#18181a"
  ink-2: "#47474c"
  ink-3: "#66666b"
  footer-ink: "#17161a"
  specification-red: "#b3261e"
  red-deep: "#8f1d17"
  red-band-scrolled: "#a3221b"
  red-soft: "#fbeeed"
typography:
  display:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "clamp(38px, 4.4vw, 56px)"
    fontWeight: 700
    lineHeight: 1.04
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "clamp(28px, 3vw, 36px)"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.02em"
  title:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "clamp(22px, 2.2vw, 28px)"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  lead:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "20px"
    fontWeight: 400
    lineHeight: 1.55
  body:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Source Sans 3, system-ui, -apple-system, Segoe UI, sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.4
  clause-number:
    fontFamily: "Source Code Pro, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "15px"
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: "0em"
  code:
    fontFamily: "Source Code Pro, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.7
rounded:
  r-sm: "6px"
  r: "10px"
  panel: "14px"
  accordion: "16px"
  pill: "999px"
spacing:
  panel-inset: "4px"
  card-gap: "12px"
  gutter: "32px"
  gutter-tablet: "24px"
  gutter-mobile: "20px"
  header: "64px"
  clause: "112px"
  clause-tablet: "88px"
  page-end: "120px"
components:
  button-primary:
    backgroundColor: "{colors.specification-red}"
    textColor: "{colors.paper}"
    rounded: "{rounded.r-sm}"
    padding: "0 22px"
    height: "46px"
  button-primary-hover:
    backgroundColor: "{colors.red-deep}"
  button-secondary:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r-sm}"
    padding: "0 22px"
    height: "46px"
  button-secondary-hover:
    backgroundColor: "{colors.tint-2}"
  status-stamp:
    backgroundColor: "{colors.red-soft}"
    textColor: "{colors.red-deep}"
    rounded: "{rounded.pill}"
    padding: "0 12px 0 10px"
    height: "30px"
  badge:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "28px"
  tint-panel:
    backgroundColor: "{colors.tint}"
    rounded: "{rounded.panel}"
    padding: "4px"
  card:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r}"
    padding: "22px"
  card-hover:
    backgroundColor: "{colors.paper}"
  command:
    backgroundColor: "{colors.code-bg}"
    textColor: "{colors.ink}"
    typography: "{typography.code}"
    rounded: "{rounded.r-sm}"
    padding: "12px 10px 12px 18px"
  input-field:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.r-sm}"
    padding: "12px 14px"
    height: "48px"
  header-band:
    backgroundColor: "{colors.specification-red}"
    textColor: "{colors.paper}"
    height: "64px"
  nav-pill:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.red-deep}"
    rounded: "{rounded.r-sm}"
    padding: "8px 12px"
  table-header:
    backgroundColor: "{colors.tint}"
    textColor: "{colors.ink-3}"
    padding: "10px 18px 12px"
  footer:
    backgroundColor: "{colors.footer-ink}"
    textColor: "#f3f1ee"
---

# Design System: Vector Agentic Skills

## Overview

**Creative North Star: "The Published Specification"**

The catalogue reads like a standard that has been issued: versioned, numbered, citable and calm. Every page is white paper with near-black ink, and sections are clauses with a § number set in mono red. The home page is a specification document with a sticky contents rail on the left and numbered clauses on the right; inner pages keep the same voice through numbered panels, tinted frames and real file and command content.

Structure comes from space and soft grey tint, not from lines. Panels are #f6f6f4 frames with a 4px inset holding white or tinted cells, tables have tinted headers and zebra rows, and horizontal rules are almost entirely absent. One specification red carries every signal that matters (clause numbers, the status stamp, the primary action, the header band, focus) and nothing decorative. The system rejects the developer-tool default of a dark hero, glow and a uniform grid of bordered cards.

Motion is quiet with one focal moment: the white nav pill slides to the clicked link while an ink copy of the labels is clipped to it. Everything else is short colour and background transitions, a grid-row accordion and a capped card stagger, all of which collapse to zero under reduced motion.

**Key Characteristics:**
- White paper, near-black ink, one reserved red.
- Grouping by space and tint panels; almost no rules or borders.
- § numbered clauses and mono numbering throughout.
- Mono only for code, commands, file and skill names, and counts.
- One red header band; one dark ink footer.
- Flat surfaces; shadows only on things that float or lift on hover.

## Colors

A near-monochrome paper-and-ink palette with a single specification red and a three-step warm grey tint ramp.

### Primary
- **Specification Red** (#b3261e): clause numbers (§ 2, 2.1, card numbers), the primary button, the header band, focus outlines, input focus rings, open accordion chevrons, selected planner needs, and text links that are actions (`.text-link`, lead-paragraph links, form links).
- **Red Deep** (#8f1d17): hover for red buttons and red links, text on Red Soft, the nav pill's ink label copy.
- **Red Soft** (#fbeeed): the status stamp background, accent badges, text selection, `mark`, the 4–5px focus halo around inputs.
- **Red Band Scrolled** (#a3221b): the header band once the page has scrolled.

### Neutral
- **Paper** (#ffffff): page ground and the cells inside tint panels.
- **Tint** (#f6f6f4): the grouping surface (panels, cards at rest, table headers, hover rows, secondary buttons, chips).
- **Tint 2** (#efefec): hover on tinted elements, code figure captions.
- **Tint 3** (#e3e3df): the 1px inset outline on inputs, copy buttons and chips, link underlines at rest, the scrollbar.
- **Zebra** (#fafaf8): even table rows and odd list-view rows.
- **Code Ground** (#f4f4f1): command blocks, code figures, frontmatter samples.
- **Ink** (#18181a): headings and primary text; solid badges and pressed filter chips.
- **Ink 2** (#47474c): body copy, leads, descriptions.
- **Ink 3** (#66666b): labels, meta, counts captions, placeholders.
- **Footer Ink** (#17161a): the footer ground, with text at #f3f1ee, #c9c5bf and #a29d96.

### Named Rules
**The Reserved Red Rule.** Red marks numbering, status, the primary action, the header band and focus. It is never a decorative fill, a heading colour or a background wash beyond Red Soft.

**The Ink Link Rule.** Reading links (in prose and `.code-link`) are ink with a 2px Tint 3 underline that turns red on hover; only action links are set in red.

## Typography

**Body Font:** Source Sans 3 (fallbacks system-ui, -apple-system, Segoe UI), loaded through next/font as `--font-sans`. A neutral, technical humanist sans that reads like documentation.
**Mono Font:** Source Code Pro (fallbacks ui-monospace, SFMono-Regular, Menlo), loaded as `--font-code`. The sibling family keeps code and prose on the same rhythm.

Body text uses tabular numerals everywhere, bold is 650, headings are 700 with negative tracking and balanced wrapping, paragraphs use pretty wrapping.

### Hierarchy
- **Display** (700, clamp 38–56px, 1.04, -0.03em, max 18ch): the home page title only; inner page titles use clamp 34–50px.
- **Headline** (700, clamp 28–36px, 1.12, -0.02em): clause titles, always led by a § clause number on the same baseline.
- **Title** (700, clamp 22–28px, 1.2, -0.02em): category accordion heads; sub-category headings at 22px; card titles 19px.
- **Lead** (400, 20px, 1.55, max 58ch): the opening paragraph; clause leads are 18px Ink 2 at 64ch.
- **Body** (400, 17px, 1.6; 16px under 640px): running text. Long-form skill prose is 17px at 1.72, max 76ch.
- **Label** (600, 13px, Ink 3): field and group labels such as "Contents" and table headers (14px).
- **Clause Number** (Source Code Pro 500, 15px, red): § numbers and item numbers (13–15px).
- **Code** (Source Code Pro, 14px, 1.7): commands, file trees, code figures; skill names in cards 15.5–16px 600.

### Named Rules
**The Mono Means Data Rule.** Source Code Pro is used only for code, commands, file and skill names, versions and counts. Headings, labels and prose are always Source Sans 3.

## Layout

A 1240px max container with a 32px gutter (24px at 1000px, 20px at 640px) under a 64px sticky header.

- **Home:** a specification grid of a 220px contents rail and a fluid main column (max 900px) with a 72px gap; the rail is sticky 40px below the header. Clauses are spaced 112px apart (88px under 1000px), with a 36px gap between a lead and its content.
- **Skill pages:** a 300px sticky aside and a fluid document column, 64px gap.
- **Planner and contact:** 7/5 and 4/7 fractional splits, 48px gaps.
- **Footer:** a 12-column grid (brand spans 4, catalogue 6/span 3, two nav columns span 2 each), 56px row and 32px column gaps, 128px top padding.
- **Panels:** tint frames with 4px padding and 4px gaps between cells; card grids auto-fill at min 280–300px with 12px gaps.
- **Breakpoints:** 1180px (nav search collapses, stages stack), 1000px (nav becomes a burger, rail becomes a horizontal sticky contents strip with a blurred white ground, single-column layouts), 760px (accordion head restacks, nested grids lose their 88px indent), 640px (single-column cards, facts and forms; body 16px).

### Named Rules
**The Space Not Rules Rule.** Groups are separated by spacing and tint panels. Horizontal rules and borders are avoided; tables use a tinted header and zebra rows with no cell borders.

**The Unbreakable Command Rule.** Commands wrap only at spaces, never inside a token (`white-space: pre-wrap; word-break: normal; overflow-wrap: normal`), and scroll horizontally when a single token is too long. Every flex or grid child on that path carries `min-width: 0`. No page overflows horizontally at 390px or 768px.

**The Shared Centre Line Rule.** Footer column headings and the logo row share a 32px minimum height so they sit on one centre line.

## Elevation & Depth

Flat by default, with tonal layering (paper cells on tint frames) doing the work of depth. Shadows appear only on floating layers and as a hover lift.

**Shadow Vocabulary**
- `0 1px 2px rgb(24 24 26 / 0.05), 0 18px 48px -18px rgb(24 24 26 / 0.22)` (`--shadow-pop`): modal, command palette, hero search results.
- `0 1px 2px rgb(0 0 0 / 0.06)`: the selected cell in a segmented control, tab list or file list.
- `inset 0 0 0 1px #e3e3df`: the resting outline of inputs, copy buttons, chips and the chevron.
- `0 16px 36px -22px rgb(24 24 26 / 0.35)`: skill card hover lift (with a 2px rise).
- `inset 0 0 0 1.5px #b3261e, 0 18px 36px -24px rgb(120 20 14 / 0.45)`: category card hover.
- `0 6px 16px -8px rgb(70 8 4 / 0.55)`: the white nav pill on the red band.
- `0 10px 28px -16px rgb(80 10 6 / 0.55)`: the header band once scrolled.

### Named Rules
**The Flat At Rest Rule.** Nothing on the page carries a shadow at rest except the nav pill and floating layers; lift is a hover response.

## Shapes

Gently rounded rectangles: 6px for controls and small cells, 10px for cards and inner cells, 14px for tint frames (10px plus the 4px inset, so inner and outer radii stay concentric), 16px for category accordion items, and full pills for badges, chips, the status stamp and filter buttons. Outlines are drawn as inset box-shadows, never as borders.

### Named Rules
**The No Side Stripe Rule.** Rounded boxes never carry a coloured side bar. Active and selected states use a tint fill, a red number, a white cell or a 2px inset red ring.

## Components

### Buttons
Solid, compact and quiet. Primary is red with white text (46px high, 22px side padding, 6px radius, 16px 600), hover Red Deep, 1px press-down on active, the trailing arrow nudging 3px right on hover. Secondary is Tint on Ink, hover Tint 2. Small buttons are 36px. Disabled drops to 0.6 opacity.

### Status Stamp
A Red Soft pill (30px) with a check icon and Red Deep 600 text reading "Published · version", followed by the last-updated date in Ink 3.

### Chips and Badges
Tint pills (28px, 13px 600, Ink 2). Pressed filter and line chips invert to Ink with white text and a dimmed mono count. Accent badges are Red Soft with mono Red Deep text. Skill chips are white pills with a Tint 3 inset that turns red on hover.

### Cards
Tint cells (22px padding, 10px radius) that turn white on hover with an inset outline and soft lift; the corner arrow turns red and moves diagonally. Skill names are mono 600. In list view cards become zebra rows.

### Category Explorer (signature)
Numbered accordion items: a 64px mono red number, a title and description, mono counts, and a 44px round chevron that rotates 180° and fills red when open. The open head is tinted. The panel opens by animating `grid-template-rows` 0fr→1fr over 440ms `cubic-bezier(0.33, 1, 0.68, 1)` and closes in 280ms, with the box clipping the cards away. Cards enter with a 10px rise, 520ms, staggered by 45ms and capped at 8 steps.

### Inputs
White fields (48px, 6px radius, 16px) with a 1px Tint 3 inset; hover darkens the inset to #c9c9c4; focus replaces it with a 2px red inset and a 4px Red Soft halo. The hero search is a 62px box with a 46px red go button.

### Navigation
The header is the one red band (64px, sticky). Links are white at 86% opacity; the current page sits on a white pill that slides on click over 420ms `cubic-bezier(0.16, 1, 0.3, 1)`, optimistically, before the route changes. An ink (Red Deep) copy of the labels is clipped to the pill's box so the label on the pill stays readable throughout. A faint 14% white hover pill follows the pointer at 300ms. Under 1000px a burger (three bars that cross in 320ms) opens a white panel revealed by a clip-path drop, its links rising in with a 40ms stagger.

### Contents Rail
A sticky list of numbered clause links. The active item has a Tint fill, Ink 600 text and a red mono number. On tablet and mobile it becomes a horizontal scrolling strip whose active item is Ink with white text.

### Commands and Install Tabs
A tint tab frame with white selected tabs; the panel holds Code Ground command rows with a white copy button that flips to Ink "Copied". Commands follow the Unbreakable Command Rule.

### Tables
A tint frame around a white table, tinted 14px 600 Ink 3 header, 12px 18px cells, zebra even rows, mono right-aligned numbers, no borders.

### Footer
Footer Ink ground on the 12-column grid, warm light text in three steps, a translucent white CTA box holding a red primary button, and a bottom meta row of copyright, builder credit and mono version.

## Do's and Don'ts

### Do:
- **Do** group content with space and #f6f6f4 tint panels holding white cells at a 4px inset.
- **Do** reserve #b3261e for clause numbers, the status stamp, primary actions, the header band and focus.
- **Do** set reading links in ink with a #e3e3df underline that turns red on hover.
- **Do** lead every clause title with a mono red § number.
- **Do** use Source Code Pro only for code, commands, file and skill names, versions and counts.
- **Do** give every flex or grid child on a command path `min-width: 0`, and let commands wrap only at spaces.
- **Do** mark active states with tint, a red number or a 2px inset red ring.
- **Do** keep one focal motion (the 420ms nav pill) and zero all durations and delays under `prefers-reduced-motion`.
- **Do** cap entrance staggers at 8 steps of 45ms.

### Don't:
- **Don't** separate sections or table rows with horizontal rules or cell borders.
- **Don't** put a coloured side stripe on a rounded box.
- **Don't** use red as a decorative fill, heading colour or large background.
- **Don't** set headings, labels or prose in mono.
- **Don't** let a command break inside a token or push the page into horizontal overflow at 390px or 768px.
- **Don't** add shadows to surfaces at rest; lift is a hover or floating-layer response.
- **Don't** introduce a dark hero, glow effects or a uniform grid of bordered cards.

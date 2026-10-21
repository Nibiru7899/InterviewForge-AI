---
name: InterviewForge
description: Compact evidence-led technical interview workspaces with system appearance.
colors:
  canvas: "#f6f7f9"
  surface: "#ffffff"
  surface-hover: "#e9edf3"
  line: "#dce1e8"
  control-line: "#9da7b5"
  text: "#222a36"
  muted: "#626d7c"
  accent: "#335fb9"
  action: "#335fb9"
  action-ink: "#ffffff"
  selection: "#e8eefb"
  success: "#286447"
  success-bg: "#e7f2eb"
  warning: "#7b501b"
  warning-bg: "#f9efdf"
  danger: "#a22d40"
  danger-bg: "#fae9ed"
  dark-canvas: "#15181d"
  dark-surface: "#1d222a"
  dark-surface-hover: "#2b333f"
  dark-line: "#343d4a"
  dark-control-line: "#637085"
  dark-text: "#ecf0f6"
  dark-muted: "#a7b2c3"
  dark-accent: "#a7bfff"
  dark-action: "#a7bfff"
  dark-action-ink: "#152443"
  dark-selection: "#2c3a55"
  dark-success: "#a1d6b9"
  dark-success-bg: "#203b2f"
  dark-warning: "#e8c08c"
  dark-warning-bg: "#3c3020"
  dark-danger: "#f3a6b4"
  dark-danger-bg: "#442832"
typography:
  headline:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "-.02em"
  title:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "-.02em"
  question:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: "1.1875rem"
    fontWeight: 500
    lineHeight: 1.65
  body:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: ".875rem"
    lineHeight: 1.55
  label:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: ".8125rem"
  metadata:
    fontFamily: "-apple-system, BlinkMacSystemFont, \"Segoe UI\", sans-serif"
    fontSize: ".75rem"
rounded:
  status: ".25rem"
  control: ".375rem"
  surface: ".5rem"
spacing:
  space-1: ".25rem"
  space-2: ".5rem"
  space-3: ".75rem"
  space-4: "1rem"
  space-6: "1.5rem"
components:
  button-primary:
    backgroundColor: "{colors.action}"
    textColor: "{colors.action-ink}"
    padding: ".375rem .75rem"
    rounded: "{rounded.control}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    padding: ".375rem .75rem"
    rounded: "{rounded.control}"
  button-text:
    backgroundColor: "transparent"
    textColor: "{colors.accent}"
    padding: ".375rem .25rem"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    padding: ".375rem .625rem"
    rounded: "{rounded.control}"
  navigation-item:
    backgroundColor: "transparent"
    textColor: "{colors.muted}"
    padding: ".25rem .875rem"
  status-neutral:
    backgroundColor: "{colors.surface-hover}"
    textColor: "{colors.muted}"
    padding: ".125rem .375rem"
    rounded: "{rounded.status}"
  evidence-inspector:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text}"
    padding: "1.25rem"
    rounded: "{rounded.surface}"
---

# Design System: InterviewForge

## Overview

**Creative North Star: "The precise interview workspace"**

InterviewForge is an original developer productivity application for technical interview preparation. Apple precision and Linear density guide restraint, alignment and information hierarchy. Native system typography, neutral surfaces, quiet blue actions and task-specific workspaces keep candidate work prominent.

System appearance is the default, with local Light and Dark overrides. The interface uses no decorative imagery. Short control feedback, visible focus and honest evidence labels support repeated work without decorative motion.

**Key Characteristics:**

- Compact rem-based density and native system typography.
- System-default appearance with local Light and Dark overrides.
- Top navigation and a dedicated focused interview shell.
- Document/inspector, index/detail and evidence-led compositions.
- Flat surfaces, explicit labels and progressive disclosure.

## Colors

The frontmatter records resolved shipped semantic values: unprefixed entries are Light; `dark-` entries are Dark. Runtime components consume semantic variables such as `--canvas`, `--surface` and `--text`, whose values change with the active theme. CSS remains authoritative when implementation changes.

### Primary

Quiet Blue (`accent` and `action`) marks links, selected underlines, focus and leading actions. Each theme pairs its primary action with `action-ink`; Selection provides a separate low-emphasis background.

### Secondary

Forest/Sage marks supported evidence and confirmed states. Amber marks improvement or conflict; Rose marks destructive actions and errors. Each status uses its semantic text/background pair and an explicit written label. These are functional signals rather than decorative identity accents.

### Neutral

Paper Canvas and White Surface define Light; Charcoal Canvas and Task Charcoal define Dark. Hover Surface, Quiet Line and Control Line separate surfaces and controls; Text and Muted organize reading. CSS defines neutral primitives before assigning semantic roles. The retained `--sidebar` variable does not imply a persistent navigation rail.

**The Semantic Color Rule.** Use active semantic CSS variables for components; fixed theme values belong in theme definitions and appearance previews.

## Typography

Use the native system stack in the frontmatter across headings and body. The active system requires no custom webfont; font synthesis is disabled. Page headings use 600 weight and restrained negative tracking.

At the normal 16px root, the hierarchy is 24px page headings, 16px section titles, 14px body, 13px navigation/control/label text and 12px metadata. Mobile Home headings reduce to 22px. Resume titles use 18px and the authentication introduction uses 28px; do not force every heading into one size. Buttons use weight 550. Dates, timers and evidence counts use tabular numerals.

Live question text uses the frontmatter question role, weight 500, line-height 1.65 and a 75ch maximum; it reduces to 1.0625rem on mobile. Answer text uses line-height 1.8. Report prose is bounded at 75ch with line-height 1.75; saved narrative uses 1.8. Mobile text entry uses 1rem.

**The Density Rule.** Create density through rem-based type, spacing and responsive layout. Never shrink the application with zoom or scale transforms.

## Layout

Five top destinations are Home, Profile, Assessments, Practice and Progress. Account opens Settings; a secondary toolbar gives context, privacy and sign-out. Content caps at 94rem with 2rem desktop side gutters. The header starts at 3.75rem high. Ready and Live replace global navigation with a focused 3.25rem header, a return link and content capped at 84rem.

Spacing follows the frontmatter's 4/8/12/16/24px rhythm at the normal root, with larger gaps between task regions. Flexible content uses `minmax(0,1fr)` and wrapping; body minimum width is 320px.

- Home puts active/recent session rows beside a 20rem context region. Assessments owns complete searchable history.
- Profile pairs a document with a 20rem inspector; Projects uses a 16rem index beside details. Skills are claim records with source inspection.
- Setup advances through type, reviewed context and review/create, with a 19rem derived summary and prerequisite gates.
- Live places the question above its answer editor beside 13rem utilities. The editor starts at 19rem minimum height; interview progress remains neutral.
- Report combines a summary strip, a 75ch findings document and a 21rem evidence inspector. Details expand in reading flow.
- Practice uses 11.5rem facets, question index and original-answer/practice detail. Progress uses a 15rem role index beside a competency evidence ledger.
- Settings uses 12rem subnavigation for Account, Appearance and Privacy beside the content.

At 1100px Practice facets move above index/detail and the report inspector narrows. At 1000px header and Home/Profile/Setup regions tighten. At 760px task columns stack, navigation becomes a native modal menu and history uses compact rows. Inputs, textareas and selects use 1rem type; standard controls use a 2.75rem minimum height. This does not imply that every icon link or checkbox has a 44px hit area. Practice filters collapse on narrow screens; selected practice/report details scroll into view and receive focus.

## Elevation & Depth

Ordinary workspaces are flat: borders, surface tone and separators establish hierarchy. Native command, mobile-navigation and confirmation dialogs use theme-specific `--overlay-shadow` and `--scrim`. Exact shadow values are in the sidecar.

Buttons transition background, border and text color with the shipped fast duration and ease-out curve. Hover/press feedback also uses brightness or underlining. Reduced motion sets transition duration to zero, removes animation and restores automatic scrolling. Exact motion values are in the sidecar.

**The Tonal Depth Rule.** Use surface tone and separators for ordinary content. Reserve shadow and scrim for floating dialogs.

## Shapes

Use softly squared controls and selected rows, smaller rectangular status labels, and slightly rounder documents, inspectors, answer editors and dialogs. The frontmatter records these three observed radii. Dividers are one pixel; circles serve selection indicators and status dots. The IF lettermark uses a quiet bordered square. No decorative image assets are needed.

## Components

### Buttons

Primary uses Action/Action Ink; Secondary uses Surface with a Control Line border; Text uses transparent background and Accent. Standard controls start at 2.125rem minimum height on desktop and 2.75rem on mobile. Primary hover darkens with brightness; secondary hover uses Hover Surface; text hover underlines. Disabled buttons use .55 opacity. Destructive actions pair Danger text/border with Danger Background.

### Inputs / Fields

Native inputs use Surface, Control Line, the control radius and explicit labels. Muted placeholders remain readable; textareas resize vertically. Keyboard focus is a 2px Accent outline with 3px offset. The answer editor uses a focus-within container border/outline while its internal textarea removes its own outline. Checkbox/radio accents follow Accent.

### Navigation

Top links use muted 13px text; active links use Text, weight 600 and a two-pixel Accent underline. Hover adds Hover Surface. Profile tabs use the underline pattern; Settings uses Selection for its active subdestination. Mobile navigation is a labelled native dialog with Close and sign-out. Ctrl/Cmd K opens command navigation.

### Cards / Containers

Use Surface and borders for coherent documents, inspectors and answer editors. History, claims, competency evidence and settings facts use separator rows. Selected project/practice records use Selection. Avoid giving every text fragment a card. Source review and report evidence stay beside relevant content on desktop and stack on mobile.

### Chips

Neutral labels use Hover Surface/Muted. Supported evidence uses Success/Success Background; improvement and unresolved contradiction use Warning/Warning Background. Written status is required; a chip must not imply overall readiness.

### Task workspaces

Preserve provenance/confirmation context in Profile; a guided summary in Setup; question-over-editor hierarchy in Live; findings and selectable evidence in Report; original answers beside unscored reattempts in Practice. These share primitives without forcing every task into the same grid.

## Do's and Don'ts

### Do:

- Do preserve InterviewForge branding, five primary destinations and the focused interview shell.
- Do use native system typography, semantic theme variables and rem-based spacing.
- Do pair evidence colors with explicit labels and distinguish insufficient evidence from weakness.
- Do retain visible focus, native controls, reduced motion and readable mobile text entry.
- Do give each task the document, inspector, index or ledger composition its content needs.

### Don't:

- Don't restore the superseded Schibsted font or persistent sidebar shell.
- Don't use zoom, scale transforms or decorative imagery to style the application.
- Don't expose scores, rubrics, uncertainty or selection diagnostics during live interviews.
- Don't invent readiness scores, trends, testimonials or product claims.
- Don't treat source extraction, synthetic screenshots or visual reviews as production or accessibility certification.

Source scope: `frontend/src/styles.css`, `product.css`, `workspace.css`, `appearance.ts`, `ProductShell.tsx`, representative screen sources, `PRODUCT.md` and `docs/UI_REDESIGN_SPEC.md`. Appearance defaults to System and stores local overrides under `interviewforge:appearance`. Independent visual-review dispositions and limits are in `docs/verification/product-redesign/REVIEWS.md`. This captures the completed replacement and adds no product capability or production claim. Sidecar tonal ramps are illustrative exploration aids, not shipped CSS tokens.

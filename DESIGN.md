# Zonda Design System

Visual system captured from `frontend/` (Tailwind tokens + `src/styles/index.css`).
Register: product — design serves the task (report fast, read the map).

## Theme & Modes

Dual theme, class-based (`html.dark`), persisted via `useTheme` with
`prefers-color-scheme` default.

- **Light — "sun-bleached paper"**: warm off-white surfaces for outdoor daylight readability.
- **Dark — "dusk before the Zonda"**: near-black blue-gray for night use without glare.
- Map tiles adapt in dark mode via CSS filter on `.leaflet-tile-pane` (invert + hue-rotate);
  the satellite basemap is exempt from this filter (`.basemap-satellite` on the map
  container) since inverting real imagery would wreck its colors.

## Color Palette

Defined in `tailwind.config.js` under `theme.extend.colors`. Strategy: **Restrained** —
neutral surfaces, one ember accent, semantic severity colors used only for meaning.

| Token | Light | Role |
|---|---|---|
| `paper` | `#FAF7F2` | App/body background |
| `surface` | `#FFFFFF` | Panels, sheets, cards |
| `ink` / `ink-soft` / `ink-muted` | `#241E19` / `#5B5148` / `#8A8074` | Text hierarchy |
| `line` | `#E8E1D6` | Hairline borders |
| `dusk` / `dusk-surface` | `#14171C` / `#1C2028` | Dark bg / panels |
| `dusk-ink` / `-soft` / `-muted` | `#EDE9E2` / `#B4AFA6` / `#726C63` | Dark text hierarchy |
| `ember` / `ember-dim` | `#F97316` / `#C2570D` | Single accent: primary actions, FAB, selection |
| `sev-low/medium/high/critical` | `#65A30D` / `#EAB308` / `#F97316` / `#DC2626` | Severity semantics only |

Category colors (map markers, chips) come from the backend `/api/categories` seed and
`src/utils/categoryColors.ts` — they are data, not decoration.

**Contrast rules:**
- Ember-filled controls use `ink` text, not white — white on `#F97316` measures ~2.8:1,
  failing WCAG AA (needs 4.5:1 for body text / 3:1 for large text).
- Severity badges use `ink` text on their `sev-*` background, except `critical`
  (`#DC2626`), which is dark enough for white text.
- Body text has a 4.5:1 contrast floor against its background in both themes.

## Typography

- **Display**: Barlow Condensed 500–700 — headings, sheet titles, the wordmark. Condensed
  fits long Spanish category names on narrow phones.
- **Body/UI**: Public Sans 400–700 — labels, buttons, body, data. Falls back to system stack.
- Fixed rem scale (product register: no fluid clamp headings). `text-wrap: balance` on
  h1–h4, `pretty` on prose. `.tabular` utility for counters/timers.
- Fonts MUST be self-hosted (`public/fonts/` + `@font-face`) — production CSP is
  `default-src 'self'` and the PWA must render offline.

## Layout

- Full-viewport map; all UI floats above it in three zones: top overlay (search + filter
  chips, safe-top), bottom-center FAB (thumb zone), bottom sheets for forms/detail.
- Safe-area insets via `.safe-top` / `.safe-bottom` utilities everywhere chrome meets edges.
- Admin (`/admin`) is a conventional page: table, toolbar — desktop-first but responsive.

## Components

Vocabulary lives in `src/components/`:

- **BottomSheet** — the container for all mobile flows (report form, detail, settings).
  Slides up 240 ms, drag/tap-scrim to dismiss.
- **ReportFab** — single primary action, ember, 56 px, bottom-center with `shadow-fab`.
- **Chips** (TopBar) — filter vocabulary: category chips (emoji + name), time segments,
  FIRMS toggle. Selected = ember fill; unselected = surface + hairline.
- **ReportCard / FirmsHotspotCard** — detail cards; severity badge uses `sev-*` tokens;
  satellite cards always carry the "NASA FIRMS" source line (trust principle).
- **Map markers** — citizen: 34 px DivIcon circle, category color ring + emoji, clustered.
  Satellite hotspots: canvas circleMarkers, radius ∝ FRP, confidence color, below reports.
- Every interactive component needs: default, hover (desktop), focus-visible, active,
  disabled, loading states.

## Motion

Purposeful only, 150–250 ms, exponential ease-out (`cubic-bezier(0.23,1,0.32,1)`):

- `sheet-up` 240 ms — bottom sheets enter.
- `toast-in` 200 ms — toasts.
- `pulse-ring` 2.2 s — critical-severity marker attention ring (the one allowed loop).
- All animation must have a `prefers-reduced-motion: reduce` alternative (instant/fade).

## Shadows & Depth

- `shadow-panel` / `panel-dark` — floating chrome over the map (includes hairline ring).
- `shadow-fab` — ember glow for the FAB only. No other glows.
- Depth order (z-scale): map < hotspot canvas < markers < top overlay < FAB < sheet scrim
  < sheet < toast.

## Voice & Copy

es-AR, voseo, short imperatives ("Reportá", "Enviar", "Ya fue resuelto"). Errors say what
to do next, never blame. Timestamps as relative Spanish ("hace 12 min").

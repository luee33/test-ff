# Design Guidelines

## References
- **Primitives** → `design-assets/design-primitives.html` — visual source of truth for all tokens and components
- **Police** → `design-assets/design-system-police.py` — run against any HTML/CSS file to catch violations
  ```
  python3 design-system-police.py <file>
  ```

---

## Tokens

### Colors
| Token | Hex | Use |
|---|---|---|
| Blue 100 | `#E8F0FA` | Info backgrounds only |
| Blue 200 | `#034991` | Primary actions, links, icons |
| Blue 300 | `#02305F` | Hover state of Blue 200 |
| Green 100 | `#E7F5EC` | Success backgrounds only |
| Green 200 | `#1E874B` | Success text, icons |
| Green 300 | `#005E28` | Success hover |
| Pink 100 | `#FDE9EF` | Error backgrounds only |
| Pink 200 | `#D95389` | Decorative pink |
| Pink 300 | `#9B1049` | Error text, icons, borders |
| Yellow 100 | `#FFF7E6` | Warning backgrounds only |
| Yellow 200 | `#F5A823` | Warning icons |
| Yellow 300 | `#784B00` | Warning text |
| Gray 100 | `#F7F7F7` | Disabled backgrounds, subtle fills |
| Gray 200 | `#EEEEEE` | Disabled backgrounds, subtle borders |
| Gray 300 | `#545454` | Secondary text, disabled text |
| White | `#FFFFFF` | |
| Black | `#232323` | Primary text, focus outlines, toast bg |

**Rules:**
- 100-level colors → backgrounds only, never use for text or borders
- Each semantic state uses one color family (e.g. error = Pink only)

### Spacing
`4 · 8 · 12 · 16 · 24 · 32 · 40 · 64 · 128` px — use only these values for margin, padding, gap.

Position offsets (`top`, `right`, `bottom`, `left`) are exempt.

### Corner Radius
| Value | Use |
|---|---|
| `4px` | Tags, chips, badges, checkboxes, radio buttons |
| `8px` | Buttons, inputs, nested components |
| `12px` | Cards, panels, popovers — always pair with a shadow token |
| `16px` | Modals, bottom sheets, large containers |
| `999px` | Toggles, pills, selectors, close buttons |

### Typography
- Font: **Inter** only (`sans-serif` as fallback)
- Weights: **400** (regular) and **600** (semibold) only
- Font sizes are not constrained, but use 14px for body, 16px for labels, 18px for headings

### Shadows
| Token | Value | Paired with |
|---|---|---|
| `shadow-sm` | `0 2px 8px rgba(0,0,0,0.08)` | 12px radius |
| `shadow-md` | `0 8px 24px rgba(0,0,0,0.08)` | 16px radius |
| `shadow-lg` | `0 16px 40px rgba(0,0,0,0.08)` | Full-screen overlays |

Subtle borders use `rgba(0,0,0,0.06)`.

---

## Components

### Buttons
| Variant | Default bg | Hover bg | Use |
|---|---|---|---|
| Primary | `#034991` | `#02305F` | Main CTA |
| Secondary | `#FFFFFF` + Blue border | `#E8F0FA` | Secondary actions |
| Tertiary | Transparent | Darker text only | Low-emphasis, dark surfaces |

Sizes: **Large** (16px, 48px h) · **Medium** (14px, 44px h) · **Small** (14px, 36px h)

Button size by container:
- Small containers (popover, tooltip, chip) → `btn--sm`
- Medium containers (card, panel) → `btn--md`
- Large containers / pages → `btn--lg` or `btn--md`

All button variants require `:focus-visible { outline: 2px solid #232323; outline-offset: 2px }`.

### Form Controls
- **Inputs** — border `#EEEEEE`, 8px gap between label and input, 8px radius, focus outline `#232323`
- **Selectors** — `999px` radius, interactive (toggle on click), `#034991` when selected
- **Checkboxes** — `4px` radius (small element), `#034991` when checked
- **Radio buttons** — circular, `#034991` when selected
- **Toggle** — `999px` radius, `#034991` on, `#545454` off, 44×24px

Disabled state (all controls): `background: #EEEEEE` or `#F7F7F7`, `color: #545454`.

### Notifications
| Component | Radius | Width | Notes |
|---|---|---|---|
| Global Banner | none | 100% | Full-width, no border-radius |
| Inline Banner | `12px` | 100% of container | 5 variants: info / warning / error / success / neutral |
| Toast | `16px` | `361px` | Dark bg `#232323`, white text, tertiary action only |
| Popover | `12px` | `294px` | Always pair with `shadow-sm`, `btn--sm` inside |

Semantic color pairings for banners:
- **Info** → Blue 100 bg + Blue 300 text
- **Warning** → Yellow 100 bg + Yellow 300 text
- **Error** → Pink 100 bg + Pink 300 text
- **Success** → Green 100 bg + Green 200 text
- **Neutral** → Gray 100 bg + Gray 300 text

---

## Accessibility
Every interactive element with a `:hover` state must have a matching `:focus-visible` or `:focus-within` rule.

Standard focus style: `outline: 2px solid #232323; outline-offset: 2px`

Exception: elements on dark surfaces (toast) use `outline: 2px solid #FFFFFF`.

---

## Workflow
1. Build — reference `design-primitives.html` for visual spec
2. Validate — run the design police and fix all violations before shipping
3. Learn — new component patterns discovered in code should be added to both the primitives and the police

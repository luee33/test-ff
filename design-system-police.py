#!/usr/bin/env python3
"""FF Design System Police — checks HTML/CSS against design-primitives."""

import re
import sys
import json
import glob
import math
from pathlib import Path

# ── Token tables ─────────────────────────────────────────────────────────────

COLORS = {
    "#e8f0fa": "Blue 100",
    "#034991": "Blue 200",
    "#02305f": "Blue 300",
    "#e7f5ec": "Green 100",
    "#1e874b": "Green 200",
    "#005e28": "Green 300",
    "#fde9ef": "Pink 100",
    "#d95389": "Pink 200",
    "#9b1049": "Pink 300",
    "#fff7e6": "Yellow 100",
    "#f5a823": "Yellow 200",
    "#784b00": "Yellow 300",
    "#f7f7f7": "Gray 100",
    "#eeeeee": "Gray 200",
    "#545454": "Gray 300",
    "#ffffff": "White",
    "#fff":    "White",
    "#232323": "Black",
}

# 100-level colors are background-only — never use for text or borders
BACKGROUND_ONLY_COLORS = {
    "#e8f0fa",  # Blue 100
    "#e7f5ec",  # Green 100
    "#fde9ef",  # Pink 100
    "#fff7e6",  # Yellow 100
    "#f7f7f7",  # Gray 100
    # Gray 200 (#EEEEEE) is excluded — it's also valid for subtle borders and disabled states
}
FOREGROUND_ONLY_PROPS = {"color", "border-color", "outline-color", "text-decoration-color"}

# Semantic state → required color family
# Each state class must use its paired bg (100) and text (200/300) from the same family
SEMANTIC_PAIRS = {
    "info":    {"bg": "#e8f0fa", "text": {"#034991", "#02305f"}},
    "warning": {"bg": "#fff7e6", "text": {"#784b00", "#f5a823"}},
    "error":   {"bg": "#fde9ef", "text": {"#9b1049", "#d95389"}},
    "success": {"bg": "#e7f5ec", "text": {"#1e874b", "#005e28"}},
    "neutral": {"bg": "#f7f7f7", "text": {"#545454"}},
}

# Disabled state must use these exact tokens
DISABLED_BG   = "#eeeeee"
DISABLED_TEXT = "#545454"

# Allowed rgba
COLOR_RGBA_BORDER = re.compile(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\.06\s*\)")
COLOR_RGBA_SHADOW = re.compile(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\.08\s*\)")

SPACING_VALUES = {4, 8, 12, 16, 24, 32, 40, 64, 128}
RADIUS_VALUES  = {4, 8, 12, 16, 999}
FONT_WEIGHTS   = {"400", "600"}
FONT_FAMILIES  = {"inter", "sans-serif"}

SPACING_PROPS = {
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "gap", "row-gap", "column-gap",
}
POSITION_PROPS = {"top", "right", "bottom", "left", "inset"}
SPACING_RESET_VALUES = {"0", "0px", "auto"}

# ── Shadow tokens ─────────────────────────────────────────────────────────────
# shadow-sm  → 0 2px  8px  rgba(0,0,0,0.08) — cards, popovers (12px radius)
# shadow-md  → 0 8px  24px rgba(0,0,0,0.08) — modals, sheets  (16px radius)
# shadow-lg  → 0 16px 40px rgba(0,0,0,0.08) — full-screen overlays

SHADOW_PROPS = {"box-shadow", "filter"}
SHADOW_RGBA  = re.compile(r"rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*0\.08\s*\)")

# ── Radius semantic guide ─────────────────────────────────────────────────────
# 4px   → small elements: tags, chips, badges, checkboxes, radio buttons
# 8px   → medium elements: buttons, inputs, nested components
# 12px  → cards, panels, medium containers, popovers/tooltips (pair with shadow)
# 16px  → modals, bottom sheets, large containers
# 999px → fully round: toggles, pills, avatars, selectors

RADIUS_SEMANTIC = {
    4:   "small elements: tags, chips, badges, checkboxes, radio buttons",
    8:   "medium elements: buttons, inputs, nested components",
    12:  "cards, panels, medium containers, popovers/tooltips (pair with shadow token)",
    16:  "modals, bottom sheets, large containers",
    999: "fully round elements: toggles, pills, avatars, selectors",
}

# ── Component style rules ─────────────────────────────────────────────────────
# Rules applied when scanning extracted CSS blocks.
#
# Toast:           background must be #232323, text #FFFFFF or #EEEEEE
# Global banner:   must NOT have border-radius
# Inline banner:   must have border-radius: 12px
# Input field:     gap between label and input must be 8px
# Close buttons:   must have border-radius: 999px

# ── Helpers ──────────────────────────────────────────────────────────────────

def nearest_color(hex_val: str) -> str:
    hex_val = hex_val.lstrip("#")
    if len(hex_val) == 3:
        hex_val = "".join(c * 2 for c in hex_val)
    try:
        r, g, b = int(hex_val[0:2], 16), int(hex_val[2:4], 16), int(hex_val[4:6], 16)
    except ValueError:
        return "unknown"
    best, best_dist = None, float("inf")
    for token_hex, token_name in COLORS.items():
        th = token_hex.lstrip("#")
        if len(th) == 3:
            th = "".join(c * 2 for c in th)
        try:
            tr, tg, tb = int(th[0:2], 16), int(th[2:4], 16), int(th[4:6], 16)
        except ValueError:
            continue
        dist = math.sqrt((r - tr) ** 2 + (g - tg) ** 2 + (b - tb) ** 2)
        if dist < best_dist:
            best_dist, best = dist, token_name
    return best or "unknown"

def nearest_spacing(val): return min(SPACING_VALUES, key=lambda s: abs(s - val))
def nearest_radius(val):  return min(RADIUS_VALUES,  key=lambda r: abs(r - val))

def radius_suggestion(n):
    s = RADIUS_SEMANTIC.get(n, "")
    return f"Use {n}px — for {s}" if s else f"Use {n}px"

HEX_RE  = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
PROP_RE = re.compile(r"([\w-]+)\s*:\s*(.+?)(?:;|$)", re.MULTILINE)
PX_RE   = re.compile(r"(-?\d+(?:\.\d+)?)px")

# ── Line-by-line checks ───────────────────────────────────────────────────────

def check_colors(line, lineno, fname, violations):
    for m in HEX_RE.finditer(line):
        raw = m.group(0).lower()
        if raw in COLORS:
            continue
        nearest = nearest_color(m.group(0))
        token_hex = [k for k, v in COLORS.items() if v == nearest][0].upper()
        violations.append({
            "file": fname, "line": lineno, "category": "color",
            "found": m.group(0),
            "suggestion": f"Closest primitive: {nearest} ({token_hex})",
        })

def check_rgba(line, lineno, fname, violations):
    for m in re.finditer(r"rgba\([^)]+\)", line, re.IGNORECASE):
        val = m.group(0)
        normed = val.replace(" ", "")
        if COLOR_RGBA_BORDER.match(normed) or COLOR_RGBA_SHADOW.match(normed):
            continue
        violations.append({
            "file": fname, "line": lineno, "category": "color",
            "found": val,
            "suggestion": "Use a hex primitive, rgba(0,0,0,0.06) for borders, or rgba(0,0,0,0.08) for shadows.",
        })

def check_background_only_colors(line, lineno, fname, violations):
    """100-level colors must not appear in text/border properties."""
    for prop_m in PROP_RE.finditer(line):
        prop = prop_m.group(1).strip().lower()
        if prop not in FOREGROUND_ONLY_PROPS:
            continue
        value = prop_m.group(2).strip().lower()
        for hex_m in HEX_RE.finditer(value):
            if hex_m.group(0).lower() in BACKGROUND_ONLY_COLORS:
                token = COLORS.get(hex_m.group(0).lower(), hex_m.group(0))
                violations.append({
                    "file": fname, "line": lineno, "category": "color",
                    "found": f"{prop}: {hex_m.group(0)} ({token} is a background-only token)",
                    "suggestion": "Use a 200 or 300 level color for text/borders. 100-level colors are backgrounds only.",
                })

def check_disabled_tokens(line, lineno, fname, violations):
    """Disabled states must use Gray 200 bg (#EEEEEE) and Gray 300 text (#545454)."""
    if "disabled" not in line.lower():
        return
    for prop_m in PROP_RE.finditer(line):
        prop  = prop_m.group(1).strip().lower()
        value = prop_m.group(2).strip().lower()
        if prop == "background" or prop == "background-color":
            for hex_m in HEX_RE.finditer(value):
                if hex_m.group(0).lower() not in (DISABLED_BG, "#f7f7f7", "#ffffff", "#fff", "transparent"):
                    violations.append({
                        "file": fname, "line": lineno, "category": "component",
                        "found": f"disabled background: {hex_m.group(0)}",
                        "suggestion": f"Disabled backgrounds must use Gray 200 ({DISABLED_BG.upper()}).",
                    })
        if prop == "color":
            for hex_m in HEX_RE.finditer(value):
                if hex_m.group(0).lower() != DISABLED_TEXT:
                    violations.append({
                        "file": fname, "line": lineno, "category": "component",
                        "found": f"disabled text color: {hex_m.group(0)}",
                        "suggestion": f"Disabled text must use Gray 300 ({DISABLED_TEXT.upper()}).",
                    })

def check_spacing(line, lineno, fname, violations):
    for prop_m in PROP_RE.finditer(line):
        prop = prop_m.group(1).strip().lower()
        if prop in POSITION_PROPS or prop not in SPACING_PROPS:
            continue
        value = prop_m.group(2).strip()
        if value in SPACING_RESET_VALUES:
            continue
        for px_m in PX_RE.finditer(value):
            val = float(px_m.group(1))
            if val < 0:
                continue
            if int(val) != val or int(val) not in SPACING_VALUES:
                violations.append({
                    "file": fname, "line": lineno, "category": "spacing",
                    "found": f"{prop}: {px_m.group(0)}",
                    "suggestion": f"Use {nearest_spacing(val)}px",
                })

def check_radius(line, lineno, fname, violations):
    for prop_m in PROP_RE.finditer(line):
        if "border-radius" not in prop_m.group(1).strip().lower():
            continue
        for px_m in PX_RE.finditer(prop_m.group(2).strip()):
            val = float(px_m.group(1))
            if val < 0:
                continue
            if int(val) != val or int(val) not in RADIUS_VALUES:
                violations.append({
                    "file": fname, "line": lineno, "category": "radius",
                    "found": f"border-radius: {px_m.group(0)}",
                    "suggestion": radius_suggestion(nearest_radius(val)),
                })

def check_typography(line, lineno, fname, violations):
    for prop_m in PROP_RE.finditer(line):
        prop  = prop_m.group(1).strip().lower()
        value = prop_m.group(2).strip().lower().rstrip(";")
        if prop == "font-weight":
            weight = value.strip("'\"")
            if weight == "bold":
                violations.append({"file": fname, "line": lineno, "category": "typography",
                    "found": "font-weight: bold", "suggestion": "Use font-weight: 600 instead of bold"})
            elif weight not in FONT_WEIGHTS and weight not in {"normal"}:
                violations.append({"file": fname, "line": lineno, "category": "typography",
                    "found": f"font-weight: {value}", "suggestion": "Use 400 (regular) or 600 (semibold)"})
        if prop == "font-family":
            for fam in [f.strip().strip("'\"") for f in value.split(",")]:
                if fam and fam not in FONT_FAMILIES:
                    violations.append({"file": fname, "line": lineno, "category": "typography",
                        "found": f"font-family: {fam}", "suggestion": "Use Inter (sans-serif as fallback only)"})
                    break

def check_shadows(line, lineno, fname, violations):
    for prop_m in PROP_RE.finditer(line):
        if prop_m.group(1).strip().lower() not in SHADOW_PROPS:
            continue
        for m in re.finditer(r"rgba\([^)]+\)", prop_m.group(2).strip(), re.IGNORECASE):
            normed = m.group(0).replace(" ", "")
            if not COLOR_RGBA_SHADOW.match(normed) and not COLOR_RGBA_BORDER.match(normed):
                violations.append({
                    "file": fname, "line": lineno, "category": "shadow",
                    "found": f"shadow rgba: {m.group(0)}",
                    "suggestion": "Use rgba(0,0,0,0.08). Tokens: shadow-sm (0 2px 8px), shadow-md (0 8px 24px), shadow-lg (0 16px 40px).",
                })

# ── CSS-block checks ──────────────────────────────────────────────────────────

STYLE_BLOCK_RE = re.compile(r'<style[^>]*>(.*?)</style>', re.DOTALL | re.IGNORECASE)
CSS_RULE_RE    = re.compile(r'([^{]+)\{([^}]*)\}', re.DOTALL)

def extract_css_rules(content):
    """Return list of (selector, declarations) from all <style> blocks."""
    rules = []
    for style_m in STYLE_BLOCK_RE.finditer(content):
        for rule_m in CSS_RULE_RE.finditer(style_m.group(1)):
            selector = rule_m.group(1).strip()
            decls    = rule_m.group(2).strip()
            rules.append((selector, decls))
    return rules

def css_has_prop(decls, prop, value=None):
    for m in PROP_RE.finditer(decls):
        if m.group(1).strip().lower() == prop:
            if value is None:
                return True
            if value.lower() in m.group(2).strip().lower():
                return True
    return False

def check_css_rules(content, fname, violations):
    rules = extract_css_rules(content)
    selectors_with_hover = set()
    selectors_with_focus = set()

    for selector, decls in rules:
        # 3. Focus-visible: collect hover and focus selectors
        # Both :focus-visible and :focus-within satisfy the accessibility requirement
        if ":hover" in selector:
            base = selector.replace(":hover", "").strip()
            selectors_with_hover.add(base)
        if ":focus-visible" in selector:
            base = selector.replace(":focus-visible", "").strip()
            selectors_with_focus.add(base)
        if ":focus-within" in selector:
            # :focus-within on a parent covers keyboard focus for child elements
            base = selector.replace(":focus-within", "").strip()
            selectors_with_focus.add(base)

        # 5. Toast must have dark background
        if re.search(r'\.toast\b(?!__)', selector) and not re.search(r':hover|:focus|:disabled|__', selector):
            if css_has_prop(decls, "background") or css_has_prop(decls, "background-color"):
                if not css_has_prop(decls, "background", "#232323"):
                    violations.append({
                        "file": fname, "line": 0, "category": "component",
                        "found": f"'{selector}' background is not #232323",
                        "suggestion": "Toast containers must use background: #232323 (Black).",
                    })

        # 6. Global banner must NOT have border-radius
        if re.search(r'\.banner\b(?!--info|--warning|--error|--success|--neutral|__)', selector):
            if "inline" not in selector and css_has_prop(decls, "border-radius"):
                for px_m in PX_RE.finditer(decls):
                    val = float(px_m.group(1))
                    if val > 0:
                        violations.append({
                            "file": fname, "line": 0, "category": "component",
                            "found": f"'{selector}' has border-radius: {px_m.group(0)}",
                            "suggestion": "Global banners are full-width and must not have border-radius.",
                        })
                        break

        # 7. Inline banner must use 12px radius
        if re.search(r'\.inline-banner\b(?!--info|--warning|--error|--success|--neutral|__)', selector):
            if css_has_prop(decls, "border-radius") and not css_has_prop(decls, "border-radius", "12px"):
                violations.append({
                    "file": fname, "line": 0, "category": "component",
                    "found": f"'{selector}' does not use border-radius: 12px",
                    "suggestion": "Inline banners must use border-radius: 12px.",
                })

        # 8. Input field gap must be 8px
        if re.search(r'\.input-field\b(?!__)', selector) and not re.search(r':hover|:focus|:disabled', selector):
            if css_has_prop(decls, "gap") and not css_has_prop(decls, "gap", "8px"):
                violations.append({
                    "file": fname, "line": 0, "category": "component",
                    "found": f"'{selector}' gap is not 8px",
                    "suggestion": "Input fields must use gap: 8px between label and input.",
                })

        # 9. Close buttons must be fully round
        if re.search(r'\bclose\b', selector) and css_has_prop(decls, "border-radius"):
            if not css_has_prop(decls, "border-radius", "999px"):
                violations.append({
                    "file": fname, "line": 0, "category": "component",
                    "found": f"'{selector}' close button is not border-radius: 999px",
                    "suggestion": "Close/dismiss buttons must use border-radius: 999px.",
                })

    # 3. Report hover selectors missing focus-visible / focus-within
    # A hover selector is considered covered if:
    # - An exact focus rule exists for its base, OR
    # - A focus rule exists for a parent selector (hover selector starts with it)
    def normalize_sel(s):
        """Strip :not(), chained classes, and extra whitespace for loose ancestor matching."""
        s = re.sub(r':not\([^)]*\)', '', s)         # remove :not(...)
        s = re.sub(r'(\.[a-zA-Z][\w-]*)(\.[a-zA-Z][\w-]*)+', r'\1', s)  # keep first class only
        s = re.sub(r'\s+', ' ', s).strip()
        return s

    def is_focus_covered(hover_base):
        if hover_base in selectors_with_focus:
            return True
        norm_hover = normalize_sel(hover_base)
        for focus_sel in selectors_with_focus:
            norm_focus = normalize_sel(focus_sel)
            # Covered if hover target starts with focus selector (focus is ancestor/same)
            if norm_hover.startswith(norm_focus):
                return True
        return False

    for sel in sorted(selectors_with_hover):
        if not (sel.startswith(".") or " ." in sel):
            continue
        if not is_focus_covered(sel):
            violations.append({
                "file": fname, "line": 0, "category": "accessibility",
                "found": f"'{sel}:hover' has no matching ':focus-visible' rule",
                "suggestion": "Add a :focus-visible rule with outline: 2px solid #232323 for keyboard accessibility.",
            })

# ── HTML content checks ───────────────────────────────────────────────────────

SMALL_CONTAINERS = re.compile(r'class="[^"]*(?:popover|tooltip|dropdown|chip|tag|badge)[^"]*"', re.IGNORECASE)
LARGE_BTN_IN_SMALL = re.compile(r'btn--(lg|md)\b')
MEDIUM_CONTAINERS = re.compile(r'class="[^"]*(?:card|panel|drawer|sidebar)[^"]*"', re.IGNORECASE)
LARGE_BTN_IN_MEDIUM = re.compile(r'btn--lg\b')

# Semantic state color check in HTML elements
SEMANTIC_CLASS_RE = re.compile(r'class="[^"]*--(info|warning|error|success|neutral)[^"]*"', re.IGNORECASE)


def extract_blocks(content, container_re):
    tag_start = re.compile(r'<(\w[\w-]*)\s[^>]*class="([^"]*)"[^>]*>', re.IGNORECASE)
    for m in tag_start.finditer(content):
        cls = m.group(2)
        if not container_re.search(f'class="{cls}"'):
            continue
        tag, pos, depth = m.group(1), m.end(), 1
        open_re  = re.compile(rf'<{tag}[\s>]', re.IGNORECASE)
        close_re = re.compile(rf'</{tag}>', re.IGNORECASE)
        while depth > 0 and pos < len(content):
            no, nc = open_re.search(content, pos), close_re.search(content, pos)
            if nc is None: break
            if no and no.start() < nc.start():
                depth += 1; pos = no.end()
            else:
                depth -= 1; pos = nc.end()
        yield m.start(), content[m.start():pos], cls.split()[0]


def check_html_content(content, fname, violations):
    lines = content.splitlines(keepends=True)
    offsets, total = [], 0
    for l in lines:
        offsets.append(total); total += len(l)

    def lineno_for(pos):
        for i in range(len(offsets)-1, -1, -1):
            if offsets[i] <= pos: return i + 1
        return 1

    # Button size inside containers
    for start, block, cls_name in extract_blocks(content, SMALL_CONTAINERS):
        for m in LARGE_BTN_IN_SMALL.finditer(block):
            violations.append({"file": fname, "line": lineno_for(start + m.start()), "category": "component",
                "found": f"{m.group(0)} inside small container '{cls_name}'",
                "suggestion": "Use btn--sm inside small containers (popover, tooltip, dropdown, chip, tag, badge)."})

    for start, block, cls_name in extract_blocks(content, MEDIUM_CONTAINERS):
        for m in LARGE_BTN_IN_MEDIUM.finditer(block):
            violations.append({"file": fname, "line": lineno_for(start + m.start()), "category": "component",
                "found": f"btn--lg inside medium container '{cls_name}'",
                "suggestion": "Use btn--md inside medium containers (card, panel, drawer, sidebar)."})

    # 1. Semantic color pairing — flag mismatched state colors in inline styles
    tag_re = re.compile(r'<[^>]+style="([^"]*)"[^>]*class="([^"]*)"[^>]*>', re.IGNORECASE)
    for m in tag_re.finditer(content):
        style = m.group(1).lower()
        cls   = m.group(2).lower()
        for state, rules in SEMANTIC_PAIRS.items():
            if f"--{state}" not in cls:
                continue
            bg_m = re.search(r'background(?:-color)?\s*:\s*(#[0-9a-f]{3,6})', style)
            if bg_m and bg_m.group(1) != rules["bg"]:
                violations.append({"file": fname, "line": lineno_for(m.start()), "category": "color",
                    "found": f"{state} element has background {bg_m.group(1)} — expected {rules['bg']}",
                    "suggestion": f"{state.capitalize()} state must use {COLORS.get(rules['bg'], rules['bg'])} ({rules['bg'].upper()}) as background."})


# ── File runner ───────────────────────────────────────────────────────────────

def lint_file(path):
    violations = []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            content = f.read()
    except OSError as e:
        return [{"file": path, "line": 0, "category": "error", "found": str(e), "suggestion": ""}]

    for i, line in enumerate(content.splitlines(), 1):
        if not line.strip() or line.strip().startswith(("//", "/*")):
            continue
        check_colors(line, i, path, violations)
        check_rgba(line, i, path, violations)
        check_background_only_colors(line, i, path, violations)
        check_disabled_tokens(line, i, path, violations)
        check_spacing(line, i, path, violations)
        check_radius(line, i, path, violations)
        check_typography(line, i, path, violations)
        check_shadows(line, i, path, violations)

    check_css_rules(content, path, violations)
    check_html_content(content, path, violations)
    return violations


def main():
    if len(sys.argv) < 2:
        print("Usage: design-system-police.py <file-or-glob> [...]", file=sys.stderr)
        sys.exit(1)
    all_violations = []
    for pattern in sys.argv[1:]:
        matched = glob.glob(pattern, recursive=True)
        if not matched: matched = [pattern]
        for path in matched:
            all_violations.extend(lint_file(path))
    summary = {"total": len(all_violations)}
    for cat in ("color", "spacing", "radius", "typography", "shadow", "component", "accessibility", "error"):
        summary[cat] = sum(1 for v in all_violations if v.get("category") == cat)
    print(json.dumps({"violations": all_violations, "summary": summary}, indent=2))

if __name__ == "__main__":
    main()

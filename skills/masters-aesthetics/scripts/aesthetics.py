#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
意在笔先 · 工具脚本（Python 3.8+，仅标准库）

  python aesthetics.py contrast "#6b7280" "#ffffff" [--require 4.5]
  python aesthetics.py palette --seed "#3b5bdb" [--format css|json] [--neutral-chroma 0.01]
  python aesthetics.py scale --base 16 --ratio fourth [--up 5] [--down 2] [--cjk]
  python aesthetics.py audit src/ [更多路径] [--json] [--top 8] [--max-files 5000] [--strict]
  python aesthetics.py card 工单.md [--done]

颜色参数可以省略 "#"（例如 6b7280），这样在 shell 里不必加引号。

安全说明：本脚本只读取命令行里指定的文件，只向终端输出；
不联网、不写入或修改任何文件、不执行外部命令、不跟随符号链接。
"""

import argparse
import json
import math
import os
import re
import sys
from bisect import bisect_right
from collections import Counter

# ───────────────────────── 颜色基础 ─────────────────────────

NAMED_COLORS = {"white": "ffffff", "black": "000000"}


def _clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def _lin(c):
    """sRGB 通道（0–1）→ 线性光。"""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _delin(c):
    """线性光（0–1）→ sRGB 通道。调用前必须先把 c 限制在 0–1。"""
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def _cbrt(x):
    return math.copysign(abs(x) ** (1.0 / 3.0), x)


def srgb_to_oklch(rgb):
    r, g, b = (_lin(c) for c in rgb)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = _cbrt(l), _cbrt(m), _cbrt(s)
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    A = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    B = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    C = math.hypot(A, B)
    H = math.degrees(math.atan2(B, A)) % 360.0
    return L, C, H


def _oklch_to_linear(L, C, H):
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def _in_gamut(lin, eps=1e-6):
    return all(-eps <= c <= 1.0 + eps for c in lin)


def oklch_to_srgb(L, C, H):
    """OKLCH → sRGB（0–1）。超出 sRGB 色域时保持明度与色相，二分降低彩度。"""
    L = _clamp01(L)
    C = max(0.0, C)
    lin = _oklch_to_linear(L, C, H)
    if not _in_gamut(lin):
        lo, hi = 0.0, C
        for _ in range(32):
            mid = (lo + hi) / 2.0
            if _in_gamut(_oklch_to_linear(L, mid, H)):
                lo = mid
            else:
                hi = mid
        lin = _oklch_to_linear(L, lo, H)
    return tuple(_clamp01(_delin(_clamp01(c))) for c in lin)


def to_hex(rgb):
    return "#" + "".join("%02x" % int(round(_clamp01(c) * 255)) for c in rgb)


def parse_color(text):
    """解析 #rgb、#rrggbb、#rrggbbaa、rgb()、oklch()、white、black。返回 0–1 的 sRGB（忽略透明度）。"""
    t = text.strip().lower()
    t = NAMED_COLORS.get(t, t)
    m = re.fullmatch(r"#?([0-9a-f]+)", t)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(ch * 2 for ch in h[:3])
        elif len(h) in (6, 8):
            h = h[:6]
        else:
            raise ValueError("无法识别的颜色：%s" % text)
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    sep = r"(?:\s*,\s*|\s+)"
    m = re.fullmatch(
        r"rgba?\(\s*([\d.]+%?)" + sep + r"([\d.]+%?)" + sep + r"([\d.]+%?)\s*(?:[,/]\s*[\d.]+%?\s*)?\)", t
    )
    if m:
        vals = []
        for v in m.groups():
            vals.append(float(v[:-1]) / 100.0 if v.endswith("%") else float(v) / 255.0)
        return tuple(_clamp01(v) for v in vals)
    m = re.fullmatch(r"oklch\(\s*([\d.]+)(%?)\s+([\d.]+)\s+([\d.]+)(?:deg)?\s*(?:/\s*[\d.]+%?\s*)?\)", t)
    if m:
        L = float(m.group(1)) / (100.0 if m.group(2) else 1.0)
        return oklch_to_srgb(L, float(m.group(3)), float(m.group(4)))
    raise ValueError("无法识别的颜色：%s（支持 #rgb、#rrggbb、rgb()、oklch()、white、black）" % text)


def luminance(rgb):
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hex_contrast(fg_hex, bg_hex):
    return contrast_ratio(parse_color(fg_hex), parse_color(bg_hex))


def min_contrast(fg_hex, bg_list):
    return min(hex_contrast(fg_hex, bg) for bg in bg_list)


# ───────────────────────── contrast ─────────────────────────

def cmd_contrast(args):
    fg, bg = parse_color(args.fg), parse_color(args.bg)
    ratio = contrast_ratio(fg, bg)

    def mark(ok):
        return "通过" if ok else "未通过"

    print("前景 %s  背景 %s" % (to_hex(fg), to_hex(bg)))
    print("对比度 %.2f:1" % ratio)
    print("  正文（小于 24px，或小于 18.66px 粗体）  AA ≥ 4.5：%s    AAA ≥ 7：%s" % (mark(ratio >= 4.5), mark(ratio >= 7)))
    print("  大字（24px 以上，或 18.66px 以上粗体）  AA ≥ 3：%s      AAA ≥ 4.5：%s" % (mark(ratio >= 3), mark(ratio >= 4.5)))
    print("  图标、输入框边框、焦点环等界面元素      ≥ 3：%s" % mark(ratio >= 3))
    if args.require is not None:
        ok = ratio >= args.require
        print("要求 ≥ %.2f：%s" % (args.require, mark(ok)))
        return 0 if ok else 1
    return 0


# ───────────────────────── palette ─────────────────────────

STEPS = [50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950]
L_TARGETS = [0.985, 0.962, 0.922, 0.868, 0.782, 0.684, 0.586, 0.498, 0.412, 0.330, 0.235]
ACCENT_CHROMA = [0.10, 0.20, 0.38, 0.60, 0.82, 0.97, 1.00, 0.92, 0.80, 0.66, 0.50]
NEUTRAL_CHROMA = [0.25, 0.40, 0.55, 0.70, 0.85, 0.95, 1.00, 1.00, 0.95, 0.80, 0.65]
STATUS_HUES = [("success", 150.0), ("warning", 70.0), ("danger", 27.0), ("info", 245.0)]


def _first_passing(scale, order, bgs, need):
    """按 order 顺序找第一个与所有背景对比度都达标的色阶；都不达标时返回对比度最高的那个。"""
    for step in order:
        if min_contrast(scale[step], bgs) >= need:
            return step, True
    best = max(order, key=lambda s: min_contrast(scale[s], bgs))
    return best, False


def _status_color(hue, bgs, need, going_lighter):
    """在固定色相上调整明度，找到与背景对比度达标的语义色。"""
    L = 0.62
    for _ in range(60):
        hx = to_hex(oklch_to_srgb(L, 0.14, hue))
        if min_contrast(hx, bgs) >= need:
            return hx, True
        L += 0.01 if going_lighter else -0.01
        if L <= 0.2 or L >= 0.95:
            break
    return hx, False


def build_palette(seed_hex, neutral_chroma=None):
    seed_rgb = parse_color(seed_hex)
    seed_hex = to_hex(seed_rgb)
    L0, C0, H0 = srgb_to_oklch(seed_rgb)
    notes, warnings = [], []
    if C0 < 0.02:
        warnings.append("种子色接近灰色，主色色阶也会接近灰色；需要彩色主色时请换一个更饱和的种子色。")
    nc = neutral_chroma if neutral_chroma is not None else min(0.014, max(0.004, C0 * 0.08))

    ink = {}
    for step, L, k in zip(STEPS, L_TARGETS, NEUTRAL_CHROMA):
        ink[step] = to_hex(oklch_to_srgb(L, nc * k, H0))
    accent = {}
    for step, L, k in zip(STEPS, L_TARGETS, ACCENT_CHROMA):
        accent[step] = to_hex(oklch_to_srgb(L, C0 * k, H0))
    seed_idx = min(range(len(STEPS)), key=lambda i: abs(L_TARGETS[i] - L0))
    seed_step = STEPS[seed_idx]
    accent[seed_step] = seed_hex
    notes.append("种子色 %s → oklch(%.3f %.3f %.1f)，原样放在 accent-%d" % (seed_hex, L0, C0, H0, seed_step))
    notes.append("中性色彩度 %.4f（带主色色相 %.1f°）" % (nc, H0))

    surface_dark = to_hex(oklch_to_srgb(0.275, nc * 0.9, H0))
    sunken_dark = to_hex(oklch_to_srgb(0.205, nc * 0.8, H0))
    light_bgs = [ink[50], "#ffffff"]
    dark_bgs = [ink[950], surface_dark]

    def role(name, ref, hexval, bgs=None, need=None, ok=True):
        r = {"name": name, "ref": ref, "hex": hexval}
        if bgs:
            r["ratio"] = round(min_contrast(hexval, bgs), 2)
            r["need"] = need
            if not ok or r["ratio"] < need:
                warnings.append("%s（%s）与底色对比度只有 %.2f:1，低于 %.1f:1" % (name, hexval, r["ratio"], need))
        return r

    light, dark = [], []

    # 浅色
    light.append(role("--color-bg", "var(--ink-50)", ink[50]))
    light.append(role("--color-surface", "#ffffff", "#ffffff"))
    light.append(role("--color-surface-sunken", "var(--ink-100)", ink[100]))
    light.append(role("--color-border", "var(--ink-200)", ink[200]))
    s, ok = _first_passing(ink, [400, 500, 600, 700], light_bgs, 3.0)
    light.append(role("--color-border-strong", "var(--ink-%d)" % s, ink[s], light_bgs, 3.0, ok))
    s, ok = _first_passing(ink, [900, 950], light_bgs, 7.0)
    light.append(role("--color-text", "var(--ink-%d)" % s, ink[s], light_bgs, 7.0, ok))
    s, ok = _first_passing(ink, [500, 600, 700, 800], light_bgs, 4.5)
    light.append(role("--color-text-muted", "var(--ink-%d)" % s, ink[s], light_bgs, 4.5, ok))

    acc = accent[seed_step]
    acc_ratio = min_contrast(acc, light_bgs)
    light.append(role("--color-accent", "var(--accent-%d)" % seed_step, acc))
    if acc_ratio < 3.0:
        warnings.append(
            "主色 %s 与浅色底对比度 %.2f:1，低于 3:1：可作按钮底色（按钮文字另行校验），"
            "但链接、细线、图标请用 --color-accent-text。" % (acc, acc_ratio)
        )
    hover_step = STEPS[seed_idx + 1] if seed_idx + 1 < len(STEPS) else STEPS[seed_idx - 1]
    light.append(role("--color-accent-hover", "var(--accent-%d)" % hover_step, accent[hover_step]))
    darker = [st for st in STEPS if st >= seed_step]
    s, ok = _first_passing(accent, darker, light_bgs, 4.5)
    light.append(role("--color-accent-text", "var(--accent-%d)" % s, accent[s], light_bgs, 4.5, ok))
    on = max(["#ffffff", ink[950]], key=lambda c: hex_contrast(c, acc))
    light.append(role("--color-on-accent", "#ffffff" if on == "#ffffff" else "var(--ink-950)", on, [acc], 4.5))
    s, ok = _first_passing(accent, [500, 600, 700, 800], light_bgs, 3.0)
    light.append(role("--color-focus", "var(--accent-%d)" % s, accent[s], light_bgs, 3.0, ok))
    for name, hue in STATUS_HUES:
        hx, ok = _status_color(hue, light_bgs, 4.5, going_lighter=False)
        light.append(role("--color-" + name, hx, hx, light_bgs, 4.5, ok))

    # 暗色
    dark.append(role("--color-bg", "var(--ink-950)", ink[950]))
    dark.append(role("--color-surface", surface_dark, surface_dark))
    dark.append(role("--color-surface-sunken", sunken_dark, sunken_dark))
    dark.append(role("--color-border", "var(--ink-800)", ink[800]))
    s, ok = _first_passing(ink, [700, 600, 500, 400], dark_bgs, 3.0)
    dark.append(role("--color-border-strong", "var(--ink-%d)" % s, ink[s], dark_bgs, 3.0, ok))
    s, ok = _first_passing(ink, [100, 50], dark_bgs, 7.0)
    dark.append(role("--color-text", "var(--ink-%d)" % s, ink[s], dark_bgs, 7.0, ok))
    s, ok = _first_passing(ink, [600, 500, 400, 300], dark_bgs, 4.5)
    dark.append(role("--color-text-muted", "var(--ink-%d)" % s, ink[s], dark_bgs, 4.5, ok))
    s, ok = _first_passing(accent, [500, 400, 300, 200], dark_bgs, 3.0)
    dacc = accent[s]
    dark.append(role("--color-accent", "var(--accent-%d)" % s, dacc, dark_bgs, 3.0, ok))
    lighter = [st for st in STEPS if st < s]
    hover = lighter[-1] if lighter else s
    dark.append(role("--color-accent-hover", "var(--accent-%d)" % hover, accent[hover]))
    s2, ok = _first_passing(accent, [400, 300, 200, 100], dark_bgs, 4.5)
    dark.append(role("--color-accent-text", "var(--accent-%d)" % s2, accent[s2], dark_bgs, 4.5, ok))
    don = max(["#ffffff", ink[950]], key=lambda c: hex_contrast(c, dacc))
    dark.append(role("--color-on-accent", "#ffffff" if don == "#ffffff" else "var(--ink-950)", don, [dacc], 4.5))
    s3, ok = _first_passing(accent, [400, 300, 200], dark_bgs, 3.0)
    dark.append(role("--color-focus", "var(--accent-%d)" % s3, accent[s3], dark_bgs, 3.0, ok))
    for name, hue in STATUS_HUES:
        hx, ok = _status_color(hue, dark_bgs, 4.5, going_lighter=True)
        dark.append(role("--color-" + name, hx, hx, dark_bgs, 4.5, ok))

    return {
        "seed": seed_hex,
        "seed_oklch": [round(L0, 4), round(C0, 4), round(H0, 2)],
        "seed_step": seed_step,
        "ink": {str(k): v for k, v in ink.items()},
        "accent": {str(k): v for k, v in accent.items()},
        "light": light,
        "dark": dark,
        "notes": notes,
        "warnings": warnings,
    }


def _role_lines(roles, indent):
    out = []
    for r in roles:
        comment = ""
        if "ratio" in r:
            comment = "  /* %s · %.2f:1 */" % (r["hex"], r["ratio"])
        elif r["ref"].startswith("var("):
            comment = "  /* %s */" % r["hex"]
        out.append("%s%s: %s;%s" % (indent, r["name"], r["ref"], comment))
    return out


def cmd_palette(args):
    if args.neutral_chroma is not None and not (0.0 <= args.neutral_chroma <= 0.05):
        raise ValueError("--neutral-chroma 应在 0 到 0.05 之间")
    p = build_palette(args.seed, args.neutral_chroma)
    if args.format == "json":
        print(json.dumps(p, ensure_ascii=False, indent=2))
        return 0
    lines = ["/* 意在笔先 · 色板（由 scripts/aesthetics.py palette 生成）"]
    for n in p["notes"]:
        lines.append(" * " + n)
    lines.append(" * 角色变量后的注释：实际色值 · 与底色的最低对比度")
    for w in p["warnings"]:
        lines.append(" * 注意：" + w)
    lines.append(" */")
    lines.append(":root {")
    lines.append("  /* 墨分五色：中性色阶 */")
    for k in STEPS:
        lines.append("  --ink-%d: %s;" % (k, p["ink"][str(k)]))
    lines.append("")
    lines.append("  /* 主色色阶 */")
    for k in STEPS:
        tag = "  /* 种子色 */" if k == p["seed_step"] else ""
        lines.append("  --accent-%d: %s;%s" % (k, p["accent"][str(k)], tag))
    lines.append("")
    lines.append("  /* 角色变量（浅色）：代码里只用这些 */")
    lines.extend(_role_lines(p["light"], "  "))
    lines.append("  color-scheme: light;")
    lines.append("}")
    lines.append("")
    lines.append("@media (prefers-color-scheme: dark) {")
    lines.append('  :root:not([data-theme="light"]) {')
    lines.extend(_role_lines(p["dark"], "    "))
    lines.append("    color-scheme: dark;")
    lines.append("  }")
    lines.append("}")
    lines.append("")
    lines.append(':root[data-theme="dark"] {')
    lines.extend(_role_lines(p["dark"], "  "))
    lines.append("  color-scheme: dark;")
    lines.append("}")
    print("\n".join(lines))
    return 0


# ───────────────────────── scale ─────────────────────────

RATIOS = {
    "minor-second": 1.067,
    "major-second": 1.125,
    "minor-third": 1.2,
    "major-third": 1.25,
    "fourth": 1.333,
    "aug-fourth": 1.414,
    "fifth": 1.5,
    "golden": 1.618,
}
RATIO_NAMES_ZH = {
    "minor-second": "小二度",
    "major-second": "大二度",
    "minor-third": "小三度",
    "major-third": "大三度",
    "fourth": "纯四度",
    "aug-fourth": "增四度",
    "fifth": "纯五度",
    "golden": "黄金比",
}


def cmd_scale(args):
    key = args.ratio.strip().lower()
    if key in RATIOS:
        ratio, label = RATIOS[key], "%s %s" % (RATIO_NAMES_ZH[key], RATIOS[key])
    else:
        try:
            ratio = float(key)
        except ValueError:
            raise ValueError("--ratio 可选：%s，或 1.01–2 之间的数字" % "、".join(RATIOS))
        label = str(ratio)
    if not (1.01 <= ratio <= 2.0):
        raise ValueError("--ratio 应在 1.01 到 2 之间")
    if not (8 <= args.base <= 32):
        raise ValueError("--base 应在 8 到 32（px）之间")
    up = max(0, min(args.up, 8))
    down = max(0, min(args.down, 3))
    body_lh = 1.75 if args.cjk else 1.6
    names_up = ["base", "lg", "xl", "2xl", "3xl", "4xl", "5xl", "6xl", "7xl"]
    names_down = ["sm", "xs", "2xs"]

    rows = []
    for e in range(-down, up + 1):
        size = args.base * ratio ** e
        name = names_up[e] if e >= 0 else names_down[-e - 1]
        lh = body_lh if e <= 0 else max(1.1, body_lh - 0.14 * e)
        lh_px = max(int(math.ceil(size / 4.0)) * 4, int(round(size * lh / 4.0)) * 4)
        rows.append((name, size, lh_px))

    lines = ["/* 意在笔先 · 字阶（由 scripts/aesthetics.py scale 生成）",
             " * 基准 %gpx，比例 %s%s" % (args.base, label, "，中文行高" if args.cjk else ""),
             " * 行高已对齐到 4px 网格"]
    small = [r for r in rows if r[1] < 12]
    if small:
        lines.append(" * 注意：%s 小于 12px，只用于极次要的信息" % "、".join(r[0] for r in small))
    lines.append(" */")
    lines.append(":root {")
    for name, size, lh_px in rows:
        lines.append("  --text-%s: %.4grem;  /* %.2fpx */" % (name, size / 16.0, size))
        lines.append("  --leading-%s: %.3f;  /* %dpx */" % (name, lh_px / size, lh_px))
    lines.append("}")
    print("\n".join(lines))
    return 0


# ───────────────────────── audit ─────────────────────────

AUDIT_EXTS = {
    ".css", ".scss", ".sass", ".less", ".styl", ".html", ".htm", ".vue", ".svelte", ".astro",
    ".jsx", ".tsx", ".js", ".ts", ".mjs", ".cjs",
}
SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", "out", ".next", ".nuxt", ".output", ".svelte-kit",
    "coverage", "vendor", "__pycache__", ".venv", "venv", ".turbo", ".cache",
}
TOKEN_FILE_RE = re.compile(r"(tailwind\.config|design-tokens|tokens?|theme|variables|palette)\.", re.I)
MAX_FILE_BYTES = 2 * 1024 * 1024

RE_HEX = re.compile(r"(?<![\w&/#])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])")
RE_FUNC_COLOR = re.compile(r"(?<![\w-])(?:rgba?|hsla?|oklch|oklab|lab|lch|hwb)\([^()]{1,80}\)", re.I)
RE_CUSTOM_PROP_LINE = re.compile(r"^\s*--[\w-]+\s*:")


def _decl(pattern):
    return re.compile(r"(?<![\w-])(" + pattern + r")\s*:\s*([^;{}\n]{1,300})")


RE_FONT_SIZE = _decl(r"font-size|fontSize")
RE_RADIUS = _decl(r"border-radius|borderRadius")
RE_SHADOW = _decl(r"box-shadow|boxShadow")
RE_FAMILY = _decl(r"font-family|fontFamily")
RE_ZINDEX = _decl(r"z-index|zIndex")
RE_MOTION = _decl(r"transition|transition-duration|transitionDuration|animation|animation-duration|animationDuration")
RE_SPACING = _decl(
    r"(?:margin|padding)(?:-(?:top|right|bottom|left|inline|block)(?:-(?:start|end))?)?"
    r"|(?:margin|padding)(?:Top|Right|Bottom|Left|Inline|Block)(?:Start|End)?"
    r"|(?:row-|column-)?gap|rowGap|columnGap"
)

RE_CLASS_ATTR = re.compile(
    r"""\bclass(?:Name)?\s*=\s*(?:"([^"]{0,3000})"|'([^']{0,3000})'|\{\s*[`"']([^`"']{0,3000})[`"']\s*\})"""
)
RE_APPLY = re.compile(r"@apply\s+([^;\n]{0,500})")
RE_TW_TEXT = re.compile(r"(?<![\w-])(?:[\w-]{1,40}:){0,6}text-(xs|sm|base|lg|xl|[2-9]xl)(?![\w-])")
RE_TW_ROUNDED = re.compile(r"(?<![\w-])(?:[\w-]{1,40}:){0,6}(rounded(?:-(?:none|sm|md|lg|xl|2xl|3xl|full))?)(?![\w\[-])")
RE_TW_SHADOW = re.compile(r"(?<![\w-])(?:[\w-]{1,40}:){0,6}(shadow(?:-(?:sm|md|lg|xl|2xl|inner|none))?)(?![\w\[-])")
RE_TW_ARB_TEXT = re.compile(r"(?<![\w-])text-\[(\d*\.?\d+(?:px|rem|em))\]")
RE_TW_ARB_SPACE = re.compile(r"(?<![\w-])-?(?:p|m|px|py|pt|pb|pl|pr|mx|my|mt|mb|ml|mr|gap|gap-x|gap-y|space-x|space-y)-\[(-?\d*\.?\d+(?:px|rem))\]")
RE_TW_ARB_ROUNDED = re.compile(r"(?<![\w-])rounded(?:-[trbl]{1,2})?-\[([^\]\s]{1,30})\]")
RE_TW_ARB_SHADOW = re.compile(r"(?<![\w-])shadow-\[([^\]\s]{1,120})\]")

G_OUTLINE = re.compile(r"outline\s*:\s*(?:none|0)(?![\w.])|(?<![\w-])outline-none(?![\w-])")
G_ZOOM = re.compile(r"user-scalable\s*=\s*(?:no|0)|maximum-scale\s*=\s*1(?:\.0+)?(?![\d.])", re.I)
G_HTML = re.compile(
    r"\.(?:innerHTML|outerHTML)\s*\+?=(?!=)|dangerouslySetInnerHTML|(?<![\w-])v-html(?![\w-])"
    r"|document\.write(?:ln)?\s*\(|insertAdjacentHTML\s*\(|\{@html\s"
)
# 先取出整个标签，再在 Python 里判断属性。标签内不允许出现 "<"，这样遇到大量未闭合的标签时仍是线性时间。
G_TAG = re.compile(r"<(img|a|script|link)(?=[\s/>])[^<>]{0,3000}>", re.I)
A_ALT = re.compile(r"(?<![\w-])alt\s*=", re.I)
A_BLANK = re.compile(r"(?<![\w-])target\s*=\s*[\"'{]{0,3}_blank", re.I)
A_SRC_EXT = re.compile(r"(?<![\w-])src\s*=\s*[\"'](?:https?:)?//", re.I)
A_HREF_EXT = re.compile(r"(?<![\w-])href\s*=\s*[\"'](?:https?:)?//", re.I)
A_REL_CSS = re.compile(r"(?<![\w-])rel\s*=\s*[\"']?stylesheet", re.I)
G_IMPORTANT = re.compile(r"!\s*important", re.I)
G_MOTION = re.compile(r"@keyframes|(?<![\w-])animation\s*:|(?<![\w-])animate-[\w\[]")


def _clean_value(raw, js_mode):
    v = raw.strip()
    if v[:1] in ("'", '"', "`"):
        q = v[0]
        end = v.find(q, 1)
        v = v[1:end] if end > 0 else v[1:]
    else:
        # 同一行里还有别的属性（如 style={{padding: 12, margin: 4}}）时截断
        v = re.split(r",\s*[A-Za-z-]+\s*:", v)[0]
        if js_mode:
            v = v.split(",")[0]
    v = re.sub(r"\s+", " ", v)
    v = re.sub(r" ?! ?important\b.*$", "", v, flags=re.I).strip().rstrip(",;").strip()
    return v[:80]


CSS_KEYWORDS = {"inherit", "initial", "unset", "revert", "revert-layer", "auto", "none", "normal"}


def _is_dynamic(v):
    """模板表达式、变量引用和通用关键字不计入"写死的数值"。"""
    return (
        (not v) or v[0] in "{$@(" or "${" in v
        or v.startswith("props.") or v.startswith("theme.")
        or v.lower() in CSS_KEYWORDS
    )


def _to_px(num, unit):
    x = float(num)
    if unit == "rem":
        return x * 16.0
    return x


class _Lines(object):
    """按需计算行号与行内容。"""

    def __init__(self, text):
        self.text = text
        self._starts = None

    def _ensure(self):
        if self._starts is None:
            self._starts = [0] + [m.end() for m in re.finditer("\n", self.text)]

    def line_of(self, pos):
        self._ensure()
        return bisect_right(self._starts, pos)

    def snippet(self, pos):
        start = self._line_start(pos)
        if pos - start > 80:  # 压缩成一行的文件：从命中处附近截取
            start = pos - 20
        return self.text[start:start + 400].split("\n", 1)[0].strip()[:100]

    def _line_start(self, pos):
        self._ensure()
        return self._starts[bisect_right(self._starts, pos) - 1]

    def line_prefix(self, pos):
        """行首到 pos 的内容，最多 200 个字符（只用来判断这一行是不是在定义变量）。"""
        start = self._line_start(pos)
        return self.text[start:min(pos, start + 200)]


RE_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def _printable(text):
    """被扫描文件里的控制字符和文字方向控制符不原样打到终端（它们能清屏、改窗口标题或伪装内容）。"""
    return RE_CONTROL.sub("\ufffd", text)


def _is_link(path):
    """符号链接，或 Windows 的目录联接（junction）。"""
    if os.path.islink(path):
        return True
    try:
        return getattr(os.lstat(path), "st_reparse_tag", 0) == 0xA0000003
    except OSError:
        return False


def _iter_files(paths, max_files, skipped):
    """逐个产出 (文件路径, 用于显示相对路径的根目录)。不跟随符号链接；跳过的项目记入 skipped。"""
    seen = 0
    for p in paths:
        if _is_link(p):
            skipped.append((p, "符号链接，未跟随"))
            continue
        if os.path.isfile(p):
            if seen >= max_files:
                skipped.append((p, "超过 --max-files 上限"))
                return
            seen += 1
            yield p, os.path.dirname(os.path.abspath(p))
            continue
        if not os.path.isdir(p):
            skipped.append((p, "不存在"))
            continue
        root_abs = os.path.abspath(p)
        for dirpath, dirnames, filenames in os.walk(p, followlinks=False):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in SKIP_DIRS and not d.startswith(".") and not _is_link(os.path.join(dirpath, d))
            )
            for fn in sorted(filenames):
                ext = os.path.splitext(fn)[1].lower()
                if ext not in AUDIT_EXTS or ".min." in fn:
                    continue
                full = os.path.join(dirpath, fn)
                if _is_link(full) or not os.path.isfile(full):  # 管道、设备文件会让读取卡住
                    continue
                if seen >= max_files:
                    skipped.append((full, "超过 --max-files 上限，之后的文件未扫描"))
                    return
                seen += 1
                yield full, root_abs


def _level(n, good, warn):
    if n <= good:
        return "好"
    if n <= warn:
        return "注意"
    return "杂"


def cmd_audit(args):
    max_files = max(1, min(args.max_files, 100000))
    walk_skipped = []

    colors, token_colors = Counter(), Counter()
    sizes, radii, shadows, families = Counter(), Counter(), Counter(), Counter()
    spacing, offgrid, zidx, durations = Counter(), Counter(), Counter(), Counter()
    token_use = Counter()   # 各类声明中使用 var() 的次数
    literal_use = Counter()  # 各类声明中写死数值的次数
    tiny_fonts = []
    hits = {k: [] for k in ("outline", "zoom", "html", "img_alt", "blank", "ext_res")}
    has_focus_visible = False
    has_motion = False
    has_reduced_motion = False
    important = 0
    scanned, unreadable = 0, []

    def add_hit(kind, rel, lines, pos):
        if len(hits[kind]) < 200:
            hits[kind].append((rel, lines.line_of(pos), lines.snippet(pos)))

    for path, root in _iter_files(args.paths, max_files, walk_skipped):
        try:
            if os.path.getsize(path) > MAX_FILE_BYTES:
                unreadable.append((path, "大于 2MB"))
                continue
            with open(path, "rb") as fh:
                text = fh.read().decode("utf-8", errors="replace")
        except OSError as exc:
            unreadable.append((path, "无法读取：%s" % exc.__class__.__name__))
            continue
        scanned += 1
        try:
            rel = os.path.relpath(path, root)
        except ValueError:
            rel = path
        lines = _Lines(text)
        is_token_file = bool(TOKEN_FILE_RE.search(os.path.basename(path)))

        # 颜色
        for rx in (RE_HEX, RE_FUNC_COLOR):
            for m in rx.finditer(text):
                val = m.group(0).lower()
                if val.startswith("#"):
                    h = val[1:]
                    if len(h) in (3, 4):
                        val = "#" + "".join(c * 2 for c in h[:3]) + (h[3] * 2 if len(h) == 4 else "")
                else:
                    val = re.sub(r"\s+", " ", val)
                if is_token_file or RE_CUSTOM_PROP_LINE.match(lines.line_prefix(m.start())):
                    token_colors[val] += 1
                else:
                    colors[val] += 1

        # 声明
        def each_decl(rx, category):
            for m in rx.finditer(text):
                js_mode = any(c.isupper() for c in m.group(1))
                v = _clean_value(m.group(2), js_mode)
                if _is_dynamic(v):
                    continue
                if "var(" in v:
                    token_use[category] += 1
                    continue
                literal_use[category] += 1
                yield v, m.start()

        for v, pos in each_decl(RE_FONT_SIZE, "字号"):
            mm = re.fullmatch(r"(\d*\.?\d+)(px|rem)?", v)
            if mm:
                px = _to_px(mm.group(1), mm.group(2) or "px")
                key = "%gpx" % round(px, 1)
                if px < 12:
                    tiny_fonts.append((rel, lines.line_of(pos), key))
            else:
                key = v
            sizes[key] += 1
        for v, _ in each_decl(RE_RADIUS, "圆角"):
            radii[v] += 1
        for v, _ in each_decl(RE_SHADOW, "阴影"):
            if v.lower() != "none":
                shadows[v] += 1
        for v, _ in each_decl(RE_FAMILY, "字体"):
            first = v.split(",")[0].strip().strip("'\"").lower()
            if first and first not in ("inherit", "initial", "unset", "revert"):
                families[first] += 1
        for v, _ in each_decl(RE_ZINDEX, "层级"):
            if re.fullmatch(r"-?\d+", v):
                zidx[v] += 1
        for v, _ in each_decl(RE_MOTION, "动效"):
            for num, unit in re.findall(r"(\d*\.?\d+)(ms|s)(?![\w-])", v):
                ms = float(num) * (1000.0 if unit == "s" else 1.0)
                if ms > 0:
                    durations["%gms" % round(ms)] += 1
        for v, pos in each_decl(RE_SPACING, "间距"):
            for tok in v.split():
                mm = re.fullmatch(r"(-?\d*\.?\d+)(px|rem)?", tok)
                if not mm:
                    continue
                px = abs(_to_px(mm.group(1), mm.group(2) or "px"))
                if px == 0:
                    continue
                key = "%gpx" % round(px, 1)
                spacing[key] += 1
                if px > 2 and abs(px / 4.0 - round(px / 4.0)) > 1e-6:
                    offgrid[key] += 1

        # Tailwind
        class_texts = [g for m in RE_CLASS_ATTR.finditer(text) for g in m.groups() if g]
        class_texts += [m.group(1) for m in RE_APPLY.finditer(text)]
        for ct in class_texts:
            for m in RE_TW_TEXT.finditer(ct):
                sizes["tw:text-" + m.group(1)] += 1
                token_use["字号"] += 1
            for m in RE_TW_ROUNDED.finditer(ct):
                radii["tw:" + m.group(1)] += 1
                token_use["圆角"] += 1
            for m in RE_TW_SHADOW.finditer(ct):
                if not m.group(1).endswith("none"):
                    shadows["tw:" + m.group(1)] += 1
                token_use["阴影"] += 1
        for m in RE_TW_ARB_TEXT.finditer(text):
            sizes[m.group(1)] += 1
            literal_use["字号"] += 1
            mm = re.fullmatch(r"(\d*\.?\d+)(px|rem|em)", m.group(1))
            if mm and mm.group(2) != "em" and _to_px(mm.group(1), mm.group(2)) < 12:
                tiny_fonts.append((rel, lines.line_of(m.start()), m.group(1)))
        for m in RE_TW_ARB_SPACE.finditer(text):
            mm = re.fullmatch(r"(-?\d*\.?\d+)(px|rem)", m.group(1))
            px = abs(_to_px(mm.group(1), mm.group(2)))
            key = "%gpx" % round(px, 1)
            spacing[key] += 1
            literal_use["间距"] += 1
            if px > 2 and abs(px / 4.0 - round(px / 4.0)) > 1e-6:
                offgrid[key] += 1
        for m in RE_TW_ARB_ROUNDED.finditer(text):
            radii[m.group(1)] += 1
            literal_use["圆角"] += 1
        for m in RE_TW_ARB_SHADOW.finditer(text):
            shadows[m.group(1)] += 1
            literal_use["阴影"] += 1

        # 底线
        if ":focus-visible" in text or "focus-visible:" in text:
            has_focus_visible = True
        if G_MOTION.search(text):
            has_motion = True
        if "prefers-reduced-motion" in text or "motion-reduce:" in text or "motion-safe:" in text:
            has_reduced_motion = True
        important += len(G_IMPORTANT.findall(text))
        for m in G_OUTLINE.finditer(text):
            add_hit("outline", rel, lines, m.start())
        for m in G_ZOOM.finditer(text):
            add_hit("zoom", rel, lines, m.start())
        for m in G_HTML.finditer(text):
            add_hit("html", rel, lines, m.start())
        for m in G_TAG.finditer(text):
            kind, tag = m.group(1).lower(), m.group(0).lower()
            if kind == "img":
                if not A_ALT.search(tag):
                    add_hit("img_alt", rel, lines, m.start())
            elif kind == "a":
                if A_BLANK.search(tag) and "noopener" not in tag and "noreferrer" not in tag:
                    add_hit("blank", rel, lines, m.start())
            elif "integrity" not in tag:
                if kind == "script" and A_SRC_EXT.search(tag):
                    add_hit("ext_res", rel, lines, m.start())
                elif kind == "link" and A_REL_CSS.search(tag) and A_HREF_EXT.search(tag):
                    add_hit("ext_res", rel, lines, m.start())

    skipped = walk_skipped + unreadable
    families_n = len(families)
    result = {
        "scanned_files": scanned,
        "skipped": [{"path": p, "reason": r} for p, r in skipped[:50]],
        "colors": {"distinct": len(colors), "level": _level(len(colors), 12, 24),
                   "top": colors.most_common(args.top), "in_token_definitions": len(token_colors)},
        "font_sizes": {"distinct": len(sizes), "level": _level(len(sizes), 7, 10), "top": sizes.most_common(args.top)},
        "font_families": {"distinct": families_n, "level": _level(families_n, 3, 4), "top": families.most_common(args.top)},
        "spacing": {"distinct": len(spacing), "off_grid": offgrid.most_common(args.top),
                    "off_grid_distinct": len(offgrid), "level": _level(len(offgrid), 0, 5),
                    "top": spacing.most_common(args.top)},
        "radii": {"distinct": len(radii), "level": _level(len(radii), 4, 6), "top": radii.most_common(args.top)},
        "shadows": {"distinct": len(shadows), "level": _level(len(shadows), 3, 5), "top": shadows.most_common(args.top)},
        "durations": {"distinct": len(durations), "level": _level(len(durations), 4, 6), "top": durations.most_common(args.top)},
        "z_index": {"distinct": len(zidx), "level": _level(len(zidx), 6, 10), "top": zidx.most_common(args.top)},
        "token_usage": {k: {"var": token_use[k], "literal": literal_use[k]}
                        for k in sorted(set(token_use) | set(literal_use))},
        "important": important,
        "guardrails": {
            "outline_removed": len(hits["outline"]),
            "has_focus_visible": has_focus_visible,
            "zoom_blocked": len(hits["zoom"]),
            "html_injection_points": len(hits["html"]),
            "img_without_alt": len(hits["img_alt"]),
            "blank_without_rel": len(hits["blank"]),
            "external_resources_without_sri": len(hits["ext_res"]),
            "motion_without_reduced_motion": bool(has_motion and not has_reduced_motion),
            "tiny_font_sizes": len(tiny_fonts),
        },
        "hits": {k: [{"file": f, "line": ln, "snippet": sn} for f, ln, sn in v[:args.top * 3]]
                 for k, v in hits.items()},
    }
    p0 = (
        (len(hits["outline"]) > 0 and not has_focus_visible)
        or len(hits["zoom"]) > 0
        or (has_motion and not has_reduced_motion)
    )
    result["has_p0"] = bool(p0)

    if args.json:
        print(_printable(json.dumps(result, ensure_ascii=False, indent=2)))
    else:
        _print_audit(result, hits, tiny_fonts, args.top)
    return 1 if (args.strict and p0) else 0


def _fmt_top(pairs):
    return "   ".join("%s ×%d" % (v, n) for v, n in pairs) if pairs else "（无）"


def _print_audit(r, hits, tiny_fonts, top):
    out = []
    w = out.append
    w("意在笔先 · 样式审计（启发式统计，用于发现线索，最终以人工审查为准）")
    w("扫描 %d 个文件%s" % (r["scanned_files"], "，跳过 %d 个" % len(r["skipped"]) if r["skipped"] else ""))
    for s in r["skipped"][:5]:
        w("  跳过：%s（%s）" % (s["path"], s["reason"]))
    w("")
    c = r["colors"]
    w("【随类赋彩】颜色")
    w("  写死的颜色值 %d 种（建议 ≤ 12）→ %s；token 定义里另有 %d 种" % (c["distinct"], c["level"], c["in_token_definitions"]))
    w("    " + _fmt_top(c["top"]))
    w("")
    w("【骨法用笔】字体与间距")
    f = r["font_sizes"]
    w("  字号 %d 种（建议 ≤ 7）→ %s" % (f["distinct"], f["level"]))
    w("    " + _fmt_top(f["top"]))
    ff = r["font_families"]
    w("  字体族 %d 种（建议 ≤ 3）→ %s" % (ff["distinct"], ff["level"]))
    w("    " + _fmt_top(ff["top"]))
    sp = r["spacing"]
    w("  间距值 %d 种，其中 %d 种不在 4px 网格上 → %s" % (sp["distinct"], sp["off_grid_distinct"], sp["level"]))
    if sp["off_grid"]:
        w("    不在网格上：" + _fmt_top(sp["off_grid"]))
    w("")
    w("【气韵生动】质感与节奏")
    for key, label, adv in (("radii", "圆角", "≤ 4"), ("shadows", "阴影", "≤ 3"),
                            ("durations", "动效时长", "≤ 4"), ("z_index", "z-index", "≤ 6")):
        x = r[key]
        w("  %s %d 种（建议 %s）→ %s" % (label, x["distinct"], adv, x["level"]))
        if x["top"]:
            w("    " + _fmt_top(x["top"]))
    if r["important"]:
        w("  !important 共 %d 处（多了说明样式体系在打架）" % r["important"])
    w("")
    w("【一画】token 使用情况（var() 或 Tailwind 刻度类 / 写死的数值）")
    for k, v in r["token_usage"].items():
        total = v["var"] + v["literal"]
        pct = 100.0 * v["var"] / total if total else 0.0
        w("  %s：%d / %d（%.0f%% 使用 token）" % (k, v["var"], v["literal"], pct))
    w("")
    w("【底线】")
    g = r["guardrails"]

    def show(kind):
        for f_, ln, sn in hits[kind][:top]:
            w("      %s:%d  %s" % (f_, ln, sn))

    if g["outline_removed"]:
        sev = "P0：项目中没有 :focus-visible，键盘用户看不到焦点" if not g["has_focus_visible"] else \
            "请确认每处都有 :focus-visible 替代样式"
        w("  [!] 去掉焦点轮廓 %d 处 —— %s" % (g["outline_removed"], sev))
        show("outline")
    else:
        w("  [ok] 没有发现去掉焦点轮廓的写法")
    if g["zoom_blocked"]:
        w("  [!] 禁止页面缩放 %d 处 —— P0：低视力用户无法放大" % g["zoom_blocked"])
        show("zoom")
    else:
        w("  [ok] 没有禁止页面缩放")
    if g["motion_without_reduced_motion"]:
        w("  [!] 有动画，但项目中没有 prefers-reduced-motion 处理 —— P0：可能引起前庭不适")
    else:
        w("  [ok] 动效与减少动效设置：未发现问题")
    if g["html_injection_points"]:
        w("  [!] innerHTML 一类写法 %d 处 —— 确认内容来自可信来源或已清洗（XSS 风险）" % g["html_injection_points"])
        show("html")
    if g["img_without_alt"]:
        w("  [!] 缺少 alt 的 <img> %d 处（装饰图请写 alt=\"\"）" % g["img_without_alt"])
        show("img_alt")
    if g["external_resources_without_sri"]:
        w("  [!] 外部脚本或样式表缺少 integrity（SRI）%d 处 —— 建议自托管或加 SRI" % g["external_resources_without_sri"])
        show("ext_res")
    if g["blank_without_rel"]:
        w("  [建议] target=\"_blank\" 的链接未写 rel=\"noopener noreferrer\" %d 处" % g["blank_without_rel"])
        show("blank")
    if tiny_fonts:
        w("  [!] 小于 12px 的字号 %d 处" % len(tiny_fonts))
        for f_, ln, v in tiny_fonts[:top]:
            w("      %s:%d  %s" % (f_, ln, v))
    w("")
    w("对比度需要结合实际背景判断，请对关键的文字与背景组合运行：aesthetics.py contrast 前景色 背景色")
    print(_printable("\n".join(out)))


# ───────────────────────── 查工单 ─────────────────────────

CARD = [
    ("开头", ["页面", "走哪条路", "用户原话", "用户词汇"]),
    ("第 1 步 相地", ["地形", "原物", "抄下来的"]),
    ("第 2 步 立意", ["一句话立意", "没问出口的担心", "第一反应", "这头", "那头", "一转", "作品里的名词", "空格句", "用什么演",
                  "反证一 换一个", "反证二 反过来", "反证三 指得出", "反证四 换一家", "反证五 换个主题", "复述", "成功标准", "假设"]),
    ("第 3 步 定格", ["情绪词", "格调", "参数", "借景", "必须有", "绝不要"]),
    ("第 4 步 经营位置", ["主角", "动词到版面", "哑的那头在哪", "谁来推", "停在哪", "静止稿"]),
    ("第 5 步 骨法用笔", ["间距", "字号", "对齐线"]),
    ("第 6 步 随类赋彩", ["颜色", "最亮的一处", "对比度"]),
    ("第 7 步 气韵生动", ["动效", "状态", "文案"]),
    ("第 8 步 镕裁与品鉴", ["第一轮", "第二轮", "最后一轮", "试过的尺寸", "试过的操作", "底线", "对照", "没做的"]),
]
MAX_CARD_BYTES = 512 * 1024
RE_CARD_FIELD = re.compile(r"^\s{0,3}[-*+]\s+([^：:\n]{1,24})[：:]\s*(.*)$")
RE_CARD_HINT = re.compile(r"^（[^（）]*）")


def _squash(text):
    return re.sub(r"[\s*]+", "", text)


def parse_card(text):
    """工单 → {格名: 内容}。一格可以写好几行，遇到下一格或标题为止。"""
    known = dict((_squash(n), n) for _, names in CARD for n in names)
    got, cur = {}, None
    for line in text.replace("\r\n", "\n").split("\n"):
        if re.match(r"\s{0,3}#{1,6}\s", line) or line.strip() == "---":
            cur = None
            continue
        m = RE_CARD_FIELD.match(line)
        name = known.get(_squash(m.group(1))) if m else None
        if name:
            cur = name
            got[cur] = m.group(2).strip().lstrip("*").strip()
        elif cur:
            got[cur] = (got[cur] + "\n" + line.strip()).strip()
    # 模板里括号中的说明不算内容
    return dict((k, RE_CARD_HINT.sub("", v).strip()) for k, v in got.items())


def _blank(v):
    return not v or "【】" in _squash(v) or v.upper() in ("TODO", "TBD", "待填", "待定", "…", "……")


def _items(v):
    parts = [p.strip(" \t。.！!“”\"'「」") for p in re.split(r"[、，,；;/／\n]+", v)]
    return [p for p in parts if p]


def _none(v):
    return v.strip(" 。.") in ("无", "没有")


def _check_reading(f):
    bad, note = [], []
    first = _items(f["第一反应"])
    if first and len(first) < 3:
        bad.append("「第一反应」只写了 %d 个，要三个：最先想到的，谁都会画的" % len(first))
    if f["这头"] and _squash(f["这头"]) == _squash(f["那头"]):
        bad.append("「这头」和「那头」是同一句话，没找出相反的一对 → 重找两头")
    if f["一转"] and not re.search(r"忽然|慢慢|来回|不转|并存", f["一转"]):
        bad.append("「一转」要从忽然、慢慢、来回、不转里选一个")
    if f["空格句"] and len(_squash(f["空格句"])) < 8:
        bad.append("「空格句」太短，看不出谁对谁做了什么")
    if not _none(f["作品里的名词"]):
        left = [n for n in _items(f["作品里的名词"]) if n in f["空格句"]]
        if left:
            bad.append("「空格句」里还留着作品的东西：%s → 换成它起的作用，再写一遍" % "、".join(left))
    for name in CARD[2][1]:
        v = f[name]
        if not v or not name.startswith("反证"):
            continue
        if v.startswith("没过"):
            if "五" in name:
                bad.append("「%s」没过 → 手里拿的还是东西，不是关系，重写空格句" % name)
            else:
                bad.append("「%s」没过 → 换一对两头；怎么换都不对，回第 1 步重看原物" % name)
        elif not v.startswith("过"):
            bad.append("「%s」没写清是过还是没过" % name)
        elif len(_squash(v)) < 7:
            bad.append("「%s」只写了过，没写凭什么" % name)
    same = [x for x in first if len(x) > 1 and x in f["用什么演"]]
    if same:
        note.append("「用什么演」里又出现了第一反应：%s。除非他明说就要这个，不然换掉" % "、".join(same))
    return bad, note


def _check_mood(f):
    n = len(_items(f["情绪词"]))
    return ([] if n in (0, 3) else ["「情绪词」写了 %d 个，要正好三个" % n]), []


def _check_type(f):
    if not f["字号"]:
        return [], []
    sizes = set(re.findall(r"(\d+(?:\.\d+)?)\s*px", f["字号"], re.I))
    if not sizes:
        return ["「字号」没有写出带 px 的数"], []
    return (["「字号」有 %d 种，最多 6 种" % len(sizes)] if len(sizes) > 6 else []), []


def _check_colour(f):
    if not f["对比度"]:
        return [], []
    nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*[:：]\s*1(?!\d)", f["对比度"])]
    if not nums:
        return ["「对比度」没有算出来的数（可以用 aesthetics.py contrast 前景 背景）"], []
    low = min(nums)
    if low < 3:
        return ["「对比度」最低只有 %.1f:1，低于 3:1，谁都不能用" % low], []
    return [], (["「对比度」最低 %.1f:1，只能给大字、图标和边框用；正文要 4.5:1" % low] if low < 4.5 else [])


def _check_look(f):
    bad, note = [], []
    for name in ("第一轮", "第二轮"):
        if f[name].startswith("没做"):
            bad.append("「%s」没做。写完代码只算走了一半，打开看一遍再来" % name)
        elif f[name].startswith("没法看"):
            note.append("「%s」没看到图，交付时要直说" % name)
    if not f["试过的尺寸"] or not f["对照"]:
        return bad, note
    widths = [int(x) for x in re.findall(r"(?<![\d.])(\d{3,4})(?!\d)", f["试过的尺寸"])]
    if not [w for w in widths if w <= 480]:
        note.append("「试过的尺寸」里没有手机的宽度，交付时要直说")
    if not [w for w in widths if w >= 1024]:
        note.append("「试过的尺寸」里没有电脑的宽度，交付时要直说")
    lost = [w for w in _items(f["情绪词"]) if w not in f["对照"]]
    if lost:
        bad.append("「对照」里找不到：%s → 用户要的这一点还没落到页面上，回第 3 步往下查" % "、".join(lost))
    return bad, note


CARD_CHECKS = {2: _check_reading, 3: _check_mood, 5: _check_type, 6: _check_colour, 8: _check_look}


def cmd_card(args):
    p = args.path
    if _is_link(p) or not os.path.isfile(p):
        raise ValueError("找不到这张工单（或者它是个链接）：%s" % _printable(p))
    if os.path.getsize(p) > MAX_CARD_BYTES:
        raise ValueError("文件太大，不像一张工单")
    with open(p, encoding="utf-8-sig", errors="replace") as fh:
        got = parse_card(fh.read())
    if not got:
        raise ValueError("里面没有认得的格子；工单要从 assets/intent-brief.md 复制")
    for _, names in CARD:
        for n in names:
            got[n] = "" if _blank(got.get(n, "")) else got[n]
    out, stop, unsure = [], None, []
    for i, (title, names) in enumerate(CARD):
        empty = [n for n in names if not got[n]]
        if i and len(empty) == len(names):
            out.append("%s　　还没走到" % title)
            stop = "接着走%s。" % title
            break
        bad, note = CARD_CHECKS[i](got) if i in CARD_CHECKS else ([], [])
        if i < 8:
            bad += ["「%s」写着没做，这一格不能跳" % n for n in names if got[n].startswith("没做")]
        # 有一道反证没过，就先回头重读，不催着把后面的格子凑满
        if empty and not any("」没过 →" in b for b in bad):
            bad.append("还空着：%s；没有就写“无”，没把握就写“不确定”" % "".join("「%s」" % n for n in empty))
        unsure += [n for n in names if "不确定" in got[n]]
        out.append("%s　　%s" % (title, "没过" if bad else "过"))
        out += ["  · " + b for b in bad] + ["  · 留意：" + n for n in note]
        if bad:
            stop = "先把%s补好，后面的先不看。" % title
            break
    failed = stop is not None and stop.startswith("先把")
    if unsure:
        out.append("写了不确定的：%s。交付时要说出来。" % "、".join("「%s」" % n for n in unsure))
    out.append(stop or "八步的格子都齐了。这里查不出好不好看，最后还是要打开看。")
    print(_printable("\n".join(out)))
    return 1 if failed or (args.done and stop) else 0


# ───────────────────────── 入口 ─────────────────────────

def build_parser():
    ap = argparse.ArgumentParser(
        prog="aesthetics.py",
        description="意在笔先 · 查工单、色板、字阶、对比度与样式审计（只读，不联网）",
    )
    sub = ap.add_subparsers(dest="cmd")

    c = sub.add_parser("contrast", help="计算 WCAG 2 对比度")
    c.add_argument("fg", help="前景色，如 '#6b7280'、6b7280、rgb(107,114,128)、oklch(0.55 0.02 260)")
    c.add_argument("bg", help="背景色")
    c.add_argument("--require", type=float, default=None, help="要求的最低对比度；不达标时退出码为 1")
    c.set_defaults(func=cmd_contrast)

    p = sub.add_parser("palette", help="生成中性色阶、主色色阶与通过对比度校验的角色变量")
    p.add_argument("--seed", required=True, help="主色（品牌色），如 '#3b5bdb'")
    p.add_argument("--format", choices=["css", "json"], default="css")
    p.add_argument("--neutral-chroma", type=float, default=None, help="中性色的彩度（0–0.05），默认按主色自动取")
    p.set_defaults(func=cmd_palette)

    s = sub.add_parser("scale", help="生成音程字阶与对齐 4px 网格的行高")
    s.add_argument("--base", type=float, default=16.0, help="正文字号（px），默认 16")
    s.add_argument("--ratio", default="major-third", help="、".join(RATIOS) + "，或一个数字")
    s.add_argument("--up", type=int, default=5, help="向上几级（最多 8）")
    s.add_argument("--down", type=int, default=2, help="向下几级（最多 3）")
    s.add_argument("--cjk", action="store_true", help="中文正文行高（1.75）")
    s.set_defaults(func=cmd_scale)

    a = sub.add_parser("audit", help="统计样式的种类数（杂度），并查找可达性与安全问题（只读）")
    a.add_argument("paths", nargs="+", help="要扫描的文件或目录")
    a.add_argument("--json", action="store_true", help="输出 JSON")
    a.add_argument("--top", type=int, default=8, help="每类显示前几项")
    a.add_argument("--max-files", type=int, default=5000, help="最多扫描的文件数")
    a.add_argument("--strict", action="store_true", help="发现 P0 问题时退出码为 1（用于 CI）")
    a.set_defaults(func=cmd_audit)

    k = sub.add_parser("card", help="查工单走到哪一步、差哪一格、退回哪里（只读）")
    k.add_argument("path", help="填写中的工单（由 assets/intent-brief.md 复制而来）")
    k.add_argument("--done", action="store_true", help="要求八步全部走完；没走完时退出码为 1")
    k.set_defaults(func=cmd_card)
    return ap


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = build_parser()
    args = ap.parse_args(argv)
    if not getattr(args, "func", None):
        ap.print_help()
        return 2
    try:
        return args.func(args)
    except ValueError as exc:
        print("错误：%s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

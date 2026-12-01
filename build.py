#!/usr/bin/env python3
"""
Kernel-space profile README — asset generator.

Edit the CONFIG block, then run:
    pip install fonttools brotli
    python build.py
Animated SVGs are written to ./assets. IBM Plex Mono + IBM Plex Sans Condensed
(OFL) are subset to the glyphs used and embedded, so the panels render the same
everywhere GitHub shows them.
"""
import base64, html, io, math, os, re, sys

from fontTools import subset
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")
FONT_DIR = os.environ.get("FONT_DIR", os.path.join(HERE, "fonts"))

# ═══════════════════════════════ CONFIG ═══════════════════════════════
NAME_1, NAME_2 = "SHAMISKA", "DARSHANA"
INITIALS = "K.M."
PRIVATE = {"BUCKUP"}   # memory-map titles that get a "private" tag
SITE = "shamid.me"
TAGLINE = "SYSTEMS  ·  EMBEDDED  ·  KERNELS"
ROLE = "Embedded & Systems Engineer"
ROLE_LINES = ["Kernels, microkernels & bare metal.", "Now: multicore isolation on seL4."]
UART_TEXT = "SHAMISKA "          # bytes drawn as a real 8N1 UART waveform

# boot log: list of segments (text, style) — styles: t=timestamp, k=keyword, o=ok, n=normal, d=dim
BOOT = [
    [("U-Boot 2026.01", "k"), ("  (aarch64)", "d")],
    [("DRAM:  ", "n"), ("1 GiB", "k")],
    [("ELF-loader: ", "n"), ("loading kernel image...", "d")],
    [("[ 0.000] ", "t"), ("seL4: ", "k"), ("booting 4 cores", "n")],
    [("[ 0.003] ", "t"), ("cap: ", "k"), ("root CNode ready", "n")],
    [("[ 0.006] ", "t"), ("ipc: ", "k"), ("endpoints online", "n")],
    [("[ 0.009] ", "t"), ("sched: ", "k"), ("domains 0-3 ", "n"), ("[ OK ]", "o")],
    [("[ 0.012] ", "t"), ("isolate: ", "k"), ("no cross-core noise ", "n"), ("[ OK ]", "o")],
    [("[ 0.015] ", "t"), ("drv: ", "k"), ("gpio uart i2c spi ", "n"), ("[ OK ]", "o")],
    [("[ 0.019] ", "t"), ("mount: ", "k"), ("/dev/curiosity on /", "n")],
    [("[ 0.024] ", "t"), ("init: ", "k"), ("started shamiska.service", "n")],
    [("", "n")],
    [("shamiska@kernel", "o"), (":", "n"), ("~", "k"), ("$ ", "n")],
]

RINGS = [  # outside -> in : (title, tag, line1, line2)
    ("USER SPACE", "EL0 · RING 3", "Python · OpenCV · ML pipelines", "tooling, dashboards, the visible bits"),
    ("SERVICES & DRIVERS", "USER-LEVEL SERVERS", "Linux · device drivers · networking", "CMake cross-builds, hostapd, sockets"),
    ("KERNEL", "EL1 · RING 0", "scheduling · memory · syscalls · IPC", "isolation, concurrency, the hot paths"),
    ("SILICON", "BARE METAL", "aarch64 · Raspberry Pi · GPIO · UART", "sensors, timers, interrupts"),
]

PINS_LEFT = [  # pins 1..8, top to bottom: (name, type, function)
    ("VCC", "P", "Curiosity, unregulated"),
    ("C", "IO", "Bare metal & firmware"),
    ("CPP", "IO", "Real-time backends"),
    ("SEL4", "I", "Microkernels, verified"),
    ("LINUX", "IO", "Kernel & userland"),
    ("RPI", "O", "aarch64 edge target"),
    ("GPIO", "IO", "pigpio, sensors, actuators"),
    ("GND", "P", "Stays grounded"),
]
PINS_RIGHT = [  # pins 16..9, top to bottom
    ("UART", "IO", "Console @ 115200 8N1"),
    ("CMAKE", "I", "Cross builds, toolchains"),
    ("OPENCV", "I", "Real-time vision"),
    ("DSP", "I", "Signal processing"),
    ("NET", "IO", "hostapd, sockets, Crow"),
    ("PY", "IO", "Tooling & ML"),
    ("GIT", "IO", "Version control"),
    ("RUST", "IO", "Memory-safe systems"),
]

# memory map, high -> low address: (kind, height, label, title, lines, tags, addr_at_top)
MEMMAP = [
    ("kernel", 104, "KERNEL SPACE", "SEL4_FYP",
     ["Performance Isolation for Multicore seL4 — final-year",
      "research on stopping one core's workload from slowing another."],
     ["seL4", "C", "multicore", "aarch64"], "0xFFFF_FFFF_FFFF_FFFF"),
    ("hole", 30, "", "", ["non-canonical hole — nothing lives here"], [], "0xFFFF_0000_0000_0000"),
    ("stack", 50, "[stack] ↓", "LEARNING",
     ["push(): OS internals, coursework, labs.  pop(): daily."], [], "0x0000_FFFF_FFFF_FFFF"),
    ("next", 62, "[heap] ↑", "malloc(next_project)",
     ["Kernels, drivers, firmware, RTOS — open to collaboration."], [], None),
    ("data", 94, ".data", "BUCKUP",
     ["Task app that pays you in stories: a nightly batch job turns",
      "each day's tasks into a personalised audio episode at 6 AM."],
     ["React", "TypeScript", "Supabase", "Fish Speech"], "0x0000_0000_0060_0000"),
    ("text", 94, ".text", "DRIVORA_BRAIN",
     ["ADAS on a Raspberry Pi 3: real-time C++ backend for lane",
      "departure, front collision, blind-spot & COG modules."],
     ["C++", "Crow", "OpenCV", "pigpio"], "0x0000_0000_0040_0000"),
    ("null", 30, "", "", ["NULL guard — never dereferenced"], [], "0x0000_0000_0001_0000"),
]
# ═══════════════════════════════════════════════════════════════════════

PAPER, PAPER2, PAPER3 = "#F2EEE3", "#E9E2D2", "#DED3BC"
INK, MUTED, RULE = "#16140F", "#6E6656", "#CDC3AE"
ACCENT, ACC_T = "#FF4A1C", "#F8CDBD"
BODY, LEAD, LEAD2 = "#1B1915", "#BDB6A5", "#8F8775"
SCOPE_BG, SCOPE_BAR, SCOPE_GRID = "#10130E", "#1A211C", "#22302A"
PHOS, PHOS_DIM, AMBER, WHITE = "#A6FFBE", "#5F9C70", "#FFC46B", "#E8F2EA"

FACES = [
    ("PlexMono", 400, "ibm-plex-mono-latin-400-normal.woff2"),
    ("PlexMono", 600, "ibm-plex-mono-latin-600-normal.woff2"),
    ("PlexCond", 400, "ibm-plex-sans-condensed-latin-400-normal.woff2"),
    ("PlexCond", 600, "ibm-plex-sans-condensed-latin-600-normal.woff2"),
    ("PlexCond", 700, "ibm-plex-sans-condensed-latin-700-normal.woff2"),
]
W, X0, X1 = 880, 36, 844


def esc(s):
    return html.escape(s, quote=True)


def find_font(fname):
    for root, _, files in os.walk(FONT_DIR):
        if fname in files:
            return os.path.join(root, fname)
    sys.exit(f"font {fname} not found under {FONT_DIR}")


def font_css(text):
    chars = "".join(sorted(set(text + " ")))
    rules = []
    for fam, wt, fname in FACES:
        opts = subset.Options()
        opts.flavor = "woff2"
        opts.layout_features = ["kern"]
        opts.name_IDs = []
        opts.notdef_outline = False
        f = TTFont(find_font(fname))
        sub = subset.Subsetter(opts)
        sub.populate(text=chars)
        sub.subset(f)
        buf = io.BytesIO()
        f.flavor = "woff2"
        f.save(buf)
        rules.append(f"@font-face{{font-family:{fam};font-weight:{wt};src:url(data:font/woff2;base64,"
                     f"{base64.b64encode(buf.getvalue()).decode()}) format('woff2')}}")
    return "".join(rules)


BASE_CSS = f"""
text{{white-space:pre}}
.m{{font-family:PlexMono,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}}
.c{{font-family:PlexCond,'Arial Narrow','Helvetica Neue',Arial,sans-serif}}
.b{{font-weight:700}}.s{{font-weight:600}}
.ink{{fill:{INK}}}.mut{{fill:{MUTED}}}.acc{{fill:{ACCENT}}}.pap{{fill:{PAPER}}}.lead{{fill:{LEAD}}}
.spin{{transform-box:view-box;animation:spin 60s linear infinite}}
.spinr{{transform-box:view-box;animation:spin 90s linear infinite reverse}}
@keyframes spin{{to{{transform:rotate(360deg)}}}}
.blink{{animation:blink 1.1s steps(1) infinite}}
@keyframes blink{{0%{{opacity:1}}50%{{opacity:.12}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}}}
"""


def doc(h, body, css="", title="", paper=True):
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    bg = (f'<rect x=".75" y=".75" width="{W-1.5}" height="{h-1.5}" rx="6" fill="{PAPER}" stroke="{INK}" stroke-width="1.5"/>'
          f'<rect x="8" y="8" width="{W-16}" height="{h-16}" fill="url(#dots)"/>{crop_marks(h)}') if paper else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{h}" viewBox="0 0 {W} {h}" '
        f'role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>'
        f"<style>{font_css(text)}{BASE_CSS}{css}</style><defs>"
        f'<pattern id="dots" width="12" height="12" patternUnits="userSpaceOnUse">'
        f'<circle cx="1" cy="1" r=".8" fill="{RULE}" opacity=".55"/></pattern>'
        f'<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<line x1="0" y1="0" x2="0" y2="6" stroke="{MUTED}" stroke-width="1.2" opacity=".5"/></pattern>'
        f'<pattern id="hatchA" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<line x1="0" y1="0" x2="0" y2="6" stroke="{ACCENT}" stroke-width="1.4" opacity=".55"/></pattern>'
        f'<filter id="glow" x="-10%" y="-60%" width="120%" height="220%"><feGaussianBlur stdDeviation="1.4" result="b"/>'
        f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        f"</defs>{bg}{body}</svg>"
    )


def crop_marks(h):
    o, L, p = 14, 9, []
    for x, y, dx, dy in [(o, o, 1, 1), (W - o, o, -1, 1), (o, h - o, 1, -1), (W - o, h - o, -1, -1)]:
        p.append(f"M{x} {y+dy*L}V{y}H{x+dx*L}")
    return f'<path d="{"".join(p)}" fill="none" stroke="{MUTED}" stroke-width="1"/>'


def t(x, y, s, cls="m", size=11, anchor="start", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}" text-anchor="{anchor}" {extra}>{esc(s)}</text>'


def section(num, title, right):
    return (f'<rect x="{X0}" y="26" width="34" height="22" fill="{INK}"/>'
            + t(X0 + 17, 41.5, num, "m s pap", 12, "middle")
            + t(X0 + 46, 43, title, "c b ink", 19, extra='letter-spacing="1.6"')
            + t(X1, 42, right, "m mut", 10, "end", 'letter-spacing="1"')
            + f'<line x1="{X0}" y1="58" x2="{X1}" y2="58" stroke="{INK}" stroke-width="1.5"/>')


def chip_icon(x, y, s=18):
    p = [f'<rect x="{x}" y="{y}" width="{s}" height="{s}" rx="2" fill="{INK}"/>']
    for i in range(3):
        o = y + 4 + i * 5
        p.append(f'<path d="M{x-4} {o}h4M{x+s} {o}h4M{x+4+i*5} {y-4}v4M{x+4+i*5} {y+s}v4" stroke="{INK}" stroke-width="1.4"/>')
    p.append(f'<rect class="blink" x="{x+6}" y="{y+6}" width="{s-12}" height="{s-12}" fill="{ACCENT}"/>')
    return "".join(p)


# ═══════════════════════════════ HEADER ═══════════════════════════════
def uart_wave(text, x0, y_hi, y_lo, bit):
    """Real 8N1 frames: idle(high) x2, start(low), 8 data bits LSB first, stop(high)."""
    d, labels, grid = [f"M{x0} {y_hi}"], [], []
    x, level = x0, 1
    for ch in text:
        bits = [1, 1, 0] + [(ord(ch) >> i) & 1 for i in range(8)] + [1]
        labels.append((x + bit * 2, ord(ch), ch))
        for i, bv in enumerate(bits):
            if bv != level:
                d.append(f"H{x:.1f}V{y_hi if bv else y_lo}")
                level = bv
            if 3 <= i <= 10:
                grid.append(f"M{x:.1f} {y_hi-4}v{y_lo-y_hi+8}")
            x += bit
    d.append(f"H{x:.1f}")
    return "".join(d), labels, "".join(grid), x - x0


def header():
    h = 414
    b = []
    css = []
    b.append(chip_icon(40, 27, 16))
    b.append(t(72, 42, TAGLINE, "c b ink", 14, extra='letter-spacing="2.4"'))
    b.append(t(X1, 42, "ttyAMA0  ·  115200 8N1  ·  aarch64", "m mut", 10.5, "end", 'letter-spacing=".5"'))
    b.append(f'<line x1="{X0}" y1="58" x2="{X1}" y2="58" stroke="{INK}" stroke-width="2.6"/>'
             f'<line x1="{X0}" y1="63" x2="{X1}" y2="63" stroke="{INK}" stroke-width=".8"/>')

    # name block
    b.append(t(X0 + 2, 88, "$ whoami", "m mut", 9.5, extra='letter-spacing="1"'))
    b.append(f'<rect x="{X0+70}" y="76" width="{len(INITIALS)*7.2+14:.1f}" height="17" rx="2" fill="{ACCENT}"/>')
    b.append(t(X0 + 77, 88.5, INITIALS, "m s pap", 10.5, extra='letter-spacing="1"'))
    b.append(t(X0 - 3, 152, NAME_1, "c b ink", 74, extra='letter-spacing="-.5"'))
    b.append(t(X0 - 3, 216, NAME_2, "c b", 74, extra=f'fill="none" stroke="{INK}" stroke-width="1.3" letter-spacing="-.5"'))
    b.append(f'<rect class="grow" x="{X0+1}" y="230" width="56" height="3" fill="{ACCENT}"/>')
    b.append(t(X0, 262, ROLE, "c s ink", 21))
    for i, ln in enumerate(ROLE_LINES):
        b.append(t(X0, 287 + i * 18, ln, "m ink", 11.5))

    # console
    cx0, cy0, cx1, cy1 = 478, 78, X1, 318
    b.append(f'<rect x="{cx0}" y="{cy0}" width="{cx1-cx0}" height="{cy1-cy0}" rx="4" fill="{SCOPE_BG}"/>')
    b.append(f'<path d="M{cx0} {cy0+4}a4 4 0 0 1 4 -4H{cx1-4}a4 4 0 0 1 4 4V{cy0+22}H{cx0}Z" fill="{SCOPE_BAR}"/>')
    b.append(t(cx0 + 12, cy0 + 15, "UART0  —  /dev/ttyAMA0", "m", 9, extra=f'fill="{PHOS_DIM}" letter-spacing=".5"'))
    for j, (lab, dl) in enumerate([("RX", "0s"), ("TX", ".37s")]):
        lx = cx1 - 64 + j * 32
        b.append(f'<circle class="led" cx="{lx}" cy="{cy0+11}" r="3" fill="{PHOS}" style="animation-delay:{dl}"/>')
        b.append(t(lx + 7, cy0 + 14.5, lab, "m", 8.5, extra=f'fill="{PHOS_DIM}"'))
    colors = {"t": PHOS_DIM, "k": AMBER, "o": PHOS, "n": WHITE, "d": PHOS_DIM}
    T = 15.0
    ly0, lead = cy0 + 42, 15.4
    for i, segs in enumerate(BOOT):
        start = 0.4 + i * 0.42
        p = start / T * 100
        css.append(f"@keyframes l{i}{{0%,{p:.2f}%{{opacity:0}}{p+0.4:.2f}%,93%{{opacity:1}}97%,100%{{opacity:0}}}}"
                   f".l{i}{{animation:l{i} {T}s linear infinite}}")
        spans = "".join(f'<tspan fill="{colors[s]}">{esc(txt)}</tspan>' for txt, s in segs)
        b.append(f'<text class="m l{i}" x="{cx0+14}" y="{ly0+i*lead:.1f}" font-size="10">{spans}</text>')
    # cursor after prompt
    last = len(BOOT) - 1
    prompt_len = sum(len(x) for x, _ in BOOT[last])
    b.append(f'<g class="l{last}"><rect class="blink" x="{cx0+14+prompt_len*6.02:.1f}" y="{ly0+last*lead-9:.1f}" '
             f'width="6.5" height="11" fill="{PHOS}"/></g>')

    # UART strip
    sy, sh = 332, 58
    b.append(f'<rect x="{X0}" y="{sy}" width="{X1-X0}" height="{sh}" rx="3" fill="{SCOPE_BG}"/>')
    b.append(t(X0 + 14, sy + 27, "TX", "c b", 15, extra=f'fill="{PHOS}"'))
    b.append(t(X0 + 14, sy + 42, "8N1", "m", 8.5, extra=f'fill="{PHOS_DIM}"'))
    b.append(f'<line x1="{X0+52}" y1="{sy+8}" x2="{X0+52}" y2="{sy+sh-8}" stroke="{SCOPE_GRID}"/>')
    wx0 = X0 + 60
    b.append(f'<clipPath id="uc"><rect x="{wx0}" y="{sy}" width="{X1-wx0-6}" height="{sh}"/></clipPath>')
    bit = 6.6
    d, labels, grid, period = uart_wave(UART_TEXT * 3, wx0, sy + 24, sy + 46, bit)
    period /= 3
    g = [f'<path d="{grid}" stroke="{SCOPE_GRID}" stroke-width="1"/>',
         f'<path d="{d}" fill="none" stroke="{PHOS}" stroke-width="1.6" filter="url(#glow)"/>']
    for lx, code, ch in labels:
        g.append(t(lx, sy + 15, f"0x{code:02X} '{ch}'" if ch != " " else "0x20 ' '", "m", 8, extra=f'fill="{PHOS_DIM}"'))
    b.append(f'<g clip-path="url(#uc)"><g class="tx">{"".join(g)}</g></g>')
    css.append(f".tx{{animation:tx 12s linear infinite}}@keyframes tx{{to{{transform:translateX(-{period:.1f}px)}}}}")

    # footer row
    b.append(t(X0, 404, SITE, "m mut", 9, extra='letter-spacing="1"'))
    b.append(t(W / 2, 404, "PID 1  ·  STATE: R (running)", "m mut", 9, "middle", 'letter-spacing="1"'))
    b.append(t(X1, 404, "CLOSE TO THE METAL SINCE BOOT", "m mut", 9, "end", 'letter-spacing="1"'))
    css.append(f".led{{animation:led .74s steps(1) infinite}}@keyframes led{{0%{{opacity:1}}50%{{opacity:.15}}}}"
               f".grow{{transform-box:fill-box;transform-origin:left;animation:grow 3s ease-in-out infinite alternate}}"
               f"@keyframes grow{{from{{transform:scaleX(.3)}}to{{transform:scaleX(1)}}}}")
    return doc(h, "".join(b), "".join(css), f"{INITIALS} {NAME_1.title()} {NAME_2.title()}: {ROLE}. Boot log of a seL4 system and a live UART waveform.")


# ═══════════════════════════════ RINGS ═══════════════════════════════
def rings():
    h = 464
    b = [section("01", "PRIVILEGE STACK", "OUTSIDE → IN  ·  USER TO SILICON")]
    cx, cy = 236, 266
    R = [180, 134, 90, 46]
    fills = [PAPER2, PAPER3, ACC_T, INK]
    for r, f in zip(R, fills):
        b.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{f}" stroke="{INK}" stroke-width="1.3"/>')
    # rotating orbit marks
    for r, cls, da in [(172, "spin", "2 7"), (126, "spinr", "10 6"), (82, "spin", "1 4")]:
        b.append(f'<circle class="{cls}" style="transform-origin:{cx}px {cy}px" cx="{cx}" cy="{cy}" r="{r}" '
                 f'fill="none" stroke="{INK}" stroke-width="1" stroke-dasharray="{da}" opacity=".35"/>')
    names = ["USER", "SERVICES", "KERNEL"]
    for i, n in enumerate(names):
        y = cy - (R[i] + R[i + 1]) / 2 + 5
        b.append(f'<rect x="{cx-len(n)*4.6-6:.1f}" y="{y-11}" width="{len(n)*9.2+12:.1f}" height="15" fill="{fills[i]}"/>')
        b.append(t(cx, y, n, "c b ink", 12, "middle", 'letter-spacing="2"'))
    # silicon core: 4 cores
    b.append(t(cx, cy - 12, "SILICON", "c b pap", 11, "middle", 'letter-spacing="2"'))
    for k in range(4):
        b.append(f'<rect class="core" x="{cx-23+k*12}" y="{cy-2}" width="9" height="9" fill="{ACCENT}" style="animation-delay:{k*.4}s"/>')
    b.append(t(cx, cy + 22, "4x A53", "m", 8, "middle", f'fill="{LEAD2}"'))

    def pt(r, deg):
        a = math.radians(deg)
        return cx + r * math.cos(a), cy + r * math.sin(a)

    # syscall: user -> kernel -> back (left side)
    (ax, ay), (bx, by) = pt(178, 200), pt(50, 200)
    b.append(f'<path d="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}" stroke="{ACCENT}" stroke-width="1" stroke-dasharray="2 3" opacity=".6"/>')
    b.append(f'<circle r="4.5" fill="{ACCENT}" stroke="{PAPER}" stroke-width="1.2"><animateMotion dur="3.2s" repeatCount="indefinite" '
             f'keyPoints="0;1;1;0" keyTimes="0;.45;.55;1" calcMode="spline" keySplines=".5 0 .5 1;0 0 1 1;.5 0 .5 1" '
             f'path="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}"/></circle>')
    # IRQ: silicon -> services (right side)
    (ax, ay), (bx, by) = pt(50, -25), pt(150, -25)
    b.append(f'<path d="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}" stroke="{INK}" stroke-width="1" stroke-dasharray="2 3" opacity=".5"/>')
    b.append(f'<circle r="4" fill="{INK}" stroke="{PAPER}" stroke-width="1.2"><animateMotion dur="2.1s" begin=".6s" repeatCount="indefinite" '
             f'keyPoints="0;1" keyTimes="0;1" calcMode="spline" keySplines=".2 0 .4 1" path="M{ax:.1f} {ay:.1f}L{bx:.1f} {by:.1f}"/>'
             f'<animate attributeName="opacity" values="1;1;0" keyTimes="0;.8;1" dur="2.1s" begin=".6s" repeatCount="indefinite"/></circle>')
    # IPC: user -> kernel arc -> user (bottom)
    p1, p2, p3, p4 = pt(157, 65), pt(68, 65), pt(68, 115), pt(157, 115)
    ipc = (f"M{p1[0]:.1f} {p1[1]:.1f}L{p2[0]:.1f} {p2[1]:.1f}A68 68 0 0 1 {p3[0]:.1f} {p3[1]:.1f}L{p4[0]:.1f} {p4[1]:.1f}")
    b.append(f'<path d="{ipc}" fill="none" stroke="{ACCENT}" stroke-width="1" stroke-dasharray="2 3" opacity=".6"/>')
    b.append(f'<circle r="4" fill="{PAPER}" stroke="{ACCENT}" stroke-width="2"><animateMotion dur="3.6s" begin="1s" repeatCount="indefinite" path="{ipc}"/></circle>')

    # legend
    lx = 478
    ys = [96, 172, 248, 324]
    swatch = [PAPER2, PAPER3, ACC_T, INK]
    b.append(f'<rect x="{lx-16}" y="{ys[2]-14}" width="3" height="{ys[3]-ys[2]+50}" fill="{ACCENT}"/>')
    b.append(t(lx - 22, ys[2] + 52, "WHERE I LIVE", "m s acc", 8.5, "middle",
               f'transform="rotate(-90 {lx-22} {ys[2]+52})" letter-spacing="1.5"'))
    for (title, tag, l1, l2), y, sw in zip(RINGS, ys, swatch):
        b.append(f'<circle cx="{lx+6}" cy="{y-5}" r="6" fill="{sw}" stroke="{INK}" stroke-width="1"/>')
        b.append(t(lx + 20, y, title, "c b ink", 15, extra='letter-spacing=".8"'))
        b.append(t(X1, y - 1, tag, "m mut", 9, "end", 'letter-spacing="1"'))
        b.append(f'<line x1="{lx+20}" y1="{y+7}" x2="{X1}" y2="{y+7}" stroke="{RULE}" stroke-width="1"/>')
        b.append(t(lx + 20, y + 24, l1, "m ink", 10.5))
        b.append(t(lx + 20, y + 40, l2, "m mut", 10.5))
    ly = 418
    b.append(f'<circle cx="{lx+6}" cy="{ly-4}" r="4.5" fill="{ACCENT}"/>' + t(lx + 16, ly, "SYSCALL (trap)", "m mut", 9.5))
    b.append(f'<circle cx="{lx+132}" cy="{ly-4}" r="4" fill="{INK}"/>' + t(lx + 142, ly, "IRQ", "m mut", 9.5))
    b.append(f'<circle cx="{lx+192}" cy="{ly-4}" r="4" fill="{PAPER}" stroke="{ACCENT}" stroke-width="2"/>' + t(lx + 202, ly, "IPC via kernel", "m mut", 9.5))
    css = ".core{animation:core 1.6s steps(1) infinite;opacity:.2}@keyframes core{0%{opacity:1}25%{opacity:.2}}"
    return doc(h, "".join(b), css, "Privilege stack from user space to silicon, with animated syscall, IRQ and IPC")


# ═══════════════════════════ MICROKERNEL ═══════════════════════════
def microkernel():
    h = 492
    b = [section("02", "ARCHITECTURE", "MULTICORE  ·  PARTITIONED  ·  ISOLATED")]
    css = []
    gx = 132
    A0, A1, B0, B1 = gx, 556, 604, X1
    dy0, dy1 = 96, 268
    wall0, wall1 = A1 + 10, B0 - 10
    # domains
    for (x0, x1, lab) in [(A0, A1, "DOMAIN A  ·  CPU 0-1"), (B0, B1, "DOMAIN B  ·  CPU 2-3")]:
        b.append(f'<rect x="{x0}" y="{dy0}" width="{x1-x0}" height="{dy1-dy0}" rx="6" fill="{PAPER}" fill-opacity=".6" '
                 f'stroke="{INK}" stroke-width="1" stroke-dasharray="5 4"/>')
        b.append(t(x0 + 12, dy0 + 17, lab, "m s ink", 9.5, extra='letter-spacing=".8"'))
    # isolation wall
    b.append(f'<rect x="{wall0}" y="{dy0}" width="{wall1-wall0}" height="{dy1-dy0}" fill="url(#hatchA)" stroke="{ACCENT}" stroke-width="1"/>')
    b.append(t((wall0 + wall1) / 2 + 3, (dy0 + dy1) / 2, "ISOLATION", "m s acc", 8.5, "middle",
               f'transform="rotate(-90 {(wall0+wall1)/2+3} {(dy0+dy1)/2})" letter-spacing="2"'))
    b.append(t((wall0 + wall1) / 2, dy0 - 8, "NO INTERFERENCE", "m s acc", 8.5, "middle", 'letter-spacing="1"'))

    # components
    comps_A = [("APP", ["lane-detect", "perception"]), ("NET STACK", ["sockets", "Crow / JSON"]), ("DRIVER", ["camera · GPIO", "UART"])]
    comps_B = [("LINUX VM", ["guest OS", "legacy stack"]), ("FS", ["file server", "storage"])]
    by0, bh = 126, 86
    centers = {}

    def comp_row(x0, x1, comps, key):
        pad, gap = 14, 12
        bw = (x1 - x0 - 2 * pad - gap * (len(comps) - 1)) / len(comps)
        for i, (name, lines) in enumerate(comps):
            x = x0 + pad + i * (bw + gap)
            b.append(f'<rect x="{x:.1f}" y="{by0}" width="{bw:.1f}" height="{bh}" fill="{PAPER}" stroke="{INK}" stroke-width="1.3"/>')
            b.append(f'<rect x="{x:.1f}" y="{by0}" width="{bw:.1f}" height="21" fill="{INK}"/>')
            b.append(t(x + 9, by0 + 15, name, "c b pap", 12.5, extra='letter-spacing="1"'))
            b.append(f'<circle class="blink" cx="{x+bw-10:.1f}" cy="{by0+10.5}" r="2.6" fill="{ACCENT}" style="animation-delay:{i*.3+len(key)*.2:.1f}s"/>')
            for j, ln in enumerate(lines):
                b.append(t(x + 9, by0 + 42 + j * 17, ln, "m ink", 10))
            centers[f"{key}{i}"] = x + bw / 2
        return bw

    comp_row(A0, A1, comps_A, "A")
    comp_row(B0, B1, comps_B, "B")

    # mode boundary
    my = 284
    b.append(f'<line x1="{X0}" y1="{my}" x2="{X1}" y2="{my}" stroke="{INK}" stroke-width="1" stroke-dasharray="2 3"/>')
    b.append(t(X0, my - 8, "USER MODE", "m s ink", 9, extra='letter-spacing="1"'))
    b.append(t(X0, my - 20, "EL0", "m acc s", 9))
    b.append(t(X0, my + 18, "KERNEL MODE", "m s ink", 9, extra='letter-spacing="1"'))
    b.append(t(X0, my + 30, "EL1", "m acc s", 9))

    # kernel band
    ky0, ky1 = 296, 366
    b.append(f'<rect x="{gx}" y="{ky0}" width="{X1-gx}" height="{ky1-ky0}" rx="3" fill="{BODY}"/>')
    b.append(t(X1 - 14, ky0 + 22, "PRIVILEGED CORE", "m s acc", 9.5, "end", 'letter-spacing=".5"'))
    b.append(t(X1 - 14, ky0 + 38, "minimal TCB", "m lead", 9, "end"))

    # IPC paths through the kernel
    def ipc(a, z, depth, dur, begin):
        p = f"M{a:.1f} {by0+bh}V{depth}H{z:.1f}V{by0+bh}"
        b.append(f'<path d="{p}" fill="none" stroke="{LEAD2}" stroke-width="1" stroke-dasharray="2 3"/>')
        b.append(f'<circle r="4" fill="{ACCENT}" stroke="{PAPER}" stroke-width="1.2">'
                 f'<animateMotion dur="{dur}s" begin="{begin}s" repeatCount="indefinite" path="{p}"/></circle>')
    ipc(centers["A0"] - 10, centers["A1"] - 10, ky1 - 12, 3.0, 0)
    ipc(centers["A1"] + 10, centers["A2"] - 10, ky1 - 12, 3.6, 1.1)
    ipc(centers["B0"], centers["B1"], ky1 - 12, 3.2, .5)
    b.append(f'<rect x="{gx+6}" y="{ky0+5}" width="312" height="40" rx="2" fill="{BODY}"/>')
    b.append(t(gx + 14, ky0 + 21, "KERNEL", "c b pap", 16, extra='letter-spacing="1.2"'))
    b.append(t(gx + 14, ky0 + 37, "threads · IPC · capabilities · VSpace · scheduler", "m lead", 9.5))
    b.append(t(centers["A0"] + 14, by0 + bh + 16, "IPC", "m s acc", 8.5))
    b.append(t((wall0 + wall1) / 2, ky1 - 9, "IPC LANE", "m", 8, "middle", f'fill="{LEAD2}" letter-spacing="1"'))

    # blocked interference: dot hits the wall and bounces
    iy = dy1 - 18
    b.append(f'<circle r="3.5" fill="{INK}"><animateMotion dur="2.4s" repeatCount="indefinite" keyPoints="0;1;0" keyTimes="0;.5;1" '
             f'calcMode="spline" keySplines=".6 0 1 1;0 0 .4 1" path="M{A1-80} {iy}H{wall0-4}"/></circle>')
    b.append(f'<circle r="3.5" fill="{INK}"><animateMotion dur="2.4s" begin="1.2s" repeatCount="indefinite" keyPoints="0;1;0" keyTimes="0;.5;1" '
             f'calcMode="spline" keySplines=".6 0 1 1;0 0 .4 1" path="M{B0+70} {iy}H{wall1+4}"/></circle>')
    b.append(f'<circle class="hit" cx="{wall0}" cy="{iy}" r="7" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    b.append(f'<circle class="hit" style="animation-delay:1.2s" cx="{wall1}" cy="{iy}" r="7" fill="none" stroke="{ACCENT}" stroke-width="2"/>')
    b.append(t(A1 - 86, iy + 4, "cache/bus noise", "m mut", 8.5, "end"))
    css.append(".hit{transform-box:fill-box;transform-origin:center;animation:hit 2.4s ease-out infinite;opacity:0}"
               "@keyframes hit{0%,46%{opacity:0;transform:scale(.4)}50%{opacity:1;transform:scale(.6)}75%,100%{opacity:0;transform:scale(1.6)}}")

    # hardware
    hy0 = 382
    b.append(t(X0, hy0 + 22, "HARDWARE", "m s ink", 9, extra='letter-spacing="1"'))
    cores = [(A0, (A0 + A1) / 2 - 5), ((A0 + A1) / 2 + 5, A1), (B0, (B0 + B1) / 2 - 5), ((B0 + B1) / 2 + 5, B1)]
    for k, (x0, x1) in enumerate(cores):
        b.append(f'<rect x="{x0:.1f}" y="{hy0}" width="{x1-x0:.1f}" height="34" fill="{PAPER}" stroke="{INK}" stroke-width="1.3"/>')
        b.append(t(x0 + 10, hy0 + 21, f"CPU{k}", "m s ink", 10.5))
        bx0, bx1 = x0 + 52, x1 - 10
        b.append(f'<rect x="{bx0:.1f}" y="{hy0+12}" width="{bx1-bx0:.1f}" height="10" fill="{PAPER3}"/>')
        b.append(f'<rect class="u{k}" x="{bx0:.1f}" y="{hy0+12}" width="{bx1-bx0:.1f}" height="10" fill="{ACCENT if k < 2 else INK}"/>')
        seq = [[.35, .8, .55, .9, .4], [.6, .3, .85, .5, .7], [.5, .75, .4, .65, .85], [.8, .45, .6, .3, .7]][k]
        frames = "".join(f"{i*25}%{{transform:scaleX({v})}}" for i, v in enumerate(seq))
        css.append(f".u{k}{{transform-box:fill-box;transform-origin:left;animation:u{k} 4s ease-in-out infinite}}@keyframes u{k}{{{frames}}}")
    cy0 = hy0 + 44
    b.append(f'<rect x="{gx}" y="{cy0}" width="{X1-gx}" height="22" fill="{PAPER2}" stroke="{INK}" stroke-width="1.3"/>')
    b.append(f'<rect x="{wall0}" y="{cy0}" width="{wall1-wall0}" height="22" fill="url(#hatchA)"/>')
    b.append(t((A0 + A1) / 2, cy0 + 15, "L2 CACHE / DRAM  ·  PARTITION A", "m ink", 9.5, "middle", 'letter-spacing=".5"'))
    b.append(t((B0 + B1) / 2, cy0 + 15, "PARTITION B", "m ink", 9.5, "middle", 'letter-spacing=".5"'))
    return doc(h, "".join(b), "".join(css),
               "Kernel architecture: user-level drivers and services in two isolated domains, IPC through the kernel, four CPU cores")


# ═══════════════════════════════ PINOUT ═══════════════════════════════
def pinout():
    h = 486
    b = [section("03", "PIN CONFIGURATION", "TOP VIEW  ·  NOT TO SCALE")]
    cx0, cx1, top, pitch = 352, 528, 100, 38
    first = top + 30
    bot = first + 7 * pitch + 30
    for x, s, a in [(222, "FUNCTION", "end"), (234, "T", "middle"), (304, "PIN", "end"),
                    (576, "PIN", "start"), (648, "T", "middle"), (664, "FUNCTION", "start")]:
        b.append(t(x, 86, s, "m mut", 9, a, 'letter-spacing="1"'))
    css = """
.pl,.pr{animation:pin 2.6s cubic-bezier(.5,0,.5,1) infinite;opacity:0}
@keyframes pin{0%{transform:translateX(0);opacity:0}15%{opacity:1}70%{opacity:1}100%{transform:translateX(34px);opacity:0}}
.core{animation:core 1.6s steps(1) infinite;opacity:.18}@keyframes core{0%{opacity:1}25%{opacity:.18}}
"""
    for i, (name, typ, fn) in enumerate(PINS_LEFT):
        y = first + i * pitch
        b.append(f'<rect x="314" y="{y-5}" width="{cx0-310}" height="10" fill="{LEAD}" stroke="{INK}" stroke-width=".8"/>')
        b.append(f'<rect class="pl" x="314" y="{y-2}" width="8" height="4" fill="{ACCENT}" style="animation-delay:{-i*0.33:.2f}s"/>')
        b.append(t(304, y + 5, name, "c b ink", 15, "end", 'letter-spacing=".8"'))
        b.append(t(234, y + 4, typ, "m s acc", 9.5, "middle"))
        b.append(t(222, y + 4, fn, "m mut", 10.5, "end"))
    for i, (name, typ, fn) in enumerate(PINS_RIGHT):
        y = first + i * pitch
        b.append(f'<rect x="{cx1-4}" y="{y-5}" width="{566-cx1+4}" height="10" fill="{LEAD}" stroke="{INK}" stroke-width=".8"/>')
        b.append(f'<rect class="pr" x="{cx1}" y="{y-2}" width="8" height="4" fill="{ACCENT}" style="animation-delay:{-i*0.33-0.15:.2f}s"/>')
        b.append(t(576, y + 5, name, "c b ink", 15, "start", 'letter-spacing=".8"'))
        b.append(t(648, y + 4, typ, "m s acc", 9.5, "middle"))
        b.append(t(664, y + 4, fn, "m mut", 10.5, "start"))
    mid = (cx0 + cx1) / 2
    b.append(f'<rect x="{cx0}" y="{top}" width="{cx1-cx0}" height="{bot-top}" rx="5" fill="{BODY}"/>')
    for i in range(8):
        y = first + i * pitch
        b.append(t(cx0 + 10, y + 4, str(i + 1), "m lead", 9.5))
        b.append(t(cx1 - 10, y + 4, str(16 - i), "m lead", 9.5, "end"))
    b.append(f'<path d="M{mid-13} {top}A13 13 0 0 0 {mid+13} {top}Z" fill="{PAPER}"/>')
    b.append(f'<circle cx="{cx0+16}" cy="{top+16}" r="3.5" fill="none" stroke="{LEAD}" stroke-width="1"/>')
    # die: 2x2 cores
    dx, dy, cs = mid - 27, 176, 25
    b.append(f'<rect x="{dx-5}" y="{dy-5}" width="{2*cs+14}" height="{2*cs+14}" fill="none" stroke="#3A362E"/>')
    for k in range(4):
        x, y = dx + (k % 2) * (cs + 4), dy + (k // 2) * (cs + 4)
        b.append(f'<rect x="{x}" y="{y}" width="{cs}" height="{cs}" fill="none" stroke="{LEAD2}" stroke-width="1"/>')
        b.append(f'<rect class="core" x="{x+4}" y="{y+4}" width="{cs-8}" height="{cs-8}" fill="{ACCENT}" style="animation-delay:{[0,.4,1.2,.8][k]}s"/>')
    b.append(t(mid, 268, NAME_1, "c b pap", 22, "middle", 'letter-spacing="1"'))
    b.append(t(mid, 287, "LOW-LEVEL SoC", "m lead", 9.5, "middle", 'letter-spacing="3"'))
    b.append(f'<line x1="{cx0+30}" y1="302" x2="{cx1-30}" y2="302" stroke="#3A362E"/>')
    b.append(t(mid, 320, "4x CORE · aarch64", "m", 8.5, "middle", f'fill="{LEAD2}" letter-spacing="1"'))
    b.append(t(mid, 334, "DATE CODE 2612", "m", 8.5, "middle", f'fill="{LEAD2}" letter-spacing="1"'))
    b.append(f'<circle class="blink" cx="{cx1-18}" cy="{bot-16}" r="3.5" fill="{ACCENT}"/>')
    b.append(t(cx1 - 28, bot - 13, "ACT", "m", 8, "end", f'fill="{MUTED}"'))
    b.append(t(W / 2, h - 28, "T = TYPE     I: input     O: output     IO: bidirectional     P: power", "m mut", 9.5, "middle", 'letter-spacing=".5"'))
    return doc(h, "".join(b), css, "Pin configuration: low-level skills drawn as the pins of a 16-pin chip")


# ═══════════════════════════════ MEMMAP ═══════════════════════════════
def memmap():
    total = sum(r[1] for r in MEMMAP)
    top = 86
    h = top + total + 34
    b = [section("04", "MEMORY MAP", "PROJECTS  ·  HIGH → LOW ADDRESS")]
    css = []
    mx0, mx1 = 196, 356
    tx = 420
    y = top
    stops = []
    for kind, hh, label, title, lines, tags, addr in MEMMAP:
        y0, y1, ym = y, y + hh, y + hh / 2
        if kind == "kernel":
            fill, lc = BODY, PAPER
        elif kind in ("hole", "null"):
            fill, lc = "url(#hatch)", MUTED
        elif kind == "next":
            fill, lc = PAPER, ACCENT
        elif kind == "stack":
            fill, lc = PAPER2, INK
        else:
            fill, lc = PAPER3 if kind == "data" else PAPER2, INK
        b.append(f'<rect x="{mx0}" y="{y0}" width="{mx1-mx0}" height="{hh}" fill="{fill}" stroke="{INK}" stroke-width="1.2"/>')
        if kind == "next":
            b.append(f'<rect x="{mx0+4}" y="{y0+4}" width="{mx1-mx0-8}" height="{hh-8}" fill="none" stroke="{ACCENT}" '
                     f'stroke-width="1.4" stroke-dasharray="4 3" class="march"/>')
            b.append(f'<path class="heap" d="M{(mx0+mx1)/2} {y1-8}v-{hh-24}m-5 6l5 -6l5 6" fill="none" stroke="{ACCENT}" stroke-width="1.4"/>')
        if label:
            b.append(t(mx0 + 10, y0 + 16, label, "m s", 9.5, extra=f'fill="{lc}" letter-spacing=".5"'))
        if addr:
            b.append(t(mx0 - 8, y0 + 4, addr, "m mut", 9, "end"))
        # description
        if title:
            b.append(f'<path d="M{mx1+2} {ym}H{tx-12}" stroke="{RULE if kind!="kernel" else INK}" stroke-width="1"/>'
                     f'<circle cx="{tx-12}" cy="{ym}" r="2.5" fill="{INK}"/>')
            L = len(lines)
            bottom = 17 + L * 14.5 + 13 if tags else 17 + (L - 1) * 14.5 + 3
            ty = ym - (bottom + 12) / 2 + 12
            col = ACCENT if kind == "next" else INK
            b.append(t(tx, ty, title, "c b", 15.5, extra=f'fill="{col}" letter-spacing=".6"'))
            if title in PRIVATE:
                px = tx + len(title) * 9.4 + 10
                b.append(f'<rect x="{px:.1f}" y="{ty-11}" width="58" height="15" rx="7.5" fill="none" stroke="{ACCENT}" stroke-width="1.1"/>')
                b.append(f'<rect x="{px+9:.1f}" y="{ty-5}" width="7" height="6" rx="1" fill="{ACCENT}"/>'
                         f'<path d="M{px+10.5:.1f} {ty-5}v-2a2 2 0 0 1 4 0v2" fill="none" stroke="{ACCENT}" stroke-width="1.1"/>')
                b.append(t(px + 21, ty + 0.5, "private", "m s acc", 8.5))
            for j, ln in enumerate(lines):
                b.append(t(tx, ty + 17 + j * 14.5, ln, "m ink", 10))
            if tags:
                gx, gy = tx, ty + 17 + len(lines) * 14.5 - 2
                for tg in tags:
                    w = len(tg) * 5.9 + 12
                    b.append(f'<rect x="{gx:.1f}" y="{gy}" width="{w:.1f}" height="15" rx="2" fill="none" stroke="{INK}" stroke-width=".9"/>')
                    b.append(t(gx + 6, gy + 11, tg, "m ink", 9))
                    gx += w + 6
            if kind in ("kernel", "next", "data", "text"):
                stops.append((y0, y1))
        else:
            b.append(t(tx, ym + 4, lines[0], "m mut", 9.5))
        y = y1
    b.append(t(mx0 - 8, y + 4, "0x0000_0000_0000_0000", "m mut", 9, "end"))

    # PC pointer walking the map + region highlight
    T = 12.0
    order = [3, 2, 1, 0]  # text -> data -> next -> kernel (low to high)
    stops = [stops[i] for i in order]
    n = len(stops)
    kf, seg = [], 100 / n
    for i, (y0, y1) in enumerate(stops):
        ym = (y0 + y1) / 2
        a, z = i * seg, i * seg + seg * 0.82
        kf.append(f"{a:.1f}%,{z:.1f}%{{transform:translateY({ym:.1f}px)}}")
    kf.append(f"100%{{transform:translateY({(stops[0][0]+stops[0][1])/2:.1f}px)}}")
    css.append(f".pc{{animation:pc {T}s cubic-bezier(.6,0,.3,1) infinite}}@keyframes pc{{{''.join(kf)}}}")
    for i, (y0, y1) in enumerate(stops):
        a, z = i * seg, i * seg + seg * 0.82
        css.append(f".hl{i}{{animation:hl{i} {T}s linear infinite;opacity:0}}"
                   f"@keyframes hl{i}{{0%,{max(a-.1,0):.1f}%{{opacity:0}}{a+2:.1f}%,{z:.1f}%{{opacity:1}}{z+4:.1f}%,100%{{opacity:0}}}}")
        b.append(f'<rect class="hl{i}" x="{mx0-3}" y="{y0+1.5}" width="{mx1-mx0+6}" height="{y1-y0-3}" fill="none" stroke="{ACCENT}" stroke-width="3"/>')
    b.append(f'<g class="pc"><path d="M{mx1+4} 0l12 -7v14z" fill="{ACCENT}"/>'
             f'<rect x="{mx1+16}" y="-8" width="24" height="16" rx="2" fill="{ACCENT}"/>'
             f'{t(mx1+28, 4, "PC", "m s pap", 9.5, "middle")}</g>')
    return doc(h, "".join(b), "".join(css) + ".march{animation:march 1s linear infinite}@keyframes march{to{stroke-dashoffset:-14}}"
               ".heap{animation:heap 2s ease-in-out infinite alternate}@keyframes heap{from{transform:translateY(5px);opacity:.3}to{transform:translateY(-3px);opacity:1}}",
               "Memory map of projects: seL4 final-year project in kernel space, Drivora Brain in .text, BuckUp in .data, and an open heap slot")


# ═══════════════════════════════ FOOTER ═══════════════════════════════
# ═══════════════════════════════ INTRO ═══════════════════════════════
# segments: (text, style)  styles: n = normal, b = bold, h = highlighted, m = muted
INTRO = [
    ("I'm a Computer Engineering undergrad at the University of Peradeniya, and I work ", "n"),
    ("below the abstractions", "b"), (" most code is written on top of. I build ", "n"),
    ("embedded systems that talk to real hardware.", "b"),
    (" I care most about the part of the stack that nobody sees: ", "n"),
    ("boot code", "h"), (", ", "n"), ("kernels", "h"), (", ", "n"), ("drivers", "h"),
    (", and the scheduling and isolation decisions that decide whether a system is ", "n"),
    ("fast and predictable", "b"), (" or ", "n"), ("just fast on a good day.", "m"),
]


def _measure():
    fnt = {}
    for wt in (400, 700):
        f = TTFont(find_font(f"ibm-plex-sans-condensed-latin-{wt}-normal.woff2"))
        cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
        fnt[wt] = (cmap, hmtx, upm)

    def width(txt, wt, size):
        cmap, hmtx, upm = fnt[wt]
        return sum(hmtx[cmap.get(ord(c), cmap[ord("?")])][0] for c in txt) / upm * size
    return width


def intro():
    width = _measure()
    size, lead = 23, 36
    tx0, tx1 = X0 + 44, X1
    # tokenise into words keeping style
    toks = []
    for txt, st in INTRO:
        for part in re.findall(r"\S+|\s+", txt):
            toks.append((part, st))
    lines, cur, cw = [], [], 0.0
    for part, st in toks:
        wt = 700 if st in ("b", "h") else 400
        w = width(part, wt, size)
        if part.isspace():
            if cur:
                cur.append((part, st, w)); cw += w
            continue
        if cw + w > tx1 - tx0 and cur:
            while cur and cur[-1][0].isspace():
                cw -= cur.pop()[2]
            lines.append(cur); cur, cw = [], 0.0
        cur.append((part, st, w)); cw += w
    if cur:
        lines.append(cur)

    top = 116
    h = top + len(lines) * lead + 58
    b = []
    css = []
    # man-page header
    b.append(t(X0, 42, "SHAMISKA(1)", "m s ink", 11, extra='letter-spacing="1"'))
    b.append(t(W / 2, 42, "Systems Engineer's Manual", "m mut", 11, "middle"))
    b.append(t(X1, 42, "SHAMISKA(1)", "m s ink", 11, "end", 'letter-spacing="1"'))
    b.append(f'<line x1="{X0}" y1="58" x2="{X1}" y2="58" stroke="{INK}" stroke-width="1.5"/>')
    b.append(t(X0, 88, "DESCRIPTION", "m s ink", 11.5, extra='letter-spacing="2"'))
    b.append(f'<rect x="{X0+122}" y="84" width="{X1-X0-122}" height="1" fill="{RULE}"/>')
    colors = {"n": INK, "b": INK, "h": INK, "m": MUTED}
    hl_i = 0
    for li, line in enumerate(lines):
        y = top + li * lead
        x = tx0
        spans = []
        for part, st, w in line:
            if st == "h" and not part.isspace():
                d = 0.5 + hl_i * 0.35
                b.append(f'<rect class="hl" x="{x-3:.1f}" y="{y-18}" width="{w+6:.1f}" height="25" fill="{ACC_T}" '
                         f'style="animation-delay:{d:.2f}s"/>')
                b.append(f'<rect class="hl" x="{x-3:.1f}" y="{y+5}" width="{w+6:.1f}" height="2.5" fill="{ACCENT}" '
                         f'style="animation-delay:{d:.2f}s"/>')
                hl_i += 1
            wt = 700 if st in ("b", "h") else 400
            spans.append(f'<tspan font-weight="{wt}" fill="{colors[st]}">{esc(part)}</tspan>')
            x += w
        b.append(f'<text x="{tx0}" y="{y}" class="c" font-size="{size}">{"".join(spans)}</text>')
        if li == len(lines) - 1:
            b.append(f'<rect class="blink" x="{x+6:.1f}" y="{y-17}" width="11" height="21" fill="{ACCENT}"/>')
    # accent rule at left of text block
    b.append(f'<rect x="{X0+12}" y="{top-20}" width="3" height="{(len(lines)-1)*lead+28}" fill="{ACCENT}"/>')
    fy = h - 24
    b.append(f'<line x1="{X0}" y1="{fy-16}" x2="{X1}" y2="{fy-16}" stroke="{RULE}" stroke-width="1"/>')
    b.append(t(W / 2, fy, "December 2026", "m mut", 10, "middle"))
    b.append(t(X1, fy, "SHAMISKA(1)", "m mut", 10, "end"))
    css.append(".hl{transform-box:fill-box;transform-origin:left;animation:hl 8s cubic-bezier(.6,0,.2,1) infinite;transform:scaleX(0)}"
               "@keyframes hl{0%{transform:scaleX(0)}12%,88%{transform:scaleX(1)}96%,100%{transform:scaleX(0)}}")
    plain = "".join(x for x, _ in INTRO)
    return doc(h, "".join(b), "".join(css), plain)


def footer():
    h = 104
    b = [f'<line x1="{X0}" y1="28" x2="{X1}" y2="28" stroke="{INK}" stroke-width="2.4"/>']
    b.append(chip_icon(40, 49, 16))
    b.append(t(72, 62, f"{INITIALS} {NAME_1} {NAME_2}", "c b ink", 14, extra='letter-spacing="2.4"'))
    b.append(t(72, 80, SITE, "m mut", 10, extra='letter-spacing="1"'))
    px0, py0, px1 = 400, 44, X1
    b.append(f'<rect x="{px0}" y="{py0}" width="{px1-px0}" height="26" rx="3" fill="{SCOPE_BG}"/>')
    b.append(f'<circle class="hb" cx="{px0+14}" cy="{py0+13}" r="3.5" fill="{PHOS}"/>')
    line = "[99.999] reboot: thanks for scrolling. System halted."
    b.append(t(px0 + 28, py0 + 17, line, "m", 10, extra=f'fill="{PHOS}"'))
    b.append(f'<rect class="blink" x="{px0+28+len(line)*6.02+3:.1f}" y="{py0+7}" width="6.5" height="12" fill="{PHOS}"/>')
    b.append(t(X1, 88, "Specifications subject to change without notice.", "m mut", 9, "end"))
    css = ".hb{animation:hb 1.4s ease-in-out infinite}@keyframes hb{0%,100%{opacity:.25}10%{opacity:1}20%{opacity:.3}30%{opacity:1}50%{opacity:.25}}"
    return doc(h, "".join(b), css, "System halted. Thanks for scrolling.")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if f.endswith(".svg"):
            os.remove(os.path.join(OUT, f))
    for name, fn in [("header", header), ("rings", rings), ("microkernel", microkernel),
                     ("pinout", pinout), ("memmap", memmap), ("footer", footer), ("intro", intro)]:
        svg = fn()
        with open(os.path.join(OUT, f"{name}.svg"), "w") as fh:
            fh.write(svg)
        print(f"assets/{name}.svg  {len(svg)/1024:.1f} KB")

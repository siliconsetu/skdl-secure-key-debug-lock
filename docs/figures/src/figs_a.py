import random, math
from svgkit import *

# ======================================================================
# Cover art: a stylized die with a glowing root-of-trust core
# ======================================================================
def die_art(s, cx, cy, size, seed=7, labels=True):
    rnd = random.Random(seed)
    half = size / 2
    x0, y0 = cx - half, cy - half
    s.defs.append('<radialGradient id="glow" cx="50%" cy="50%" r="50%">'
                  '<stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.35"/>'
                  '<stop offset="60%" stop-color="#0F766E" stop-opacity="0.10"/>'
                  '<stop offset="100%" stop-color="#0A0F1C" stop-opacity="0"/></radialGradient>')
    s.defs.append('<linearGradient id="dieg" x1="0" y1="0" x2="1" y2="1">'
                  '<stop offset="0%" stop-color="#16213A"/><stop offset="100%" stop-color="#0E1628"/></linearGradient>')
    s.add(f'<circle cx="{cx}" cy="{cy}" r="{size * 0.95}" fill="url(#glow)"/>')
    # package substrate
    s.rect(x0 - size * 0.09, y0 - size * 0.09, size * 1.18, size * 1.18, fill="#0C1324",
           stroke="#1C2944", sw=2, rx=size * 0.04)
    # die
    s.rect(x0, y0, size, size, fill="url(#dieg)", stroke="#33476B", sw=2, rx=6)
    # pad ring
    n = 22
    pad = size * 0.022
    for i in range(n):
        t = (i + 0.5) / n
        for (px, py) in [(x0 + t * size, y0 + size * 0.03), (x0 + t * size, y0 + size * 0.97),
                         (x0 + size * 0.03, y0 + t * size), (x0 + size * 0.97, y0 + t * size)]:
            s.rect(px - pad / 2, py - pad / 2, pad, pad, fill="#B8975A", stroke="none", rx=1, opacity=0.85)
    # functional blocks (fractions of die)
    blocks = [
        (0.08, 0.08, 0.38, 0.30, "CPU CLUSTER"),
        (0.50, 0.08, 0.42, 0.20, "GPU"),
        (0.50, 0.31, 0.18, 0.12, "SRAM"),
        (0.08, 0.42, 0.22, 0.24, "USB / PCIe"),
        (0.72, 0.31, 0.20, 0.35, "DDR PHY"),
        (0.08, 0.70, 0.30, 0.22, "DFT / TEST"),
        (0.42, 0.74, 0.26, 0.18, "OTP"),
        (0.72, 0.70, 0.20, 0.22, "DEBUG"),
    ]
    for fx, fy, fw, fh, name in blocks:
        bx, by, bw, bh = x0 + fx * size, y0 + fy * size, fw * size, fh * size
        s.rect(bx, by, bw, bh, fill="#15213A", stroke="#2C3F63", sw=1.2, rx=3)
        k = 0
        yy = by + 6
        while yy < by + bh - 4:
            s.line(bx + 5, yy, bx + bw - 5, yy, stroke="#3A5280", sw=0.8, opacity=0.35)
            yy += 5.5
            k += 1
        if labels:
            s.text(bx + 8, by + 16, name, size=max(9, size * 0.017), family="JBMono", fill="#6C83AC", weight=600)
    # NoC horizontal band
    s.rect(x0 + 0.08 * size, y0 + 0.67 * size - 8, 0.84 * size, 0.0, stroke="#2DD4BF", sw=0.01)
    # routing traces from RoT core
    rx0, ry0, rw = x0 + 0.34 * size, y0 + 0.44 * size, 0.32 * size
    rcx, rcy = rx0 + rw / 2, ry0 + rw * 0.36
    for i in range(34):
        side = rnd.choice(["l", "r", "t", "b"])
        if side == "l":
            sx, sy = rx0, ry0 + rnd.uniform(0.1, 0.62) * rw
            ex = x0 + rnd.uniform(0.06, 0.30) * size
            ey = sy + rnd.uniform(-0.25, 0.25) * size
            pts = [(sx, sy), ((sx + ex) / 2, sy), ((sx + ex) / 2, ey), (ex, ey)]
        elif side == "r":
            sx, sy = rx0 + rw, ry0 + rnd.uniform(0.1, 0.62) * rw
            ex = x0 + rnd.uniform(0.70, 0.94) * size
            ey = sy + rnd.uniform(-0.25, 0.25) * size
            pts = [(sx, sy), ((sx + ex) / 2, sy), ((sx + ex) / 2, ey), (ex, ey)]
        elif side == "t":
            sx, sy = rx0 + rnd.uniform(0.1, 0.9) * rw, ry0
            ey = y0 + rnd.uniform(0.06, 0.40) * size
            ex = sx + rnd.uniform(-0.2, 0.2) * size
            pts = [(sx, sy), (sx, (sy + ey) / 2), (ex, (sy + ey) / 2), (ex, ey)]
        else:
            sx, sy = rx0 + rnd.uniform(0.1, 0.9) * rw, ry0 + rw * 0.72
            ey = y0 + rnd.uniform(0.74, 0.95) * size
            ex = sx + rnd.uniform(-0.2, 0.2) * size
            pts = [(sx, sy), (sx, (sy + ey) / 2), (ex, (sy + ey) / 2), (ex, ey)]
        d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
        op = rnd.uniform(0.25, 0.7)
        s.path(d, stroke="#2DD4BF", sw=rnd.choice([1, 1.2, 1.6]), opacity=op)
        s.circle(pts[-1][0], pts[-1][1], 2.6, fill="#5EEAD4", opacity=op)
    # RoT core
    s.add(f'<rect x="{rx0 - 14}" y="{ry0 - 14}" width="{rw + 28}" height="{rw * 0.72 + 28}" rx="12" '
          f'fill="#2DD4BF" opacity="0.10"/>')
    s.rect(rx0, ry0, rw, rw * 0.72, fill="#0B2A2C", stroke="#2DD4BF", sw=2.4, rx=8)
    yy = ry0 + 8
    while yy < ry0 + rw * 0.72 - 6:
        s.line(rx0 + 6, yy, rx0 + rw - 6, yy, stroke="#2DD4BF", sw=0.7, opacity=0.18)
        yy += 5
    s.lock_icon(rcx, rcy - size * 0.005, s=size / 330, color="#5EEAD4", sw=size / 160)
    s.text(rcx, ry0 + rw * 0.62, "ROOT OF TRUST", size=size * 0.026, family="JBMono",
           weight=600, fill="#99F6E4", anchor="middle", ls=2)


def chips(s, x, y, items, size=20, gap=12, maxw=None, row_h=50):
    cx, cy = x, y
    for it in items:
        w = len(it) * size * 0.56 + 34
        if maxw and cx + w > x + maxw:
            cx, cy = x, cy + row_h
        s.rect(cx, cy, w, size + 20, fill="#111B30", stroke="#2E4366", sw=1.3, rx=(size + 20) / 2)
        s.text(cx + w / 2, cy + (size + 20) / 2 + size * 0.35, it, size=size, weight=500,
               fill="#E2E8F0", anchor="middle")
        cx += w + gap


TOPICS = ["Root of Trust", "Secure Boot", "OTP / eFuses", "Secure DFT",
          "Side-Channel & Fault Defense", "RTL + SVA Case Study"]


def cover():
    s = SVG(1920, 1080, bg="#0A0F1C")
    # faint grid
    for gx in range(0, 1920, 48):
        s.line(gx, 0, gx, 1080, stroke="#1A2540", sw=1, opacity=0.35)
    for gy in range(0, 1080, 48):
        s.line(0, gy, 1920, gy, stroke="#1A2540", sw=1, opacity=0.35)
    die_art(s, 1440, 540, 600)
    s.rect(110, 236, 56, 4, fill="#2DD4BF", rx=2)
    s.text(110, 290, "HARDWARE SECURITY  ·  SoC / ASIC DESIGN", size=22, weight=700, fill="#5EEAD4", ls=3.5)
    s.text(104, 420, "Trust Starts", size=118, weight=700, family="Grotesk", fill="#FFFFFF")
    s.text(104, 545, "in Silicon", size=118, weight=700, family="Grotesk", fill="#FFFFFF")
    s.text(110, 625, "A 30-year veteran's field guide to hardware", size=32, fill="#CBD5E1")
    s.text(110, 671, "security in SoC and ASIC design", size=32, fill="#CBD5E1")
    chips(s, 110, 740, TOPICS, size=19, maxw=900, row_h=58)
    s.text(110, 960, "Root of trust  →  secure boot  →  lifecycle fuses  →  locked-down test  →  physical-attack defense",
           size=18, fill="#64748B")
    return s


def cover_square():
    s = SVG(1080, 1080, bg="#0A0F1C")
    for gx in range(0, 1080, 40):
        s.line(gx, 0, gx, 1080, stroke="#1A2540", sw=1, opacity=0.35)
    for gy in range(0, 1080, 40):
        s.line(0, gy, 1080, gy, stroke="#1A2540", sw=1, opacity=0.35)
    die_art(s, 540, 345, 400, seed=11)
    s.text(540, 680, "HARDWARE SECURITY  ·  SoC / ASIC DESIGN", size=19, weight=700, fill="#5EEAD4",
           ls=3, anchor="middle")
    s.text(540, 770, "Trust Starts in Silicon", size=74, weight=700, family="Grotesk", fill="#FFFFFF", anchor="middle")
    s.text(540, 826, "A 30-year veteran's field guide for new chip designers", size=26, fill="#CBD5E1", anchor="middle")
    # centered chip rows
    rows = [TOPICS[:3], TOPICS[3:]]
    y = 880
    for r in rows:
        widths = [len(t) * 17 * 0.56 + 34 for t in r]
        total = sum(widths) + 12 * (len(r) - 1)
        chips(s, 540 - total / 2, y, r, size=17)
        y += 56
    return s


# ======================================================================
# Fig 1: attacker ladder
# ======================================================================
def fig_ladder():
    s = SVG(1600, 900)
    s.header("Fig 1 · Threat model", "The attacker ladder",
             "Every threat sits on a rung. Each rung costs the attacker more, and needs a different defense.")
    rows = [
        (5, "Invasive", "Decap, delayer, microprobe,", "FIB circuit edit, SEM fuse imaging",
         "Antifuse OTP, active shield mesh,", "scrambled key storage, per-device keys"),
        (4, "Semi-invasive", "Laser fault injection,", "backside EM probing",
         "Light sensors, redundant logic,", "sparse FSM codes, alert → zeroize"),
        (3, "Non-invasive physical", "Power / EM side channels,", "voltage and clock glitching",
         "Masking, constant-time crypto,", "glitch and clock detectors"),
        (2, "Local logical", "JTAG / UART, USB recovery,", "scan mode, boot-strap pins",
         "Lifecycle-gated test, authenticated", "debug, minimal boot ROM"),
        (1, "Remote software", "Malicious OS or app, rogue DMA,", "tampered firmware update",
         "Secure boot, anti-rollback,", "bus firewalls, IOMMU"),
    ]
    s.text(200, 196, "RUNG", size=13, weight=700, fill=MUTED, ls=2)
    s.text(560, 196, "WHAT THE ATTACKER DOES", size=13, weight=700, fill=MUTED, ls=2)
    s.text(1060, 196, "PRIMARY HARDWARE DEFENSES", size=13, weight=700, fill=TEAL, ls=2)
    heat = {5: "#7F1D1D", 4: "#9A2A1F", 3: "#B45309", 2: "#64748B", 1: "#334155"}
    for i, (r, name, a1, a2, d1, d2) in enumerate(rows):
        y = 214 + i * 118
        ind = (r - 1) * 22
        s.rect(200 + ind - 88, y, 530 - (200 + ind - 88), 100, fill="#FFFFFF", stroke="#D6D3CB", sw=1.2, rx=12)
        s.rect(200 + ind - 88, y, 70, 100, fill=heat[r], stroke=heat[r], sw=1.2, rx=12)
        s.rect(200 + ind - 88 + 50, y, 20, 100, fill=heat[r], rx=0)
        s.text(200 + ind - 53, y + 64, str(r), size=38, weight=700, family="Grotesk", fill="#FFFFFF", anchor="middle")
        s.text(200 + ind + 0, y + 58, name, size=20, weight=700, fill=INK)
        s.box(560, y, 470, 100, lines=[a1, a2], kind="neutral", lsize=17, align="left", lgap=27)
        s.box(1060, y, 476, 100, lines=[d1, d2], kind="trusted", lsize=17, align="left", lgap=27)
        s.arrow([(1032, y + 50), (1056, y + 50)], color=TEAL, sw=2)
        s.arrow([(532, y + 50), (556, y + 50)], color=MUTED, sw=2)
    # side arrow
    s.arrow([(70, 790), (70, 230)], color=RED, sw=3)
    s.add('<text transform="translate(56,520) rotate(-90)" font-family="Inter" font-size="14" '
          f'font-weight="700" fill="{RED}" text-anchor="middle" letter-spacing="2">COST AND SKILL NEEDED</text>')
    s.footer("Rung 1 scales across the whole fleet. Rung 5 breaks one device at a time. "
             "Per-device unique keys stop one break from becoming a fleet break.")
    return s


# ======================================================================
# Fig 2: reference SoC security architecture
# ======================================================================
def fig_soc():
    s = SVG(1600, 900)
    s.header("Fig 2 · Reference architecture", "Where security lives in an SoC",
             "One trusted subsystem, one guarded door, and a firewall in front of every target.")
    s.rect(60, 178, 1480, 640, fill="none", stroke=INK, sw=2, rx=16)
    s.text(80, 202, "SoC DIE BOUNDARY", size=12, weight=700, fill=SLATE, ls=2)
    # left: untrusted masters
    s.box(90, 220, 320, 110, "Application CPUs", ["Normal world + TEE"], kind="untrusted", tsize=19)
    s.box(90, 350, 320, 120, "DMA-capable masters", ["GPU, USB, PCIe, Ethernet"], kind="untrusted", tsize=19)
    s.line(410, 275, 440, 275, stroke=SLATE, sw=2)
    s.line(410, 410, 440, 410, stroke=SLATE, sw=2)
    s.arrow([(440, 275), (440, 520)], color=SLATE, sw=2)
    # security subsystem
    s.rect(470, 214, 1040, 266, fill="#F0F8F6", stroke=TEAL, sw=2.2, rx=14, dash="8 5")
    s.text(492, 240, "SECURITY SUBSYSTEM  ·  ROOT OF TRUST", size=13, weight=700, fill=TEAL, ls=2)
    cols = [(492, 320), (828, 320), (1164, 324)]
    s.box(cols[0][0], 254, cols[0][1], 72, "Mask ROM", ["immutable boot code"], kind="trusted", tsize=18, lsize=14)
    s.box(cols[1][0], 254, cols[1][1], 72, "Security CPU", ["private bus, own reset"], kind="trusted", tsize=18, lsize=14)
    s.box(cols[2][0], 254, cols[2][1], 72, "Private SRAM", ["keys, RoT firmware"], kind="trusted", tsize=18, lsize=14)
    s.box(cols[0][0], 338, cols[0][1], 72, "Crypto engines", ["AES · SHA · HMAC · PKA"], kind="crypto", tsize=18, lsize=14)
    s.box(cols[1][0], 338, cols[1][1], 72, "TRNG", ["with online health tests"], kind="trusted", tsize=18, lsize=14)
    s.box(cols[2][0], 338, cols[2][1], 72, "Lifecycle controller", ["key and debug gating"], kind="warn", tsize=18, lsize=14)
    s.box(492, 422, 996, 44, "OTP / eFuse controller + shadow registers + ECC / digest check  ·  keys sideloaded to crypto, never on a bus",
          kind="trusted", tsize=15, tweight=600)
    # mailbox
    s.arrow([(990, 482), (990, 518)], color=TEAL, sw=2.5, both=True)
    s.pill(1004, 486, "MAILBOX  ·  the only door", kind="trusted", size=13)
    # NoC
    s.box(90, 522, 1420, 48, "NoC / AXI interconnect    ·    every transaction carries a master ID and a secure / non-secure bit",
          kind="ink", tsize=17, tweight=600)
    # targets with firewalls
    targets = [
        (90, "DDR controller", ["inline AES-XTS encryption", "external DRAM is untrusted"], "crypto"),
        (450, "On-chip SRAM", ["secure and non-secure", "regions, locked after boot"], "neutral"),
        (810, "Peripherals", ["UART, GPIO, timers,", "flash controller"], "neutral"),
        (1170, "Debug access port", ["JTAG / CoreSight enables", "driven by lifecycle + auth"], "warn"),
    ]
    for x, t, ls, k in targets:
        s.arrow([(x + 170, 570), (x + 170, 630)], color=INK, sw=2)
        s.pill(x + 170, 586, "FIREWALL", kind="attack", size=12, anchor="middle")
        s.box(x, 632, 340, 98, t, ls, kind=k, tsize=18, lsize=14)
    # bottom strip
    s.box(90, 746, 700, 56, "DFT: scan chains, compression, MBIST / LBIST  —  gated by lifecycle",
          kind="warn", tsize=15, tweight=600)
    s.box(810, 746, 700, 56, "Sensors: voltage / clock glitch, temperature, light, active shield",
          kind="trusted", tsize=15, tweight=600)
    s.footer(None, legend=[("Root of trust", "trusted"), ("Untrusted", "untrusted"), ("Crypto", "crypto"),
                          ("Lifecycle-gated", "warn"), ("Access check", "attack")])
    return s


if __name__ == "__main__":
    import sys
    figs = [("00_cover_1920x1080", cover()), ("00_cover_square_1080", cover_square()),
            ("01_attacker_ladder", fig_ladder()), ("02_soc_security_architecture", fig_soc())]
    render(figs, OUT)
    print("ok")

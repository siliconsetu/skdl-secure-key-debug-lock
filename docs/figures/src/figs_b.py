from svgkit import *
import numpy as np


# ======================================================================
# Fig 3: RoT trust boundary + key hierarchy
# ======================================================================
def fig_rot():
    s = SVG(1600, 900)
    s.header("Fig 3 · Hardware root of trust", "The trust boundary and the key hierarchy",
             "Immutable code, a hardware-only key path, and one checked door. Never use the root secret directly.")
    # left: trust boundary
    s.rect(64, 196, 700, 500, fill="#F0F8F6", stroke=TEAL, sw=2.2, rx=14, dash="8 5")
    s.text(86, 224, "TRUST BOUNDARY (ROOT OF TRUST)", size=13, weight=700, fill=TEAL, ls=2)
    s.box(88, 248, 196, 76, "Mask ROM", ["first code, immutable"], kind="trusted", tsize=17, lsize=13)
    s.box(318, 248, 196, 76, "Security CPU", ["runs ROM + RoT FW"], kind="trusted", tsize=17, lsize=13)
    s.box(548, 248, 196, 76, "Private SRAM", ["not on the NoC"], kind="trusted", tsize=17, lsize=13)
    s.arrow([(284, 286), (316, 286)], color=TEAL)
    s.arrow([(514, 286), (546, 286)], color=TEAL, both=True)
    s.box(88, 388, 196, 76, "OTP or PUF", ["root secret"], kind="trusted", tsize=17, lsize=13)
    s.box(318, 388, 196, 76, "KDF / key mgr", ["derives per-purpose keys"], kind="trusted", tsize=17, lsize=13)
    s.box(548, 388, 196, 76, "AES / HMAC", ["key sideload port"], kind="crypto", tsize=17, lsize=13)
    s.arrow([(284, 426), (316, 426)], color=TEAL, sw=3)
    s.arrow([(514, 426), (546, 426)], color=INDIGO, sw=4)
    s.text(646, 488, "sideload wires, no bus", size=12, weight=600, fill=INDIGO, anchor="middle")
    s.box(318, 522, 196, 76, "Lifecycle ctrl", ["DEV · PROD · RMA ..."], kind="warn", tsize=17, lsize=13)
    s.box(548, 522, 196, 76, "Debug + test", ["enables (gated)"], kind="warn", tsize=17, lsize=13)
    s.arrow([(416, 522), (416, 466)], color=AMBER, label="state mixed into KDF", lx=424, ly=498, lsize=12, lanchor="start")
    s.arrow([(514, 560), (546, 560)], color=AMBER)
    s.text(88, 560, "No software read", size=13, weight=600, fill=TEAL)
    s.text(88, 580, "path to any key.", size=13, weight=600, fill=TEAL)
    # mailbox and untrusted
    s.arrow([(414, 612), (414, 730)], color=TEAL, sw=2.5, both=True)
    s.pill(430, 632, "MAILBOX · the only door", kind="trusted", size=13)
    s.box(64, 732, 700, 62, "NoC: host CPUs, DMA, PCIe, GPU  —  all untrusted", kind="untrusted", tsize=16, tweight=600)
    # right: key hierarchy
    s.text(830, 214, "KEY HIERARCHY", size=13, weight=700, fill=SLATE, ls=2)
    s.box(830, 228, 706, 74, "Root secret  ·  256 bits  ·  OTP or PUF", ["never leaves the RoT, never used directly"],
          kind="ink", tsize=19, lsize=14)
    s.line(860, 302, 860, 680, stroke=INK, sw=2)
    leaves = [
        ('KDF(root, "FW-ENC", lifecycle, owner)', "Firmware decryption key"),
        ('KDF(root, "STORAGE", lifecycle)', "Data-at-rest wrap key"),
        ('KDF(root, "ATTEST", measurement)', "Attestation key (ECDSA)"),
        ('KDF(root, "DEBUG", challenge)', "Debug unlock response"),
    ]
    for i, (expr, res) in enumerate(leaves):
        y = 330 + i * 92
        s.line(860, y + 32, 886, y + 32, stroke=INK, sw=2)
        s.box(886, y, 380, 64, lines=[expr], kind="neutral", mono=True, lsize=14)
        s.arrow([(1266, y + 32), (1296, y + 32)], color=INK)
        s.box(1298, y, 238, 64, res, kind="trusted", tsize=15, tweight=600)
    s.box(830, 712, 706, 82, "Lifecycle is an input to every derivation",
          ["Move a part to RMA and the same hardware derives different keys:", "customer data from PROD becomes unreadable."],
          kind="warn", tsize=16, lsize=14, align="left")
    s.footer(None, legend=[("Trusted", "trusted"), ("Crypto", "crypto"), ("Lifecycle", "warn"), ("Untrusted", "untrusted")])
    return s


# ======================================================================
# Fig 4: secure boot chain of trust
# ======================================================================
def fig_boot():
    s = SVG(1600, 900)
    s.header("Fig 4 · Secure boot", "The chain of trust, from mask ROM to OS",
             "Each stage verifies the next before handing over control. Any failure stops the chain and keeps the keys locked.")
    s.box(64, 190, 560, 96, "OTP anchors", ["hash(root pubkey) ×4 + revocation bits  ·  min_ver (thermometer)",
                                              "lifecycle state  ·  boot policy"], kind="trusted", tsize=17, lsize=14, align="left")
    s.box(690, 190, 846, 96, "Measured boot", ["Each stage extends a register software can read but never set:",
                                                "M  =  H( M  ||  H(next stage) )   →   evidence for remote attestation"],
          kind="crypto", tsize=17, lsize=14, align="left")
    s.arrow([(200, 286), (200, 330)], color=TEAL, label="read at reset", lx=212, ly=314, lsize=12, lanchor="start")
    stages = [("Mask ROM", "stage 0 · immutable", "ink"), ("BL1", "first mutable firmware", "trusted"),
              ("BL2 / TEE", "sets up firewalls, TrustZone", "trusted"), ("Rich OS", "verifies modules, apps", "neutral")]
    xs = [64, 452, 840, 1228]
    for (t, sub, k), x in zip(stages, xs):
        s.box(x, 332, 308, 92, t, [sub], kind=k, tsize=22, lsize=14, title_family="Grotesk")
    for i in range(3):
        s.arrow([(xs[i] + 310, 384), (xs[i + 1] - 2, 384)], color=TEAL, sw=2.5)
        s.text(xs[i] + 308 + 40, 370, "verify", size=12, weight=700, fill=TEAL, anchor="middle")
    s.box(64, 470, 740, 236, "What the ROM checks, in order", [
        "1  Copy BL1 into internal SRAM, lock it: RoT-only (no TOCTOU)",
        "2  hash(pubkey in header) == an OTP key hash, and not revoked",
        "3  Verify signature over header + image (ECDSA / RSA / LMS)",
        "4  image.security_version  ≥  popcount(OTP min_ver)",
        "5  Extend measurement, write the multi-bit PASS code, jump",
    ], kind="neutral", tsize=17, lsize=15, align="left", lgap=30, valign="top", pad=22)
    s.arrow([(806, 588), (900, 588)], color=RED, sw=2.5)
    s.text(853, 572, "any fail", size=12, weight=700, fill=RED, anchor="middle")
    s.box(904, 470, 632, 236, "FAIL-SECURE", [
        "Do not jump; the PASS code is never written",
        "Hardware key gate stays closed: no storage key",
        "Recovery: boot the signed A/B backup image",
        "Log the failure, raise an alert to the RoT",
    ], kind="attack", tsize=19, lsize=15, align="left", lgap=30, valign="top", pad=22)
    s.text(64, 752, "GLITCH-HARDENED VERDICT", size=13, weight=700, fill=AMBER, ls=2)
    x = 322
    for p in ["PASS = 0x5A3C96E1, never just 1", "check twice, random delay", "default = FAIL",
              "hardware gates the key, not only software"]:
        x += s.pill(x, 734, p, kind="warn", size=14) + 12
    s.footer("Verified boot enforces. Measured boot records evidence. Good designs do both.")
    return s


# ======================================================================
# Fig 5: anti-rollback thermometer counter
# ======================================================================
def fig_rollback():
    s = SVG(1600, 900)
    s.header("Fig 5 · Anti-rollback", "A monotonic counter made of fuses",
             "OTP bits only go from 0 to 1. Thermometer coding turns that physics into a counter that can never go back.")
    rows = [("v0", 0), ("v3", 3), ("v4", 4)]
    for i, (lab, n) in enumerate(rows):
        y = 230 + i * 70
        s.text(64, y + 7, f"min_ver = {lab[1:]}", size=17, weight=700, family="JBMono", fill=INK)
        for k in range(32):
            cx = 1090 - k * 28
            blown = k < n
            new = (lab == "v4" and k == 3)
            s.circle(cx, y, 10.5, fill=(RED if new else INK) if blown else "#FFFFFF",
                     stroke=RED if new else (INK if blown else MUTED), sw=1.6)
        if lab == "v4":
            s.text(1090 - 3 * 28, y - 20, "blow one more fuse", size=12, weight=700, fill=RED, anchor="middle")
    s.text(1090, 205, "bit 0", size=12, fill=SLATE, anchor="middle")
    s.text(1090 - 31 * 28, 205, "bit 31", size=12, fill=SLATE, anchor="middle")
    s.box(1150, 196, 386, 180, "ROM rule", ["boot only if", "image.security_version", "  ≥ popcount(min_ver)"],
          kind="trusted", tsize=18, lsize=16, mono=True, align="left")
    s.box(64, 420, 720, 140, "Binary counter: 3 → 4", ["011  →  100   needs a 1 → 0 change.",
                                                        "OTP cannot clear a bit. Broken by design."],
          kind="attack", tsize=18, lsize=15, align="left")
    s.box(816, 420, 720, 140, "Thermometer counter: 3 → 4", ["0111  →  1111   only sets bits.",
                                                             "Naturally monotonic, immune to un-blowing."],
          kind="good", tsize=18, lsize=15, align="left")
    # scenarios
    s.text(64, 610, "TWO UPDATE ATTEMPTS, SAME CHIP (min_ver = 4)", size=13, weight=700, fill=SLATE, ls=2)
    s.box(64, 628, 470, 84, "Attacker flashes old image v3", ["genuinely signed, but has a known bug"], kind="untrusted", tsize=16, lsize=14)
    s.arrow([(536, 670), (600, 670)], color=RED, sw=2.5)
    s.box(602, 628, 934, 84, "Signature ✓   ·   version 3 < 4 ✗   →   REJECTED, recovery image boots", kind="attack", tsize=17)
    s.box(64, 730, 470, 84, "OTA update to v5", ["signed, fixes a security bug"], kind="untrusted", tsize=16, lsize=14)
    s.arrow([(536, 772), (600, 772)], color=TEAL, sw=2.5)
    s.box(602, 730, 934, 84, "Boots ✓  →  passes health check  →  only then RoT burns fuse #5",
          ["Burn before a successful boot and a failed update can brick the device."], kind="good", tsize=17, lsize=14)
    s.footer("32 fuses = 32 security versions. Bump only for security fixes, and budget fuses for the product's whole life.")
    return s


# ======================================================================
# Fig 6: lifecycle state machine
# ======================================================================
def fig_lifecycle():
    s = SVG(1600, 900)
    s.header("Fig 6 · OTP lifecycle", "The lifecycle state machine",
             "The chip's master policy, written in fuses. Every transition only adds blown bits, so it can never be undone.")
    N = {
        "RAW": (64, 340, 210, 120, "untrusted", ["everything locked", "needs test token"]),
        "TEST_UNLOCKED": (330, 232, 270, 120, "warn", ["scan + JTAG open", "no secrets yet"]),
        "TEST_LOCKED": (330, 448, 270, 120, "untrusted", ["test paused", "token to resume"]),
        "DEV": (700, 232, 250, 120, "trusted", ["dev keys", "debug after auth"]),
        "PROD": (700, 448, 250, 120, "trusted", ["real keys, secure boot", "debug only via auth"]),
        "RMA": (1040, 340, 230, 120, "warn", ["keys re-derived", "customer data gone"]),
        "SCRAP": (1350, 340, 186, 120, "attack", ["everything off", "forever"]),
    }
    for name, (x, y, w, h, k, ls) in N.items():
        s.box(x, y, w, h, name, ls, kind=k, tsize=19, lsize=14, title_family="Grotesk")
    s.arrow([(274, 400), (300, 400), (300, 292), (328, 292)], color=INK, label="token", lx=287, ly=330, lsize=12)
    s.arrow([(465, 352), (465, 446)], color=INK, both=True, label="token", lx=490, ly=404, lsize=12, lanchor="start")
    s.line(600, 292, 650, 292, stroke=INK, sw=2)
    s.line(600, 508, 650, 508, stroke=INK, sw=2)
    s.line(650, 292, 650, 508, stroke=INK, sw=2)
    s.arrow([(650, 292), (698, 292)], color=INK)
    s.arrow([(650, 508), (698, 508)], color=INK, label="provision", lx=650, ly=400, lsize=12)
    s.arrow([(950, 292), (995, 292), (995, 380), (1038, 380)], color=INK)
    s.arrow([(950, 508), (995, 508), (995, 420), (1038, 420)], color=INK, label="token", lx=1015, ly=470, lsize=12)
    s.arrow([(1270, 400), (1348, 400)], color=RED)
    s.path("M170,460 V610 H1443", stroke=RED, sw=2, dash="7 5")
    s.arrow([(1443, 610), (1443, 462)], color=RED, dash="7 5")
    s.text(806, 634, "any state  →  SCRAP   (deliberately, or after repeated fatal tamper alerts)", size=14,
           weight=600, fill=RED, anchor="middle")
    s.box(64, 668, 724, 132, "How the encoding stays safe", [
        "Each state is a wide sparse code: 64–128 fuse bits",
        "State codes chosen so transitions only set bits",
        "Unknown or partial code  →  decoded as most restrictive",
    ], kind="neutral", tsize=16, lsize=14, align="left", lgap=25)
    s.box(812, 668, 724, 132, "How transitions stay controlled", [
        "Tokens checked by hash against OTP, unique per device",
        "OTP attempt counter caps brute force across power cycles",
        "Restricting bits burned first: safe if power drops mid-burn",
    ], kind="neutral", tsize=16, lsize=14, align="left", lgap=25)
    s.footer(None, legend=[("Test", "warn"), ("Field", "trusted"), ("Terminal", "attack")])
    return s


# ======================================================================
# Fig 7: scan attack vs defense
# ======================================================================
def fig_scan():
    s = SVG(1600, 900)
    s.header("Fig 7 · DFT security", "The scan-chain key extraction attack, and how to block it",
             "Scan lets a tester load and read every flop. Unless it's locked down, so can an attacker.")
    s.text(64, 196, "ATTACK", size=14, weight=700, fill=RED, ls=2.5)
    s.text(924, 196, "DEFENSE", size=14, weight=700, fill=TEAL, ls=2.5)
    steps = [
        ("1  Run the chip normally", ["Crypto core loads the secret key", "and computes the first round"],
         ("Key registers are non-scan flops", ["or are reset whenever scan mode is entered"])),
        ("2  Switch to test mode", ["Assert scan_enable via JTAG", "instruction or a strap pin"],
         ("Test entry gated by lifecycle", ["impossible in PROD; an attempt → LOCKOUT"])),
        ("3  Shift out the chains", ["Flop states, including key or round", "state, appear on scan_out"],
         ("Nothing secret is reachable", ["scan-out scrambled, or chains broken in PROD"])),
        ("4  Repeat with chosen inputs", ["Compare dumps, recover the key", "bit by bit"],
         ("Check it on the netlist", ["post-DFT formal / structural check: key nets in no chain"])),
    ]
    for i, (t, ls, (dt, dl)) in enumerate(steps):
        y = 210 + i * 146
        s.box(64, y, 680, 116, t, ls, kind="attack", tsize=19, lsize=15, align="left")
        s.box(924, y, 612, 116, dt, dl, kind="trusted", tsize=19, lsize=15, align="left")
        s.arrow([(746, y + 58), (920, y + 58)], color=TEAL, sw=2.2, dash="6 4")
        s.pill(834, y + 44, "BLOCKED", kind="good", size=12, anchor="middle")
        if i < 3:
            s.arrow([(200, y + 116), (200, y + 144)], color=RED, sw=2)
    s.footer("Scan compression is not security: compressors are linear and documented. Treat compressed scan as open.")
    return s


# ======================================================================
# Fig 8: authenticated debug
# ======================================================================
def fig_debug():
    s = SVG(1600, 900)
    s.header("Fig 8 · Debug lockdown", "Authenticated debug unlock in PROD",
             "A fresh challenge, a device-bound signed response, and keys destroyed before the port opens.")
    s.box(160, 190, 300, 64, "Debugger + OEM HSM", kind="untrusted", tsize=18)
    s.box(1000, 190, 300, 64, "Chip  ·  RoT", kind="trusted", tsize=18)
    s.line(310, 254, 310, 500, stroke=MUTED, sw=2, dash="6 6")
    s.line(1150, 254, 1150, 500, stroke=MUTED, sw=2, dash="6 6")
    msgs = [
        (300, "1  request unlock", 310, 1146, INK),
        (380, "2  challenge: fresh TRNG nonce + device ID", 1150, 314, TEAL),
        (460, "3  response: signature over nonce + device ID + permissions", 310, 1146, INK),
    ]
    for y, lab, x1, x2, c in msgs:
        s.arrow([(x1, y), (x2, y)], color=c, sw=2.2)
        s.text((x1 + x2) / 2, y - 12, lab, size=16, weight=600, fill=c, anchor="middle")
    s.box(990, 500, 320, 80, "4  verify", ["with pubkey hash from OTP"], kind="crypto", tsize=17, lsize=14)
    s.arrow([(1150, 580), (1150, 610), (980, 610), (980, 636)], color=TEAL, sw=2)
    s.arrow([(1150, 610), (1330, 610), (1330, 636)], color=RED, sw=2)
    s.box(780, 638, 400, 130, "OK", ["1. zeroize secure-world keys", "2. then assert DBGEN / SPIDEN", "(CoreSight enable signals)"],
          kind="good", tsize=18, lsize=14)
    s.box(1200, 638, 336, 130, "BAD", ["fail counter + 1", "at N failures → LOCKOUT", "until power-on reset"],
          kind="attack", tsize=18, lsize=14)
    s.box(64, 520, 560, 248, "Why this holds up", [
        "Nonce is fresh each time: no replay",
        "Bound to the device ID: a leaked unlock",
        "    certificate opens only that one chip",
        "Signing key never leaves the OEM's HSM",
        "Non-secure debug may keep keys alive, but",
        "    secure debug (SPIDEN) always kills them first",
    ], kind="neutral", tsize=17, lsize=14.5, align="left", lgap=27, valign="top", pad=22)
    s.footer("Same silicon, different behavior: TEST_UNLOCKED answers full JTAG; PROD answers IDCODE and the auth instruction only.")
    return s


# ======================================================================
# Fig 9: side-channel CPA (simulated data)
# ======================================================================
def aes_sbox():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1; q ^= q << 2; q ^= q << 4; q &= 0xFF
        if q & 0x80: q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) & 0xFF ^ ((q << 2) | (q >> 6)) & 0xFF ^ ((q << 3) | (q >> 5)) & 0xFF ^ ((q << 4) | (q >> 4)) & 0xFF
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1: break
    sbox[0] = 0x63
    return np.array(sbox, dtype=np.uint8)


def fig_dpa():
    rng = np.random.default_rng(3)
    SB = aes_sbox()
    assert SB[0] == 0x63 and SB[1] == 0x7C and SB[0x53] == 0xED
    HW = np.array([bin(i).count("1") for i in range(256)])
    N, T, K, TS = 2000, 200, 0x3C, 120
    pt = rng.integers(0, 256, N)
    t = np.arange(T)
    base = 1.2 * np.sin(t / 9.0) + 0.8 * np.exp(-((t - 60) / 12) ** 2) * 3 + 0.6 * np.exp(-((t - 150) / 18) ** 2) * 3
    win = np.exp(-((t - TS) / 2.2) ** 2)

    def traces(masked):
        v = SB[pt ^ K]
        if masked:
            v = v ^ rng.integers(0, 256, N)
        lk = HW[v][:, None] * 0.55 * win[None, :]
        return base[None, :] + lk + rng.normal(0, 1.0, (N, T))

    tr_u, tr_m = traces(False), traces(True)

    def cpa(tr):
        y = tr[:, TS]
        out = []
        for g in range(256):
            h = HW[SB[pt ^ g]]
            out.append(abs(np.corrcoef(h, y)[0, 1]))
        return np.array(out)

    c_u, c_m = cpa(tr_u), cpa(tr_m)
    s = SVG(1600, 900)
    s.header("Fig 9 · Side channels", "How power analysis pulls out a key, and how masking stops it",
             "Simulated example: 2,000 traces, Hamming-weight leakage of the first AES S-box output, Gaussian noise.")
    # panel A: traces
    ax, ay, aw, ah = 64, 210, 700, 320
    s.rect(ax, ay, aw, ah, fill="#FFFFFF", stroke="#D6D3CB", sw=1.2, rx=10)
    s.text(ax + 20, ay + 32, "Power traces (20 of 2,000 shown)", size=16, weight=700, fill=INK)
    lo, hi = tr_u[:20].min(), tr_u[:20].max()
    for i in range(20):
        pts = " ".join(f"{ax + 24 + k * (aw - 48) / (T - 1):.1f},{ay + ah - 24 - (tr_u[i, k] - lo) / (hi - lo) * (ah - 80):.1f}" for k in range(T))
        s.add(f'<polyline points="{pts}" fill="none" stroke="{INDIGO}" stroke-width="1" opacity="0.28"/>')
    xl = ax + 24 + TS * (aw - 48) / (T - 1)
    s.line(xl, ay + 48, xl, ay + ah - 20, stroke=RED, sw=1.5, dash="4 4")
    s.text(xl + 8, ay + 62, "S-box output computed here", size=13, weight=600, fill=RED)
    s.text(ax + aw - 20, ay + ah - 6, "time →", size=12, fill=SLATE, anchor="end")
    # notes
    s.box(64, 560, 700, 240, "Correlation power analysis (CPA)", [
        "For each key-byte guess g (0..255), predict the leak:",
        "     HW( Sbox(plaintext XOR g) )",
        "Correlate prediction with power at the marked time.",
        "The right guess lines up; wrong guesses look like noise.",
        "One byte at a time: 16 × 256 guesses, not 2^128.",
    ], kind="neutral", tsize=16, lsize=14.5, align="left", lgap=27, valign="top", pad=22)

    def bars(px, py, pw, ph, corr, title, kind, ymax):
        s.rect(px, py, pw, ph, fill="#FFFFFF", stroke="#D6D3CB", sw=1.2, rx=10)
        s.text(px + 20, py + 32, title, size=16, weight=700, fill=INK)
        bx0, by0, bw, bh = px + 50, py + ph - 36, pw - 80, ph - 90
        for frac in (0, 0.25, 0.5, 0.75):
            yy = by0 - frac / ymax * bh * ymax / ymax
        s.line(bx0, by0, bx0 + bw, by0, stroke=MUTED, sw=1)
        for v in (0.0, 0.2, 0.4, 0.6):
            yy = by0 - v / ymax * bh
            s.line(bx0, yy, bx0 + bw, yy, stroke="#ECE9E2", sw=1)
            s.text(bx0 - 8, yy + 4, f"{v:.1f}", size=11, fill=SLATE, anchor="end")
        w = bw / 256
        for g in range(256):
            hgt = corr[g] / ymax * bh
            col = RED if (g == K and kind == "u") else "#94A3B8"
            s.rect(bx0 + g * w, by0 - hgt, max(w - 0.6, 1), hgt, fill=col, rx=0)
        s.text(bx0 + bw / 2, by0 + 24, "key-byte guess 0x00 … 0xFF", size=12, fill=SLATE, anchor="middle")
        if kind == "u":
            gx = bx0 + K * w
            s.text(gx + 10, by0 - corr[K] / ymax * bh + 6, f"0x{K:02X}: correct key byte, |ρ| = {corr[K]:.2f}",
                   size=13, weight=700, fill=RED)
        else:
            s.text(bx0 + bw - 4, py + 32, f"max |ρ| = {corr.max():.2f}: no peak", size=13, weight=700, fill=TEAL, anchor="end")

    bars(820, 210, 716, 280, c_u, "Unprotected AES", "u", 0.6)
    bars(820, 520, 716, 280, c_m, "First-order masked AES (random mask each run)", "m", 0.6)
    s.footer("Real silicon adds glitch effects that can leak even through masking: register stages and leakage testing (TVLA) matter.")
    return s, float(c_u[K]), float(c_m.max())


# ======================================================================
# Fig 10: bus firewall
# ======================================================================
def fig_firewall():
    s = SVG(1600, 900)
    s.header("Fig 10 · Bus firewalls", "A DMA engine tries to read the RoT mailbox",
             "Every AXI transaction carries a master ID and a secure bit. The firewall at the target port decides.")
    s.box(64, 330, 260, 110, "DMA engine", ["non-secure, ID = 7"], kind="untrusted", tsize=19, lsize=14)
    s.arrow([(324, 385), (436, 385)], color=INK, sw=2.5)
    s.box(64, 210, 520, 70, lines=["read 0x1F00_0000  ·  ID=7  ·  AxPROT[1]=1 (non-secure)"], kind="neutral", mono=True, lsize=14)
    s.arrow([(194, 280), (194, 328)], color=MUTED, sw=1.5)
    # firewall
    s.rect(440, 300, 700, 320, fill="#FFFFFF", stroke=INK, sw=2, rx=12)
    s.text(462, 330, "FIREWALL AT RoT PORT  ·  rule table locked after boot", size=13, weight=700, fill=INK, ls=1.5)
    hdr = ["region", "allowed IDs", "attribute", "note"]
    cx = [462, 742, 882, 1012]
    for h_, x in zip(hdr, cx):
        s.text(x, 366, h_.upper(), size=11, weight=700, fill=SLATE, ls=1.2)
    rules = [("0x1F00_0000–0FFF", "{0}", "secure only", "RoT mailbox"),
             ("0x8000_0000–8FFF_FFFF", "{0, 1}", "secure only", "TEE memory"),
             ("0x9000_0000–FFFF_FFFF", "any", "any", "OS memory")]
    for i, r in enumerate(rules):
        y = 384 + i * 58
        hit = i == 0
        s.rect(452, y, 676, 48, fill="#FBE9E7" if hit else "#F7F6F2", stroke=RED if hit else "#E5E2DA", sw=1.5 if hit else 1, rx=6)
        for v, x in zip(r, cx):
            s.text(x, y + 30, v, size=13.5 if x == 462 else 14, family="JBMono" if x < 1000 else "Inter",
                   fill=RED if hit else INK, weight=600 if hit else 400)
    s.text(790, 586, "ID 7 not allowed, and request is non-secure  →  DENY", size=15, weight=700, fill=RED, anchor="middle")
    # outcomes
    s.arrow([(1140, 360), (1210, 300)], color=RED, sw=2.2)
    s.arrow([(1140, 460), (1210, 460)], color=AMBER, sw=2.2)
    s.arrow([(1140, 560), (1210, 620)], color=MUTED, sw=2.2, dash="5 4")
    s.box(1212, 240, 324, 110, "Error response", ["SLVERR, data = 0", "never stale data"], kind="attack", tsize=17, lsize=14)
    s.box(1212, 405, 324, 110, "Security interrupt", ["to the RoT, logs ID + address"], kind="warn", tsize=17, lsize=14)
    s.box(1212, 570, 324, 110, "RoT mailbox", ["never sees the request"], kind="trusted", tsize=17, lsize=14)
    s.text(64, 690, "THE REST OF THE ACCESS-CONTROL STACK", size=13, weight=700, fill=SLATE, ls=2)
    x = 64
    for p in ["Rules programmed by BL2/TEE, then locked until reset", "SMMU / IOMMU limits each device's DMA to granted pages",
              "Denied writes are dropped and logged"]:
        x += s.pill(x, 712, p, kind="trusted", size=14) + 12
    s.footer("Without firewalls, one buggy driver or a malicious PCIe device can read every physical address, secure memory included.")
    return s


if __name__ == "__main__":
    dpa, cu, cm = fig_dpa()
    print("CPA correct-key |rho| unprotected:", round(cu, 3), " masked max:", round(cm, 3))
    figs = [("03_root_of_trust_key_hierarchy", fig_rot()), ("04_secure_boot_chain", fig_boot()),
            ("05_anti_rollback_fuses", fig_rollback()), ("06_lifecycle_state_machine", fig_lifecycle()),
            ("07_scan_attack_vs_defense", fig_scan()), ("08_authenticated_debug", fig_debug()),
            ("09_side_channel_cpa", dpa), ("10_bus_firewall", fig_firewall())]
    render(figs, OUT)
    print("ok")

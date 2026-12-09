from svgkit import *
from vcdvcd import VCDVCD


# ======================================================================
# Fig 11: SKDL architecture
# ======================================================================
def fig_skdl_arch():
    s = SVG(1600, 900)
    s.header("Fig 11 · Case study: architecture", "SKDL: Secure Key & Debug Lock controller",
             "Decides when the device key may reach the AES engine, and when debug may open. It has no bus port at all.")
    s.rect(40, 186, 1520, 560, fill="#F0F8F6", stroke=TEAL, sw=2, rx=16, dash="8 5")
    s.text(60, 210, "SECURITY SUBSYSTEM (TRUSTED)", size=12, weight=700, fill=TEAL, ls=2)
    ins = [
        (226, 132, "OTP controller", ["otp_ready, otp_integrity_ok", "lc_state[15:0], min_ver[7:0]", "otp_key[255:0]  (dedicated wires)"], "trusted"),
        (374, 104, "Boot ROM verifier", ["boot_done, boot_pass[3:0]", "fw_ver[7:0]  (write-once regs)"], "trusted"),
        (494, 104, "Debug auth engine", ["dbg_auth_done (pulse)", "dbg_auth_ok[3:0]"], "crypto"),
        (614, 104, "Sensors + DFT", ["glitch_alert (synchronized)", "scan_mode"], "warn"),
    ]
    for y, h, t, ls, k in ins:
        s.box(64, y, 380, h, t, ls, kind=k, tsize=17, lsize=14, align="left", mono=False)
        s.arrow([(444, y + h / 2), (598, y + h / 2 if y + h / 2 < 700 else 690)], color=INK, sw=2)
    # core
    s.box(600, 226, 400, 492, "SKDL_CTRL", [], kind="ink", tsize=26, title_family="Grotesk", valign="top", pad=30)
    inner = [("Sparse 6-bit FSM", "7 states, min Hamming distance 3"),
             ("256-bit key register", "excluded from scan, clear > load"),
             ("Auth fail counter", "3 failures → LOCKOUT"),
             ("Threat override", "evaluated last, wins every state"),
             ("Output gating", "key_o masked in the same cycle")]
    for i, (a, b) in enumerate(inner):
        y = 300 + i * 82
        s.rect(624, y, 352, 68, fill="#1E2D4F", stroke="#3B4F7A", sw=1.2, rx=8)
        s.text(642, y + 29, a, size=16, weight=700, fill="#FFFFFF")
        s.text(642, y + 52, b, size=13.5, fill="#CBD5E1")
    outs = [
        (240, "AES engine", ["key[255:0] via sideload", "key_valid[3:0] (mubi4)"], "crypto"),
        (400, "DAP / CoreSight", ["dbg_en[3:0] (mubi4)", "drives DBGEN / SPIDEN"], "warn"),
        (560, "Alert handler", ["fatal_alert", "may escalate to SCRAP"], "attack"),
    ]
    for y, t, ls, k in outs:
        s.arrow([(1000, y + 55), (1150, y + 55)], color=INK, sw=2)
        s.box(1152, y, 380, 110, t, ls, kind=k, tsize=17, lsize=14, align="left")
    s.text(64, 786, "KEY DECISIONS", size=13, weight=700, fill=SLATE, ls=2)
    x = 230
    for p in ["no software-writable registers", "mubi4: TRUE = 0110, FALSE = 1001", "fail closed",
              "fw_ver from the verified header", "LOCKOUT ends only at power-on reset"]:
        x += s.pill(x, 768, p, kind="neutral", size=13.5) + 10
    s.footer("Multi-bit booleans differ in all four bits, so no single flipped bit can turn FALSE into TRUE.")
    return s


# ======================================================================
# Fig 12: SKDL FSM
# ======================================================================
def fig_skdl_fsm():
    s = SVG(1600, 900)
    s.header("Fig 12 · Case study: microarchitecture", "The SKDL state machine",
             "Every path that is not explicitly allowed ends in LOCKOUT. Only power-on reset leaves it.")
    def node(x, y, w, name, code, sub, kind):
        s.box(x, y, w, 104, name, [code, sub], kind=kind, tsize=19, lsize=13.5, title_family="Grotesk")
    node(64, 260, 210, "RESET", "000111", "key = 0, debug off", "untrusted")
    node(334, 260, 230, "LOAD_OTP", "011001", "wait for otp_ready", "trusted")
    node(624, 260, 230, "WAIT_BOOT", "011110", "wait for ROM verdict", "trusted")
    node(914, 260, 230, "CHK_VER", "101010", "fw_ver ≥ min_ver ?", "trusted")
    node(554, 500, 260, "DBG_OPEN", "110011", "key = 0, debug on · sticky", "good")
    node(899, 500, 260, "KEY_LIVE", "101101", "key on, debug off", "crypto")
    s.box(1300, 260, 236, 344, "LOCKOUT", ["110100", "", "key = 0", "debug off", "fatal_alert = 1", "", "terminal until", "power-on reset"],
          kind="attack", tsize=24, lsize=14, title_family="Grotesk")
    s.arrow([(274, 312), (332, 312)], color=INK)
    s.arrow([(564, 312), (622, 312)], color=INK, label="OTP ok", lx=593, ly=300, lsize=12)
    s.arrow([(854, 312), (912, 312)], color=INK, label="TRUE", lx=883, ly=300, lsize=12)
    # failures to lockout across the top
    s.path("M449,260 V214 H1418", stroke=RED, sw=2)
    s.path("M739,260 V214", stroke=RED, sw=2)
    s.path("M1029,260 V214", stroke=RED, sw=2)
    s.arrow([(1418, 214), (1418, 258)], color=RED, sw=2)
    for x, t in [(457, "integrity bad / unknown lifecycle"), (747, "boot ≠ TRUE (or corrupted)"), (1037, "rollback")]:
        s.text(x, 236, t, size=12.5, weight=600, fill=RED)
    # CHK_VER -> KEY_LIVE, CHK_VER -> DBG_OPEN
    s.arrow([(1029, 364), (1029, 498)], color=INDIGO, sw=2.2)
    s.text(1040, 420, "DEV / PROD:", size=13, weight=700, fill=INDIGO)
    s.text(1040, 438, "load key", size=13, weight=600, fill=INDIGO)
    s.arrow([(960, 364), (960, 400), (684, 400), (684, 498)], color=TEAL, sw=2.2)
    s.text(696, 428, "TEST_UNLOCKED / RMA: debug, never the key", size=13, weight=600, fill=TEAL)
    s.arrow([(899, 552), (816, 552)], color=TEAL, sw=2.2)
    s.text(857, 590, "auth OK:", size=12.5, weight=700, fill=TEAL, anchor="middle")
    s.text(857, 607, "zeroize first", size=12.5, weight=600, fill=TEAL, anchor="middle")
    s.arrow([(1159, 552), (1298, 552)], color=RED, sw=2.2)
    s.text(1229, 580, "3rd FALSE, or", size=12.5, weight=600, fill=RED, anchor="middle")
    s.text(1229, 597, "corrupted auth", size=12.5, weight=600, fill=RED, anchor="middle")
    # global override
    s.box(64, 650, 1472, 104, "GLOBAL OVERRIDE  ·  any state, evaluated last so it always wins", [
        "glitch_alert   OR   scan_mode outside TEST_UNLOCKED   OR   an illegal state code (bit flip)   →   LOCKOUT",
        "and key_o is forced to zero combinationally in the same clock cycle, before the state register updates",
    ], kind="attack", tsize=16, lsize=14.5, align="left")
    s.footer("7 states in 6 bits, minimum Hamming distance 3, all-zero code unused: any 1- or 2-bit flip lands on an illegal code.")
    return s


# ======================================================================
# Waveforms from the real Verilator VCD
# ======================================================================
VCD = str(REPO / "results" / "skdl_showcase.vcd")
P = "TOP.tb_skdl.dut."
STATES = {"000111": "RESET", "011001": "LOAD_OTP", "011110": "WAIT_BOOT", "101010": "CHK_VER",
          "101101": "KEY_LIVE", "110011": "DBG_OPEN", "110100": "LOCKOUT"}
ST_KIND = {"KEY_LIVE": "crypto", "DBG_OPEN": "good", "LOCKOUT": "attack"}


def tv_in(v, name, t0, t1):
    tv = v[name].tv
    out = []
    last = tv[0][1]
    for t, val in tv:
        if t <= t0:
            last = val
        elif t < t1:
            out.append((t, val))
    return [(t0, last)] + out


def binstr(val, width):
    val = val.lower()
    if set(val) <= {"0", "1"}:
        return val.zfill(width)
    return None


def fig_wave(v, t0, t1, eyebrow, title, subtitle, notes, footer):
    s = SVG(1600, 900)
    s.header(eyebrow, title, subtitle)
    LX, WX0, WX1 = 266, 290, 1536
    def X(t): return WX0 + (t - t0) / (t1 - t0) * (WX1 - WX0)
    rows = [
        ("clk", "clk_i", "clk"), ("rst_n", "rst_ni", "bit"), ("otp_ready", "otp_ready_i", "bit"),
        ("boot_done", "boot_done_i", "bit"), ("boot_pass", "boot_pass_i[3:0]", "mubi"),
        ("dbg_auth_done", "dbg_auth_done_i", "bit"), ("dbg_auth_ok", "dbg_auth_ok_i[3:0]", "mubi"),
        ("glitch_alert", "glitch_alert_i", "bit"), ("state_q", "state_q[5:0]", "state"),
        ("fail_cnt_q", "fail_cnt_q[1:0]", "num"), ("key_valid_o", "key_valid_o[3:0]", "mubi"),
        ("key_o[255:0]", "key_o[255:0]", "key"), ("dbg_en_o", "dbg_en_o[3:0]", "mubi"),
        ("fatal_alert_o", "fatal_alert_o", "bit"),
    ]
    Y0, RH, SH = 244, 37.5, 21
    for i in range(0, len(rows), 2):
        s.rect(64, Y0 + i * RH - 8, 1472, RH, fill="#EFEDE7", rx=0)
    for i, (lab, sig, kind) in enumerate(rows):
        yc = Y0 + i * RH + RH / 2 - 8
        hi, lo = yc - SH / 2, yc + SH / 2
        s.text(LX, yc + 5, lab, size=14, family="JBMono", weight=600, fill=INK, anchor="end")
        ch = tv_in(v, P + sig, t0, t1)
        if kind in ("bit", "clk"):
            pts = []
            col = SLATE if kind == "clk" else (RED if lab in ("glitch_alert", "fatal_alert_o") else INK)
            for j, (t, val) in enumerate(ch):
                y = hi if val == "1" else lo
                x = X(t)
                if pts:
                    pts.append((x, pts[-1][1]))
                pts.append((x, y))
            pts.append((WX1, pts[-1][1]))
            d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in pts)
            s.path(d, stroke=col, sw=1.4 if kind == "clk" else 2.2, cap="butt")
        else:
            segs = []
            for j, (t, val) in enumerate(ch):
                tend = ch[j + 1][0] if j + 1 < len(ch) else t1
                segs.append((t, tend, val))
            for (ta, tb, val) in segs:
                xa, xb = X(ta), X(tb)
                if xb - xa < 1:
                    continue
                w = {"mubi": 4, "state": 6, "num": 2}.get(kind, 256)
                b = binstr(val, w) if kind != "key" else val
                kindc, label = "neutral", ""
                if kind == "mubi":
                    if b == "0110": kindc, label = "good", "TRUE"
                    elif b == "1001": kindc, label = "untrusted", "FALSE"
                    else: kindc, label = "attack", b or "x"
                elif kind == "state":
                    label = STATES.get(b, b or "x")
                    kindc = ST_KIND.get(label, "neutral")
                elif kind == "num":
                    label = str(int(b, 2)) if b else "x"
                elif kind == "key":
                    if set(val) <= {"0"}:
                        label, kindc = "0", "untrusted"
                    else:
                        hx = format(int(val, 2), "064x")
                        label, kindc = "0x" + hx[:6] + "…", "crypto"
                fill, stroke, tcol, _ = KINDS[kindc]
                sl = min(5, (xb - xa) / 3)
                s.add(f'<polygon points="{xa + sl:.1f},{hi} {xb - sl:.1f},{hi} {xb:.1f},{yc} {xb - sl:.1f},{lo} '
                      f'{xa + sl:.1f},{lo} {xa:.1f},{yc}" fill="{fill}" stroke="{stroke}" stroke-width="1.3"/>')
                if label and (xb - xa) > len(label) * 7.2 + 8:
                    s.text((xa + xb) / 2, yc + 4.5, label, size=12, family="JBMono", weight=600, fill=tcol, anchor="middle")
    # annotations
    ybot = Y0 + len(rows) * RH - 8
    for k, (t, txt, col) in enumerate(notes):
        x = X(t)
        s.line(x, 212, x, ybot, stroke=col, sw=1.6, dash="5 4")
        s.circle(x, 210, 11, fill=col)
        s.text(x, 214.5, str(k + 1), size=12, weight=700, fill="#FFFFFF", anchor="middle")
    # legend of notes at bottom
    yl = ybot + 26
    for k, (t, txt, col) in enumerate(notes):
        xx = 64 + (k % 2) * 736
        yy = yl + (k // 2) * 26
        s.circle(xx + 10, yy - 5, 10, fill=col)
        s.text(xx + 10, yy - 0.5, str(k + 1), size=11.5, weight=700, fill="#FFFFFF", anchor="middle")
        s.text(xx + 28, yy, txt, size=14.5, fill=INK)
    s.footer(footer)
    return s


def first_rise(v, sig, t0, t1, val="1"):
    for t, x in v[P + sig].tv:
        if t0 < t < t1 and x == val:
            return t
    return None


def rises(v, sig, t0, t1):
    return [t for t, x in v[P + sig].tv if t0 < t < t1 and x == "1"]


def state_change_to(v, name, t0, t1):
    for t, x in v[P + "state_q[5:0]"].tv:
        if t0 < t < t1 and STATES.get(x.zfill(6)) == name:
            return t
    return None


def waveforms():
    v = VCDVCD(VCD)
    rst = [t for t, x in v[P + "rst_ni"].tv if x == "1"]
    # scenario 1: auth after two fails
    a0, a1 = rst[0] - 20000, rst[1] - 40000
    au = rises(v, "dbg_auth_done_i", a0, a1)
    t_key = state_change_to(v, "KEY_LIVE", a0, a1)
    t_dbg = state_change_to(v, "DBG_OPEN", a0, a1)
    w1 = fig_wave(v, a0, a1, "Fig 13 · Simulation (Verilator 5.020)", "PROD boot, two failed auths, then debug unlock",
                  "Real waveform from the testbench VCD. Note the key goes to zero on the same clock edge that debug opens.",
                  [(t_key, "Verified boot + version OK: key loaded, KEY_LIVE", INDIGO),
                   (au[0], "Auth FALSE: fail counter 0 → 1, key stays live", AMBER),
                   (au[1], "Auth FALSE: fail counter 1 → 2 (third would lock out)", AMBER),
                   (t_dbg, "Auth TRUE: key_o → 0 and dbg_en → TRUE on the same edge", TEAL)],
                  "Requirement R2 in silicon terms: key_valid_o and dbg_en_o are never TRUE in the same cycle.")
    # scenario 2: glitch in KEY_LIVE
    b0, b1 = rst[1] - 20000, rst[2] - 40000
    tg = first_rise(v, "glitch_alert_i", b0, b1)
    tk = state_change_to(v, "KEY_LIVE", b0, b1)
    tl = state_change_to(v, "LOCKOUT", b0, b1)
    w2 = fig_wave(v, b0, b1, "Fig 14 · Simulation (Verilator 5.020)", "A voltage glitch while the key is live",
                  "Real waveform from the testbench VCD. The output is killed before the state register even changes.",
                  [(tk, "Key released after verified boot", INDIGO),
                   (tg, "glitch_alert: key_o forced to 0 in the same cycle (combinational gate)", RED),
                   (tl, "Next clock edge: state → LOCKOUT, fatal_alert = 1, terminal", RED)],
                  "Requirement R7: the key is gone in the cycle the glitch is seen, not one cycle later.")
    return w1, w2


# ======================================================================
# Fig 15: verification results dashboard
# ======================================================================
def fig_results():
    s = SVG(1600, 900)
    s.header("Fig 15 · Verification results", "SKDL regression: both open-source simulators, zero failures",
             "Self-checking testbench with a reference model, SVA assertions, fault injection and deliberately broken RTL.")
    tiles = [("5,206", "scenarios per simulator", "directed + 5,000 random"), ("0", "scoreboard / invariant", "failures (both tools)"),
             ("147 / 147", "state-register flips", "→ LOCKOUT, key zero"), ("12 / 12", "legal FSM arcs", "covered"),
             ("3 / 3", "injected RTL bugs", "caught by assertions")]
    for i, (big, a, b) in enumerate(tiles):
        x = 64 + i * 298
        s.rect(x, 196, 278, 150, fill="#FFFFFF", stroke="#D6D3CB", sw=1.2, rx=12)
        s.rect(x, 196, 6, 150, fill=TEAL, rx=0)
        s.text(x + 26, 262, big, size=44, weight=700, family="Grotesk", fill=INK)
        s.text(x + 26, 296, a, size=15, weight=600, fill=INK)
        s.text(x + 26, 320, b, size=14, fill=SLATE)
    # tools
    s.box(64, 376, 520, 200, "Tools", [
        "Verilator 5.020   --binary --timing --assert",
        "  10 SVA assertions active (A1–A9)",
        "Icarus Verilog 12.0   -g2012",
        "  same testbench, same pass/fail checks",
        "slang front-end: parse + elaborate clean",
    ], kind="neutral", tsize=18, lsize=14.5, align="left", mono=False, valign="top", pad=22, lgap=27)
    # outcome distribution
    s.rect(608, 376, 928, 200, fill="#FFFFFF", stroke="#94A3B8", sw=1.8, rx=12)
    s.text(630, 410, "Final outcome of each scenario (Verilator run)", size=18, weight=700, fill=INK)
    data = [("LOCKOUT", 3218, RED), ("DBG_OPEN", 1290, TEAL), ("KEY_LIVE", 697, INDIGO)]
    tot = sum(d[1] for d in data)
    x = 630
    W = 884
    for name, n, col in data:
        w = W * n / tot
        s.rect(x, 436, w, 44, fill=col, rx=0)
        if w > 110:
            s.text(x + 12, 464, f"{name}  {n:,}", size=14, weight=700, fill="#FFFFFF")
        else:
            s.text(x + w / 2, 464, f"{n}", size=14, weight=700, fill="#FFFFFF", anchor="middle")
        x += w
    s.text(630, 512, "KEY_LIVE 697  ·  DBG_OPEN 1,290  ·  LOCKOUT 3,218. Random stimulus deliberately mixes legal", size=14, fill=SLATE)
    s.text(630, 536, "values with corrupted multi-bit codes, unknown lifecycles, rollbacks and glitches, so most runs lock out.", size=14, fill=SLATE)
    s.text(630, 560, "Every outcome matched the reference model.", size=14, weight=600, fill=TEAL)
    # mutants
    s.text(64, 618, "MUTATION CHECK: DO THE ASSERTIONS ACTUALLY CATCH BUGS?", size=13, weight=700, fill=SLATE, ls=2)
    muts = [("Rollback off by one", "fw_ver + 1 < min_ver", "a_rollback_locks"),
            ("Key still valid in debug", "key_live includes DBG_OPEN", "a_key_dbg_mutex"),
            ("No same-cycle kill", "key_live ignores threat", "a_glitch_kills_key")]
    for i, (t, ch, a) in enumerate(muts):
        x = 64 + i * 497
        s.rect(x, 636, 477, 158, fill="#FFFFFF", stroke="#D6D3CB", sw=1.2, rx=12)
        s.text(x + 22, 672, t, size=18, weight=700, fill=INK)
        s.text(x + 22, 700, "Injected change:", size=13, fill=SLATE)
        s.text(x + 22, 722, ch, size=14, family="JBMono", fill=RED)
        s.text(x + 22, 752, "Caught by:", size=13, fill=SLATE)
        s.pill(x + 22, 762, a, kind="good", size=13)
    s.footer("Simulation shows correct behavior for the tested cases. For sign-off, prove the same assertions with a formal tool.")
    return s


if __name__ == "__main__":
    w1, w2 = waveforms()
    figs = [("11_skdl_architecture", fig_skdl_arch()), ("12_skdl_fsm", fig_skdl_fsm()),
            ("13_sim_waveform_debug_unlock", w1), ("14_sim_waveform_glitch", w2),
            ("15_verification_results", fig_results())]
    render(figs, OUT)
    print("ok")

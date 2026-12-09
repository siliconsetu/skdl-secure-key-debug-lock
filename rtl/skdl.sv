package skdl_pkg;
  // Multi-bit booleans: no single bit flip can turn FALSE into TRUE.
  typedef logic [3:0] mubi4_t;
  localparam mubi4_t MUBI4_TRUE  = 4'b0110;
  localparam mubi4_t MUBI4_FALSE = 4'b1001;

  // Lifecycle state as decoded by the OTP controller. Sparse 16-bit codes;
  // any value not listed here is treated as corrupted or tampered.
  typedef logic [15:0] lc_state_t;
  localparam lc_state_t LC_TEST_UNLOCKED = 16'h3C5A;
  localparam lc_state_t LC_DEV           = 16'h96E1;
  localparam lc_state_t LC_PROD          = 16'hE41B;
  localparam lc_state_t LC_RMA           = 16'h5B87;
  localparam lc_state_t LC_SCRAP         = 16'hA2D4;
endpackage

// ---------------------------------------------------------------------------
// skdl_ctrl : Secure Boot Key-Unlock & Debug-Lock Controller
//   * Releases the OTP device key to the AES engine only after
//     (a) OTP integrity is good, (b) lifecycle is DEV/PROD,
//     (c) boot ROM reports a verified image, (d) image version >= OTP floor.
//   * Opens debug only after challenge-response auth, and zeroizes the key
//     BEFORE debug opens. Key-live and debug-open are mutually exclusive.
//   * Any glitch alert, illegal scan entry, corrupted encoding or illegal
//     FSM code forces a terminal LOCKOUT (exit only by power-on reset).
// ---------------------------------------------------------------------------
module skdl_ctrl
  import skdl_pkg::*;
#(
  parameter int unsigned KEY_W          = 256,
  parameter int unsigned MAX_AUTH_FAILS = 3
) (
  input  logic             clk_i,
  input  logic             rst_ni,             // POR-derived: async assert, sync deassert

  // ---- OTP controller (shadow registers, loaded after reset) ----
  input  logic             otp_ready_i,        // shadow load finished
  input  logic             otp_integrity_ok_i, // ECC + partition digests checked
  input  lc_state_t        lc_state_i,
  input  logic [7:0]       otp_min_ver_i,      // decoded from thermometer-coded fuses
  input  logic [KEY_W-1:0] otp_key_i,          // hardware-only path, never on a bus

  // ---- Boot ROM verifier (write-once registers) ----
  input  logic             boot_done_i,
  input  mubi4_t           boot_pass_i,
  input  logic [7:0]       fw_ver_i,           // taken from the *verified* image header

  // ---- Debug authentication engine ----
  input  logic             dbg_auth_done_i,    // 1-cycle pulse when challenge-response ends
  input  mubi4_t           dbg_auth_ok_i,

  // ---- Sensors and test ----
  input  logic             glitch_alert_i,     // voltage/clock glitch detector (synchronized)
  input  logic             scan_mode_i,        // DFT scan mode from the test controller

  // ---- Outputs ----
  output logic [KEY_W-1:0] key_o,              // sideload port to the AES engine
  output mubi4_t           key_valid_o,
  output mubi4_t           dbg_en_o,           // drives DAP / CoreSight enables
  output logic             fatal_alert_o
);

  // Sparse encoding, minimum Hamming distance 3, all-zero code unused.
  // A single-bit upset always lands on an illegal code -> default -> LOCKOUT.
  // NOTE: tell synthesis to keep this encoding and the default branch
  // (safe-FSM option, or hand-instantiated "keep" flops); otherwise the tool
  // may re-encode the FSM and delete the "unreachable" recovery logic.
  typedef enum logic [5:0] {
    ST_RESET     = 6'b000111,
    ST_LOAD_OTP  = 6'b011001,
    ST_WAIT_BOOT = 6'b011110,
    ST_CHK_VER   = 6'b101010,
    ST_KEY_LIVE  = 6'b101101,
    ST_DBG_OPEN  = 6'b110011,
    ST_LOCKOUT   = 6'b110100
  } state_e;

  localparam int unsigned CNT_W = $clog2(MAX_AUTH_FAILS + 1);

  state_e             state_q, state_d;
  logic [KEY_W-1:0]   key_q;            // excluded from scan (see DFT notes)
  logic [CNT_W-1:0]   fail_cnt_q;
  logic               key_load, key_clear, fail_inc;

  // ---- Lifecycle decode: exact match only ----
  logic lc_test, lc_dev, lc_prod, lc_rma, lc_known;
  assign lc_test  = (lc_state_i == LC_TEST_UNLOCKED);
  assign lc_dev   = (lc_state_i == LC_DEV);
  assign lc_prod  = (lc_state_i == LC_PROD);
  assign lc_rma   = (lc_state_i == LC_RMA);
  assign lc_known = lc_test | lc_dev | lc_prod | lc_rma;  // SCRAP or garbage -> unknown

  // ---- Global threat: wins over every state ----
  // Scan mode is legal only on a part whose OTP says TEST_UNLOCKED.
  logic threat;
  assign threat = glitch_alert_i | (scan_mode_i & ~(otp_ready_i & lc_test));

  // ---- Next-state logic ----
  always_comb begin
    state_d   = state_q;
    key_load  = 1'b0;
    key_clear = 1'b0;
    fail_inc  = 1'b0;

    case (state_q)
      ST_RESET: state_d = ST_LOAD_OTP;

      ST_LOAD_OTP: begin
        if (otp_ready_i) begin
          if (!otp_integrity_ok_i || !lc_known) state_d = ST_LOCKOUT;
          else                                  state_d = ST_WAIT_BOOT;
        end
      end

      ST_WAIT_BOOT: begin
        if (boot_done_i) begin
          // Only the exact TRUE code passes. FALSE *and* any corrupted
          // code (e.g. a glitched 4'b0111) both go to LOCKOUT.
          if (boot_pass_i == MUBI4_TRUE) state_d = ST_CHK_VER;
          else                           state_d = ST_LOCKOUT;
        end
      end

      ST_CHK_VER: begin
        if (fw_ver_i < otp_min_ver_i) begin
          state_d = ST_LOCKOUT;                  // rollback attempt
        end else if (lc_dev || lc_prod) begin
          key_load = 1'b1;
          state_d  = ST_KEY_LIVE;
        end else begin
          state_d  = ST_DBG_OPEN;                // TEST_UNLOCKED / RMA: debug, never the key
        end
      end

      ST_KEY_LIVE: begin
        if (dbg_auth_done_i) begin
          if (dbg_auth_ok_i == MUBI4_TRUE) begin
            key_clear = 1'b1;                    // key dies before debug opens
            state_d   = ST_DBG_OPEN;
          end else if (dbg_auth_ok_i == MUBI4_FALSE) begin
            fail_inc = 1'b1;
            if (fail_cnt_q == CNT_W'(MAX_AUTH_FAILS - 1)) state_d = ST_LOCKOUT;
          end else begin
            state_d = ST_LOCKOUT;                // corrupted encoding = fault attack
          end
        end
      end

      ST_DBG_OPEN: state_d = ST_DBG_OPEN;        // sticky until power-on reset
      ST_LOCKOUT:  state_d = ST_LOCKOUT;         // terminal until power-on reset
      default:     state_d = ST_LOCKOUT;         // illegal code (bit flip)
    endcase

    // Overrides are evaluated last so they always win.
    if (threat) state_d = ST_LOCKOUT;
    if (state_d == ST_LOCKOUT || state_d == ST_DBG_OPEN) key_clear = 1'b1;
  end

  // ---- State, key and counter registers ----
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) begin
      state_q    <= ST_RESET;
      key_q      <= '0;
      fail_cnt_q <= '0;
    end else begin
      state_q <= state_d;
      if (key_clear)     key_q <= '0;         // zeroize has priority over load
      else if (key_load) key_q <= otp_key_i;
      if (fail_inc)      fail_cnt_q <= fail_cnt_q + 1'b1;
    end
  end

  // ---- Outputs: double-gated, and killed in the same cycle as a threat ----
  logic key_live, dbg_live;
  assign key_live      = (state_q == ST_KEY_LIVE) && !threat;
  assign dbg_live      = (state_q == ST_DBG_OPEN) && !threat;
  assign key_o         = key_live ? key_q : '0;
  assign key_valid_o   = key_live ? MUBI4_TRUE : MUBI4_FALSE;
  assign dbg_en_o      = dbg_live ? MUBI4_TRUE : MUBI4_FALSE;
  assign fatal_alert_o = (state_q == ST_LOCKOUT);

`ifdef SKDL_ASSERT
  // Helper: remembers that the boot ROM reported a verified image.
  logic boot_ok_seen_q;
  always_ff @(posedge clk_i or negedge rst_ni) begin
    if (!rst_ni) boot_ok_seen_q <= 1'b0;
    else if (boot_done_i && boot_pass_i == MUBI4_TRUE) boot_ok_seen_q <= 1'b1;
  end

  // Every property is clocked on clk_i and disabled during reset.
  // (Written out per property rather than with "default disable iff",
  //  so it also runs on Verilator 5.0x and other open-source tools.)

  // A1: the key and debug are never live together.
  a_key_dbg_mutex: assert property (@(posedge clk_i) disable iff (!rst_ni)
    !(key_valid_o == MUBI4_TRUE && dbg_en_o == MUBI4_TRUE));

  // A2: the key bus is all-zero whenever the key is not valid.
  a_key_zero_when_invalid: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (key_valid_o != MUBI4_TRUE) |-> (key_o == '0));

  // A3: no key without a verified boot first.
  a_key_needs_boot: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (key_valid_o == MUBI4_TRUE) |-> boot_ok_seen_q);

  // A4: no key in TEST_UNLOCKED or RMA.
  a_no_key_test_rma: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (otp_ready_i && (lc_test || lc_rma)) |-> (key_valid_o == MUBI4_FALSE));

  // A5: a rollback attempt ends in LOCKOUT.
  a_rollback_locks: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (state_q == ST_CHK_VER && fw_ver_i < otp_min_ver_i) |=> (state_q == ST_LOCKOUT));

  // A6: bad OTP integrity ends in LOCKOUT.
  a_otp_bad_locks: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (state_q == ST_LOAD_OTP && otp_ready_i && !otp_integrity_ok_i) |=> (state_q == ST_LOCKOUT));

  // A7: a glitch kills the key in the same cycle and locks on the next.
  a_glitch_kills_key: assert property (@(posedge clk_i) disable iff (!rst_ni)
    glitch_alert_i |-> (key_o == '0));
  a_glitch_locks:     assert property (@(posedge clk_i) disable iff (!rst_ni)
    glitch_alert_i |=> (state_q == ST_LOCKOUT));

  // A8: LOCKOUT is terminal.
  a_lockout_sticky: assert property (@(posedge clk_i) disable iff (!rst_ni)
    (state_q == ST_LOCKOUT) |=> (state_q == ST_LOCKOUT));

  // A9: in DEV/PROD, debug opens only right after a successful auth.
  a_dbg_needs_auth: assert property (@(posedge clk_i) disable iff (!rst_ni)
    ($rose(dbg_en_o == MUBI4_TRUE) && (lc_dev || lc_prod))
      |-> $past(dbg_auth_done_i && dbg_auth_ok_i == MUBI4_TRUE));

  // Coverage: prove the interesting paths are actually reached.
  c_key_live:      cover property (@(posedge clk_i) disable iff (!rst_ni)
    state_q == ST_KEY_LIVE);
  c_dbg_after_key: cover property (@(posedge clk_i) disable iff (!rst_ni)
    $past(state_q) == ST_KEY_LIVE && state_q == ST_DBG_OPEN);
  c_auth_lockout:  cover property (@(posedge clk_i) disable iff (!rst_ni)
    fail_inc && fail_cnt_q == CNT_W'(MAX_AUTH_FAILS - 1));
  c_rollback:      cover property (@(posedge clk_i) disable iff (!rst_ni)
    state_q == ST_CHK_VER && fw_ver_i < otp_min_ver_i);
  c_glitch_live:   cover property (@(posedge clk_i) disable iff (!rst_ni)
    state_q == ST_KEY_LIVE && glitch_alert_i);
`endif

endmodule

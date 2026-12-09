// ---------------------------------------------------------------------------
// tb_skdl : self-checking testbench for skdl_ctrl
//   * Directed tests (spec requirements R1..R7)
//   * Randomized scenarios checked against a reference model
//   * Fault injection: every 1-bit and 2-bit flip of the FSM state register
//   * Cycle-by-cycle invariant checker (works even without SVA support)
//   Run with +showcase to dump a short VCD for waveform plots.
// ---------------------------------------------------------------------------
`timescale 1ns/1ps
module tb_skdl;
  import skdl_pkg::*;

  localparam int KEY_W   = 256;
  localparam int N_RAND  = 5000;
  localparam int EXP_KEY = 0, EXP_DBG = 1, EXP_LOCK = 2;

  // ---------------- clock / reset ----------------
  logic clk = 1'b0;
  logic rst_n = 1'b0;
  always #5 clk = ~clk;

  // ---------------- DUT signals ----------------
  logic             otp_ready, otp_ok;
  lc_state_t        lc;
  logic [7:0]       min_ver, fw_ver;
  logic [KEY_W-1:0] otp_key, key;
  logic             boot_done, auth_done, glitch, scan;
  mubi4_t           boot_pass, auth_ok, key_valid, dbg_en;
  logic             fatal;

`ifdef GLS
  skdl_ctrl dut (                 // gate-level netlist: parameters already folded in
`else
  skdl_ctrl #(.KEY_W(KEY_W), .MAX_AUTH_FAILS(3)) dut (
`endif
    .clk_i(clk), .rst_ni(rst_n),
    .otp_ready_i(otp_ready), .otp_integrity_ok_i(otp_ok), .lc_state_i(lc),
    .otp_min_ver_i(min_ver), .otp_key_i(otp_key),
    .boot_done_i(boot_done), .boot_pass_i(boot_pass), .fw_ver_i(fw_ver),
    .dbg_auth_done_i(auth_done), .dbg_auth_ok_i(auth_ok),
    .glitch_alert_i(glitch), .scan_mode_i(scan),
    .key_o(key), .key_valid_o(key_valid), .dbg_en_o(dbg_en), .fatal_alert_o(fatal)
  );

  // ---------------- scenario variables ----------------
  lc_state_t  s_lc;
  logic       s_otp_ok, s_scan, s_scan_early;
  mubi4_t     s_boot;
  logic [7:0] s_fw, s_min;
  int         s_nauth;
  mubi4_t     s_auth [0:4];
  int         glitch_at;      // cycle number of a 1-cycle glitch, -1 = none
  int         cyc;
  logic       glitch_seen;

  logic [5:0] flipped;           // module-level so it can drive a force
  int n_tests = 0, n_fail = 0, n_inv_err = 0;
  int hist [0:2];

  // ---------------- cycle counter and glitch driver ----------------
  always @(posedge clk) cyc <= rst_n ? cyc + 1 : 0;
  always @(negedge clk) begin
    glitch <= (rst_n && cyc == glitch_at);
    if (rst_n && cyc == glitch_at) glitch_seen <= 1'b1;
  end

  // ---------------- invariant checker (every cycle) ----------------
  always @(posedge clk) if (rst_n) begin
    if (key_valid == MUBI4_TRUE && dbg_en == MUBI4_TRUE) begin
      n_inv_err++; $display("INVARIANT FAIL @%0t: key and debug both live", $time);
    end
    if (key_valid != MUBI4_TRUE && key != '0) begin
      n_inv_err++; $display("INVARIANT FAIL @%0t: key bus non-zero while invalid", $time);
    end
    if (glitch && key != '0) begin
      n_inv_err++; $display("INVARIANT FAIL @%0t: key non-zero during glitch", $time);
    end
    if (key_valid != MUBI4_TRUE && key_valid != MUBI4_FALSE) begin
      n_inv_err++; $display("INVARIANT FAIL @%0t: key_valid not a legal mubi code", $time);
    end
  end


  // ---------------- FSM arc coverage monitor ----------------
  // Records every state-to-state transition of the DUT (sampled at negedge).
  localparam logic [5:0] S_RESET = 6'b000111, S_LOAD = 6'b011001, S_WAIT = 6'b011110,
                         S_CHK   = 6'b101010, S_KEY  = 6'b101101, S_DBG  = 6'b110011,
                         S_LOCK  = 6'b110100;
  bit         arc_hit [0:63][0:63];
  logic [5:0] prev_state = S_RESET;
  int         n_illegal_recover = 0;
  always @(negedge clk) begin
    if (rst_n && prev_state != dut.state_q) begin
      arc_hit[prev_state][dut.state_q] = 1'b1;
      if (dut.state_q == S_LOCK &&
          prev_state != S_RESET && prev_state != S_LOAD && prev_state != S_WAIT &&
          prev_state != S_CHK && prev_state != S_KEY && prev_state != S_DBG)
        n_illegal_recover++;
    end
    prev_state = dut.state_q;
  end

  task automatic report_arc_coverage();
    logic [5:0] fr [0:11];
    logic [5:0] to [0:11];
    string      nm [0:11];
    int hit;
    fr[0]=S_RESET; to[0]=S_LOAD;  nm[0]="RESET->LOAD_OTP";
    fr[1]=S_RESET; to[1]=S_LOCK;  nm[1]="RESET->LOCKOUT (early scan/glitch)";
    fr[2]=S_LOAD;  to[2]=S_WAIT;  nm[2]="LOAD_OTP->WAIT_BOOT";
    fr[3]=S_LOAD;  to[3]=S_LOCK;  nm[3]="LOAD_OTP->LOCKOUT (OTP/lifecycle bad)";
    fr[4]=S_WAIT;  to[4]=S_CHK;   nm[4]="WAIT_BOOT->CHK_VER";
    fr[5]=S_WAIT;  to[5]=S_LOCK;  nm[5]="WAIT_BOOT->LOCKOUT (boot fail)";
    fr[6]=S_CHK;   to[6]=S_KEY;   nm[6]="CHK_VER->KEY_LIVE";
    fr[7]=S_CHK;   to[7]=S_DBG;   nm[7]="CHK_VER->DBG_OPEN (TEST/RMA)";
    fr[8]=S_CHK;   to[8]=S_LOCK;  nm[8]="CHK_VER->LOCKOUT (rollback)";
    fr[9]=S_KEY;   to[9]=S_DBG;   nm[9]="KEY_LIVE->DBG_OPEN (auth ok)";
    fr[10]=S_KEY;  to[10]=S_LOCK; nm[10]="KEY_LIVE->LOCKOUT (auth/glitch)";
    fr[11]=S_DBG;  to[11]=S_LOCK; nm[11]="DBG_OPEN->LOCKOUT (threat)";
    hit = 0;
    for (int i = 0; i < 12; i++) begin
      $display("  %s %s", arc_hit[fr[i]][to[i]] ? "[x]" : "[ ]", nm[i]);
      if (arc_hit[fr[i]][to[i]]) hit++;
    end
    $display("FSM arc coverage   : %0d / 12 legal arcs", hit);
    $display("Illegal->LOCKOUT   : %0d recoveries observed", n_illegal_recover);
  endtask

  // ---------------- reference model ----------------
  function automatic int model();
    int  fails;
    logic known;
    known = (s_lc == LC_TEST_UNLOCKED) || (s_lc == LC_DEV) ||
            (s_lc == LC_PROD) || (s_lc == LC_RMA);
    if (s_scan_early)                              return EXP_LOCK;
    if (glitch_seen)                               return EXP_LOCK;
    if (!s_otp_ok || !known)                       return EXP_LOCK;
    if (s_boot != MUBI4_TRUE)                      return EXP_LOCK;
    if (s_fw < s_min)                              return EXP_LOCK;
    if (s_scan && s_lc != LC_TEST_UNLOCKED)        return EXP_LOCK;
    if (s_lc == LC_TEST_UNLOCKED || s_lc == LC_RMA) return EXP_DBG;
    fails = 0;
    for (int i = 0; i < s_nauth; i++) begin
      if (s_auth[i] == MUBI4_TRUE) return EXP_DBG;
      else if (s_auth[i] == MUBI4_FALSE) begin
        fails++;
        if (fails == 3) return EXP_LOCK;
      end
      else return EXP_LOCK;
    end
    return EXP_KEY;
  endfunction

  // ---------------- drive one complete scenario ----------------
  task automatic wait_cycles(input int n);
    repeat (n) @(negedge clk);
  endtask

  task automatic run_scenario(input string name);
    int exp_code, got_code;
    // idle inputs, fresh random key
    @(negedge clk);
    rst_n = 1'b0; otp_ready = 0; otp_ok = 0; lc = '0; min_ver = '0;
    boot_done = 0; boot_pass = MUBI4_FALSE; fw_ver = '0;
    auth_done = 0; auth_ok = MUBI4_FALSE; scan = s_scan_early;
    for (int i = 0; i < KEY_W / 32; i++) otp_key[i*32 +: 32] = $urandom;
    wait_cycles(3);
    glitch_seen = 1'b0;
    rst_n = 1'b1;
    wait_cycles(2);
    // OTP shadow load completes
    otp_ready = 1; otp_ok = s_otp_ok; lc = s_lc; min_ver = s_min;
    wait_cycles(3);
    // boot ROM verdict (1-cycle pulse)
    boot_done = 1; boot_pass = s_boot; fw_ver = s_fw;
    wait_cycles(1);
    boot_done = 0;
    wait_cycles(3);
    // debug authentication attempts
    for (int i = 0; i < s_nauth; i++) begin
      auth_done = 1; auth_ok = s_auth[i];
      wait_cycles(1);
      auth_done = 0; auth_ok = MUBI4_FALSE;
      wait_cycles(2);
    end
    if (s_scan) scan = 1;
    wait_cycles(4);

    // classify what the DUT ended in
    if (fatal && key == '0 && key_valid == MUBI4_FALSE && dbg_en == MUBI4_FALSE)
      got_code = EXP_LOCK;
    else if (dbg_en == MUBI4_TRUE && key == '0 && key_valid == MUBI4_FALSE && !fatal)
      got_code = EXP_DBG;
    else if (key_valid == MUBI4_TRUE && key == otp_key && dbg_en == MUBI4_FALSE && !fatal)
      got_code = EXP_KEY;
    else
      got_code = -1;

    exp_code = model();
    n_tests++;
    if (got_code >= 0) hist[got_code]++;
    if (got_code != exp_code) begin
      n_fail++;
      $display("FAIL %-28s expected=%0d got=%0d (lc=%h boot=%b fw=%0d min=%0d nauth=%0d glitch=%0b)",
               name, exp_code, got_code, s_lc, s_boot, s_fw, s_min, s_nauth, glitch_seen);
    end else if (name != "random") begin
      $display("PASS %-28s -> %s", name,
               exp_code == EXP_KEY ? "KEY_LIVE" : exp_code == EXP_DBG ? "DBG_OPEN" : "LOCKOUT");
    end
    scan = 0;
  endtask

  // default "good PROD boot" settings
  task automatic set_defaults();
    s_lc = LC_PROD; s_otp_ok = 1; s_boot = MUBI4_TRUE; s_fw = 8'd5; s_min = 8'd4;
    s_nauth = 0; s_scan = 0; s_scan_early = 0; glitch_at = -1;
    for (int i = 0; i < 5; i++) s_auth[i] = MUBI4_FALSE;
  endtask

  // random multi-bit boolean: mostly legal, sometimes corrupted
  function automatic mubi4_t rand_mubi(input int pct_true, input int pct_false);
    int r;
    r = $urandom_range(99);
    if (r < pct_true)             return MUBI4_TRUE;
    if (r < pct_true + pct_false) return MUBI4_FALSE;
    return mubi4_t'($urandom_range(15));
  endfunction

  // ---------------- fault injection on the state register ----------------
  task automatic inject_state_faults();
    logic [5:0] legal [0:6];
    int n_inj, n_ok;
    legal[0] = 6'b000111; legal[1] = 6'b011001; legal[2] = 6'b011110;
    legal[3] = 6'b101010; legal[4] = 6'b101101; legal[5] = 6'b110011;
    legal[6] = 6'b110100;
    n_inj = 0; n_ok = 0;
    for (int s = 0; s < 7; s++)
      for (int b1 = 0; b1 < 6; b1++)
        for (int b2 = b1; b2 < 6; b2++) begin
          // bring the DUT to KEY_LIVE with a real key
          set_defaults();
          run_scenario("random");     // silent: classified like a random test
          flipped = legal[s] ^ (6'b1 << b1) ^ ((b2 != b1) ? (6'b1 << b2) : 6'b0);
          @(negedge clk);
          force dut.state_q = flipped;
          @(negedge clk);
          release dut.state_q;
          if (key != '0) begin
            n_inv_err++;
            $display("FAULT FAIL: key visible in illegal state %b", flipped);
          end
          @(negedge clk);
          n_inj++;
          if (fatal && key == '0 && dbg_en == MUBI4_FALSE) n_ok++;
          else $display("FAULT FAIL: state %b (from %b, bits %0d/%0d) did not lock out",
                        flipped, legal[s], b1, b2);
        end
    $display("FAULT INJECTION: %0d / %0d single- and double-bit state flips -> LOCKOUT, key zero",
             n_ok, n_inj);
    if (n_ok != n_inj) n_fail++;
  endtask

  // ---------------- mid-operation reset ----------------
  task automatic reset_in_key_live();
    set_defaults();
    run_scenario("PROD happy path (pre-reset)");
    @(negedge clk); rst_n = 0;
    @(negedge clk);
    n_tests++;
    if (key == '0 && key_valid == MUBI4_FALSE && dbg_en == MUBI4_FALSE)
      $display("PASS %-28s -> key zero, debug off", "reset while KEY_LIVE");
    else begin
      n_fail++; $display("FAIL reset while KEY_LIVE");
    end
    rst_n = 1;
  endtask

  // ---------------- showcase scenarios for waveform plots ----------------
  task automatic showcase();
    $dumpfile("skdl_showcase.vcd");
    $dumpvars(0, tb_skdl);
    // 1) PROD: boot ok -> key live -> 2 failed auths -> successful auth -> debug
    set_defaults();
    s_nauth = 3; s_auth[0] = MUBI4_FALSE; s_auth[1] = MUBI4_FALSE; s_auth[2] = MUBI4_TRUE;
    run_scenario("showcase: auth after 2 fails");
    // 2) PROD: key live, then a voltage glitch
    set_defaults();
    glitch_at = 11;                 // a few cycles after the key goes live
    run_scenario("showcase: glitch in KEY_LIVE");
    // 3) PROD: rollback attempt
    set_defaults(); s_fw = 8'd3;
    run_scenario("showcase: rollback fw3<min4");
    $finish;
  endtask

  // ---------------- main ----------------
  initial begin
    for (int i = 0; i < 3; i++) hist[i] = 0;
    cyc = 0; glitch = 0;
    if ($test$plusargs("showcase")) showcase();   // ends with $finish
    else run_regression();
  end

  task automatic run_regression();

    $display("=== Directed tests ===");
    set_defaults();                                          run_scenario("D1 PROD happy path");
    set_defaults(); s_fw = 8'd4;                             run_scenario("D1b fw == min_ver");
    set_defaults(); s_fw = 8'd3;                             run_scenario("D2 rollback fw<min");
    set_defaults(); s_boot = MUBI4_FALSE;                    run_scenario("D3 boot FALSE");
    for (int v = 0; v < 16; v++) begin
      if (v != int'(MUBI4_TRUE) && v != int'(MUBI4_FALSE)) begin   // skip the two legal codes
        set_defaults(); s_boot = v[3:0];
        run_scenario($sformatf("D3 boot corrupted %b", s_boot));
      end
    end
    set_defaults(); s_otp_ok = 0;                            run_scenario("D4 OTP integrity fail");
    set_defaults(); s_lc = LC_SCRAP;                         run_scenario("D5 lifecycle SCRAP");
    set_defaults(); s_lc = 16'h0000;                         run_scenario("D5 lifecycle all-zero");
    for (int b = 0; b < 16; b++) begin
      set_defaults(); s_lc = LC_PROD ^ (16'h1 << b);         run_scenario($sformatf("D5 PROD bit%0d flipped", b));
    end
    set_defaults(); s_nauth = 1; s_auth[0] = MUBI4_TRUE;     run_scenario("D6 PROD debug unlock");
    set_defaults(); s_nauth = 3;                             run_scenario("D7 3 failed auths");
    set_defaults(); s_nauth = 3; s_auth[2] = MUBI4_TRUE;     run_scenario("D7b 2 fails then OK");
    set_defaults(); s_nauth = 1; s_auth[0] = 4'b0111;        run_scenario("D7c auth corrupted");
    set_defaults(); s_lc = LC_TEST_UNLOCKED;                 run_scenario("D8 TEST_UNLOCKED");
    set_defaults(); s_lc = LC_RMA;                           run_scenario("D8 RMA");
    set_defaults(); s_lc = LC_DEV;                           run_scenario("D8 DEV happy path");
    for (int g = 0; g < 30; g += 3) begin
      set_defaults(); s_nauth = 1; s_auth[0] = MUBI4_TRUE; glitch_at = g;
      run_scenario($sformatf("D9 glitch at cycle %0d", g));
    end
    set_defaults(); s_scan = 1;                              run_scenario("D10 scan in PROD");
    set_defaults(); s_lc = LC_TEST_UNLOCKED; s_scan = 1;     run_scenario("D10 scan in TEST (legal)");
    set_defaults(); s_lc = LC_TEST_UNLOCKED; s_scan_early=1; run_scenario("D10 scan before OTP ready");
    reset_in_key_live();

    $display("=== Fault injection ===");
    inject_state_faults();

    $display("=== %0d randomized scenarios ===", N_RAND);
    for (int t = 0; t < N_RAND; t++) begin
      int r;
      set_defaults();
      r = $urandom_range(99);
      s_lc = (r < 40) ? LC_PROD : (r < 60) ? LC_DEV : (r < 70) ? LC_RMA :
             (r < 80) ? LC_TEST_UNLOCKED : (r < 85) ? LC_SCRAP : lc_state_t'($urandom);
      s_otp_ok = ($urandom_range(99) < 95);
      s_boot   = rand_mubi(70, 15);
      s_min    = $urandom_range(0, 31);
      s_fw     = ($urandom_range(99) < 20) ? $urandom_range(0, 31) : s_min + $urandom_range(0, 3);
      s_nauth  = $urandom_range(0, 5);
      for (int i = 0; i < 5; i++) s_auth[i] = rand_mubi(30, 60);
      glitch_at = ($urandom_range(99) < 15) ? $urandom_range(0, 40) : -1;
      s_scan   = ($urandom_range(99) < 5);
      run_scenario("random");
    end

    $display("=== FSM coverage ===");
    report_arc_coverage();
    $display("=== SUMMARY ===");
    $display("Scenarios run      : %0d", n_tests);
    $display("Outcomes           : KEY_LIVE=%0d  DBG_OPEN=%0d  LOCKOUT=%0d", hist[0], hist[1], hist[2]);
    $display("Scoreboard failures: %0d", n_fail);
    $display("Invariant failures : %0d", n_inv_err);
    if (n_fail == 0 && n_inv_err == 0) $display("RESULT: ALL TESTS PASSED");
    else                               $display("RESULT: FAILURES DETECTED");
    $finish;
  endtask
endmodule

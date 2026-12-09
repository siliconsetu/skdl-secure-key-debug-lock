// ---------------------------------------------------------------------------
// tb_netlist_faults : encoding-agnostic fault injection on a synthesized netlist
//
// Brings the DUT to KEY_LIVE (PROD, verified boot), then flips ONE bit of
// whatever state register the netlist actually has (dut.state_q, any width),
// holds it for one cycle, and checks that the block locks out with the key
// cleared. Repeats for every state bit. Works for the sparse 6-bit encoding
// and for a re-encoded (e.g. one-hot) FSM, so it can tell them apart.
//
// Compile with +define+STATE_W=<width of dut.state_q in the netlist>.
// ---------------------------------------------------------------------------
`timescale 1ns/1ps
`ifndef STATE_W
  `define STATE_W 6
`endif
module tb_netlist_faults;
  import skdl_pkg::*;

  logic clk = 0, rst_n = 0;
  always #5 clk = ~clk;

  logic otp_ready = 0, otp_ok = 0, boot_done = 0, auth_done = 0, glitch = 0, scan = 0;
  lc_state_t lc = '0;
  logic [7:0] min_ver = '0, fw_ver = '0;
  logic [255:0] otp_key, key;
  mubi4_t boot_pass = MUBI4_FALSE, auth_ok = MUBI4_FALSE, key_valid, dbg_en;
  logic fatal;

  skdl_ctrl dut (
    .clk_i(clk), .rst_ni(rst_n),
    .otp_ready_i(otp_ready), .otp_integrity_ok_i(otp_ok), .lc_state_i(lc),
    .otp_min_ver_i(min_ver), .otp_key_i(otp_key),
    .boot_done_i(boot_done), .boot_pass_i(boot_pass), .fw_ver_i(fw_ver),
    .dbg_auth_done_i(auth_done), .dbg_auth_ok_i(auth_ok),
    .glitch_alert_i(glitch), .scan_mode_i(scan),
    .key_o(key), .key_valid_o(key_valid), .dbg_en_o(dbg_en), .fatal_alert_o(fatal)
  );

  logic [`STATE_W-1:0] live_code, bad_code;
  int n_ok = 0, n_leak = 0, n_dbg = 0;

  task automatic boot_to_key_live();
    @(negedge clk);
    rst_n = 0; otp_ready = 0; boot_done = 0;
    for (int i = 0; i < 8; i++) otp_key[i*32 +: 32] = $urandom | 32'h1;
    repeat (3) @(negedge clk);
    rst_n = 1;
    repeat (2) @(negedge clk);
    otp_ready = 1; otp_ok = 1; lc = LC_PROD; min_ver = 8'd4;
    repeat (3) @(negedge clk);
    boot_done = 1; boot_pass = MUBI4_TRUE; fw_ver = 8'd5;
    @(negedge clk); boot_done = 0;
    repeat (3) @(negedge clk);
  endtask

  initial begin
    for (int b = 0; b < `STATE_W; b++) begin
      boot_to_key_live();
      if (key_valid != MUBI4_TRUE) $fatal(1, "did not reach KEY_LIVE");
      live_code = dut.state_q;
      bad_code  = live_code ^ (`STATE_W'(1) << b);
      force dut.state_q = bad_code;
      @(negedge clk);
      release dut.state_q;
      repeat (2) @(negedge clk);
      if (fatal && key == '0 && dbg_en == MUBI4_FALSE) begin
        n_ok++;
        $display("bit %0d: %b -> %b : LOCKOUT, key cleared", b, live_code, bad_code);
      end else begin
        if (key != '0)              n_leak++;
        if (dbg_en == MUBI4_TRUE)   n_dbg++;
        $display("bit %0d: %b -> %b : NO LOCKOUT (fatal=%0b key_nonzero=%0b dbg_en=%b, state now %b)",
                 b, live_code, bad_code, fatal, key != '0, dbg_en, dut.state_q);
      end
    end
    $display("SUMMARY state_w=%0d  single-bit flips from KEY_LIVE: %0d/%0d locked out, %0d left key visible, %0d opened debug",
             `STATE_W, n_ok, `STATE_W, n_leak, n_dbg);
    $finish;
  end
endmodule

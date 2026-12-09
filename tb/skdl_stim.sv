import skdl_pkg::*;

class skdl_stim;

  rand lc_state_t   lc;
  rand bit          otp_ok;
  rand mubi4_t      boot_pass;
  rand bit          rollback;
  rand logic [7:0]  fw_ver, min_ver;
  rand mubi4_t      auth_ok[];        // one entry per debug-auth attempt
  rand bit          do_glitch;
  rand int unsigned glitch_cycle;

  // Mostly legal lifecycles, plus corrupted codes to test the decoder.
  constraint c_lc {
    lc dist { LC_PROD := 40, LC_DEV := 20, LC_RMA := 10,
              LC_TEST_UNLOCKED := 10, LC_SCRAP := 5,
              [16'h0000:16'hFFFF] :/ 15 };
  }
  constraint c_otp  { otp_ok dist { 1 := 95, 0 := 5 }; }

  // Mostly TRUE/FALSE, but also every other 4-bit code (glitched values).
  constraint c_boot {
    boot_pass dist { MUBI4_TRUE := 70, MUBI4_FALSE := 15, [4'h0:4'hF] :/ 15 };
  }

  constraint c_ver {
    rollback dist { 0 := 80, 1 := 20 };
    rollback  -> fw_ver <  min_ver;
    !rollback -> fw_ver >= min_ver;
  }

  constraint c_auth {
    auth_ok.size() inside {[0:5]};
    foreach (auth_ok[i])
      auth_ok[i] dist { MUBI4_TRUE := 30, MUBI4_FALSE := 60, [4'h0:4'hF] :/ 10 };
  }

  constraint c_glitch {
    do_glitch dist { 0 := 85, 1 := 15 };
    glitch_cycle inside {[0:200]};
  }
endclass

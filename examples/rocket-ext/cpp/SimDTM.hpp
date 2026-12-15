#pragma once
#include <cpp/pyc_bits.hpp>

// Idle DTM: no DMI transaction is issued and exit stays 0.  A full DTM
// (JTAG/DPI) needs the rocket-chip SimDTM implementation.
struct SimDTM {
  pyc::cpp::Wire<1> clk;
  pyc::cpp::Wire<1> reset;
  pyc::cpp::Wire<1> debug_req_ready;
  pyc::cpp::Wire<1> debug_resp_valid;
  pyc::cpp::Wire<32> debug_resp_bits_data;
  pyc::cpp::Wire<2> debug_resp_bits_resp;

  pyc::cpp::Wire<1> debug_req_valid;
  pyc::cpp::Wire<7> debug_req_bits_addr;
  pyc::cpp::Wire<32> debug_req_bits_data;
  pyc::cpp::Wire<2> debug_req_bits_op;
  pyc::cpp::Wire<1> debug_resp_ready;
  pyc::cpp::Wire<32> exit;

  void eval() {
    debug_req_valid = pyc::cpp::Wire<1>(0);
    debug_req_bits_addr = pyc::cpp::Wire<7>(0);
    debug_req_bits_data = pyc::cpp::Wire<32>(0);
    debug_req_bits_op = pyc::cpp::Wire<2>(0);
    debug_resp_ready = pyc::cpp::Wire<1>(1);
    exit = pyc::cpp::Wire<32>(0);
  }
  void tick_sample() {}
  void tick_commit() {}
};

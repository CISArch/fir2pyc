// dut_verilog_run.cpp - Verilator driver for the pycc-generated Verilog model (SocTop from
// gen_dut_verilog_tb.py).
//
// This model is FIRRTL -> fir2pyc -> pyc MLIR -> `pycc --emit=verilog` -> Verilator. It shares the
// fir2pyc lowering with the pycc C++ model but not the C++ back-end, so comparing it against the
// firtool golden isolates where any divergence comes from:
//   pycc-Verilog == golden, C++ != golden  ->  pycc C++ emission/scheduling
//   pycc-Verilog != golden                 ->  fir2pyc lowering (or pycc Verilog emission)
//
// Cycle protocol and observation contract are identical to gold_run.cpp / soc_run.cpp: 100 reset
// cycles, one eval on clock=0 and one on clock=1 per cycle, tohost (word 8192 = 0x80010000)
// sampled right after the rising edge, +tail cycles after the program ends, then the first
// +sig_words words of main memory are dumped.
//
// Usage: dut_verilog_run +memhex=<img.hex> [+tohost_word=<n>] [+maxcycles=<n>] [+reset_cycles=<n>]
//                  [+tail=<n>] [+sig_words=<n>] [+sig_dump=<file>]
// Exit code: 0 = program passed (tohost == 1); 2 = program failed; 3 = timeout; 4 = usage.
#include "VSocTop.h"
#include "verilated.h"
#include "VSocTop___024root.h"
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>

static VSocTop *top;

// fir2pyc lowers AXI4RAM.mem (UInt<8>[8], 2^25 words) into 8 byte-wide memories. The live
// SimAXIMem instance is the `_rst_i1` reset-variant module, so the lane instances are named
// AXI4RAM_rst_i1_mem_1..8 inside mem__inst.srams__inst; each is a pyc_sync_mem_nm whose storage
// array is `mem` (public on the Verilator root object).
//
// Lane numbering (same as soc_run.cpp MainMem): fir2pyc names a FIRRTL vector-of-UInt by
// VECTOR INDEX, so mem_1 = data[7:0] ... mem_8 = data[63:56] (matches firtool's
// `wdata_0 = data[7:0]`). The generated read / write / strobe logic all use that mapping, so
// this image loader has to match it. (Before the fir2pyc fix the lanes were numbered in
// emission order, MSB first, and an image loaded this way came out byte-swapped.)
#define MEM_LANE(k) \
  (top->rootp->SocTop__DOT__dut__DOT__mem___05Finst__DOT__srams___05Finst__DOT__AXI4RAM_rst_i1_mem_##k##__DOT__mem)

static void poke_word(uint64_t w, uint64_t v) {
  MEM_LANE(1)[w] = (uint8_t)v;
  MEM_LANE(2)[w] = (uint8_t)(v >> 8);
  MEM_LANE(3)[w] = (uint8_t)(v >> 16);
  MEM_LANE(4)[w] = (uint8_t)(v >> 24);
  MEM_LANE(5)[w] = (uint8_t)(v >> 32);
  MEM_LANE(6)[w] = (uint8_t)(v >> 40);
  MEM_LANE(7)[w] = (uint8_t)(v >> 48);
  MEM_LANE(8)[w] = (uint8_t)(v >> 56);
}
static uint64_t peek_word(uint32_t w) {
  return (uint64_t)MEM_LANE(1)[w] | ((uint64_t)MEM_LANE(2)[w] << 8) | ((uint64_t)MEM_LANE(3)[w] << 16) |
         ((uint64_t)MEM_LANE(4)[w] << 24) | ((uint64_t)MEM_LANE(5)[w] << 32) | ((uint64_t)MEM_LANE(6)[w] << 40) |
         ((uint64_t)MEM_LANE(7)[w] << 48) | ((uint64_t)MEM_LANE(8)[w] << 56);
}

static const char *plusarg(int argc, char **argv, const char *name) {
  for (int i = 1; i < argc; i++)
    if (!strncmp(argv[i], name, strlen(name)) && argv[i][strlen(name)] == '=') return argv[i] + strlen(name) + 1;
  return nullptr;
}

int main(int argc, char **argv) {
  Verilated::commandArgs(argc, argv);
  const char *s;
  uint32_t tohost_word = (s = plusarg(argc, argv, "+tohost_word")) ? strtoul(s, nullptr, 0) : 8192;
  uint64_t maxcycles = (s = plusarg(argc, argv, "+maxcycles")) ? strtoull(s, nullptr, 0) : 20000000;
  int reset_cycles = (s = plusarg(argc, argv, "+reset_cycles")) ? atoi(s) : 100;
  uint32_t sig_words = (s = plusarg(argc, argv, "+sig_words")) ? strtoul(s, nullptr, 0) : 0x20000;
  uint64_t tail = (s = plusarg(argc, argv, "+tail")) ? strtoull(s, nullptr, 0) : 50000;
  const char *dump = plusarg(argc, argv, "+sig_dump");
  const char *hex = plusarg(argc, argv, "+memhex");
  if (!hex) { fprintf(stderr, "need +memhex=<image>\n"); return 4; }

  top = new VSocTop;
  top->clock = 0; top->reset = 1;
  top->eval();

  // Load the image before the first clock edge (the memories zero-initialise at time 0).
  {
    std::ifstream f(hex);
    if (!f) { fprintf(stderr, "cannot open %s\n", hex); return 4; }
    std::string line; uint64_t cur = 0; int n = 0;
    while (std::getline(f, line)) {
      size_t a = line.find_first_not_of(" \t\r\n");
      if (a == std::string::npos) continue;
      line = line.substr(a);
      if (line[0] == '@') { cur = strtoull(line.c_str() + 1, nullptr, 16); continue; }
      if (line[0] == '/') continue;
      poke_word(cur++, strtoull(line.c_str(), nullptr, 16)); n++;
    }
    fprintf(stderr, "[mem] loaded %d words from %s\n", n, hex);
  }

  uint64_t cyc = 0, end_cyc = 0;
  int rc = 3;
  auto t0 = std::chrono::steady_clock::now();

  auto step = [&](int reset) {
    top->reset = reset;
    top->clock = 0; top->eval();
    top->clock = 1; top->eval();
    cyc++;
  };

  for (int i = 0; i < reset_cycles; i++) step(1);
  for (uint64_t i = 0; i < maxcycles; i++) {
    step(0);
    top->clock = 0; top->eval();
    uint64_t tohost = peek_word(tohost_word);
    if (!tohost) continue;
    bool ok = tohost == 1;
    end_cyc = cyc;
    printf("program end: cycle %llu (%llu after reset release), tohost=%llx -> %s\n", (unsigned long long)cyc,
           (unsigned long long)(cyc - reset_cycles), (unsigned long long)tohost, ok ? "PASS" : "FAIL");
    for (uint64_t k = 0; k < tail; k++) step(0);
    int nonzero = 0; FILE *f = dump ? fopen(dump, "w") : nullptr;
    for (uint32_t w = 0; w < sig_words; w++) {
      uint64_t v = peek_word(w);
      if (!v) continue;
      nonzero++;
      if (f) fprintf(f, "%x: %016llx\n", w, (unsigned long long)v);
    }
    if (f) fclose(f);
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("RESULT: %s — %llu cycles after reset release to tohost, %llu cycles total, %u words scanned, %d non-zero, %.1f kcycles/s (model)\n",
           ok ? "PASS" : "FAIL(code)", (unsigned long long)(end_cyc - reset_cycles), (unsigned long long)cyc, sig_words, nonzero,
           cyc / secs / 1000.0);
    rc = ok ? 0 : 2;
    break;
  }
  if (rc == 3) printf("RESULT: TIMEOUT — tohost still 0 after %llu cycles\n", (unsigned long long)maxcycles);
  top->final();
  delete top;
  return rc;
}

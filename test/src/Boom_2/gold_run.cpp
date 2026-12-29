// gold_run.cpp — Verilator golden driver for BoomTrimHarness (BOOM SoC).
//
// Mirrors soc_run.cpp (the fir2pyc -> pycc C++ driver) cycle for cycle: identical reset length,
// identical tohost observation (a plain word of main memory at 0x80010000, sampled after the
// rising edge), identical main-memory dump. No DMI boot: reset_vector is tied to 0x80000000
// inside the design, so the hart starts executing there once reset is released.
//
// Usage: gold_run +memhex=<img.hex> [+tohost_word=<n>] [+maxcycles=<n>] [+reset_cycles=<n>]
//                  [+tail=<n>] [+sig_words=<n>] [+sig_dump=<file>]
// Exit code: 0 = program passed (tohost == 1); 2 = program failed; 3 = timeout; 4 = usage.
#include "VSocTop.h"
#include "verilated.h"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>

static VSocTop *top;
static const char *plusarg(int argc, char **argv, const char *name) {
  for (int i = 1; i < argc; i++)
    if (!strncmp(argv[i], name, strlen(name)) && argv[i][strlen(name)] == '=') return argv[i] + strlen(name) + 1;
  return nullptr;
}
// 64-bit word read from main memory through the observational window (sig_base / sig_word).
static uint64_t mem_peek(uint32_t w) {
  top->sig_base = (w & 0x1FFFFFF);
  top->eval();
  return top->sig_word;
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
  const char *artrace = plusarg(argc, argv, "+artrace");
  FILE *arf = artrace ? fopen(artrace, "w") : nullptr;
  // Frontend fetch-data probe (same format as soc_run.cpp's +f1trace): ICache data, RVC
  // expanders, F3/F4 queue outputs, within [+fe_begin, +fe_end).
  const char *fetrace = plusarg(argc, argv, "+fetrace");
  FILE *fef = fetrace ? fopen(fetrace, "w") : nullptr;
  uint64_t fe_begin = (s = plusarg(argc, argv, "+fe_begin")) ? strtoull(s, nullptr, 0) : 0;
  uint64_t fe_end = (s = plusarg(argc, argv, "+fe_end")) ? strtoull(s, nullptr, 0) : ~0ull;
  if (!plusarg(argc, argv, "+memhex")) { fprintf(stderr, "need +memhex=<image>\n"); return 4; }

  top = new VSocTop;
  top->clock = 0; top->reset = 1; top->sig_base = 0;
  top->eval();

  uint64_t cyc = 0, end_cyc = 0;
  int rc = 3;
  auto t0 = std::chrono::steady_clock::now();

  auto step = [&](int reset) {
    top->reset = reset;
    top->clock = 0; top->eval();
    top->clock = 1; top->eval();
    cyc++;
    // Same sampling point as soc_run.cpp: after the rising edge (comb settled). Two observation
    // points per cycle: core-side AXI master port (ldut.mem_axi4) and top-level port (after SimAXIMem).
    if (arf) fprintf(arf, "%llu %u %llx %u %llx\n", (unsigned long long)cyc, (unsigned)top->arvalid_o,
                     (unsigned long long)top->araddr_o, (unsigned)top->core_arvalid_o, (unsigned long long)top->core_araddr_o);
    if (fef && !reset && cyc >= fe_begin && cyc < fe_end) {
      const unsigned f3i[4] = {(unsigned)top->fe_f3_insts_0, (unsigned)top->fe_f3_insts_1, (unsigned)top->fe_f3_insts_2, (unsigned)top->fe_f3_insts_3};
      const unsigned f3e[4] = {(unsigned)top->fe_f3_exp_0, (unsigned)top->fe_f3_exp_1, (unsigned)top->fe_f3_exp_2, (unsigned)top->fe_f3_exp_3};
      const unsigned f4i[4] = {(unsigned)top->fe_f4_insts_0, (unsigned)top->fe_f4_insts_1, (unsigned)top->fe_f4_insts_2, (unsigned)top->fe_f4_insts_3};
      const unsigned f4e[4] = {(unsigned)top->fe_f4_exp_0, (unsigned)top->fe_f4_exp_1, (unsigned)top->fe_f4_exp_2, (unsigned)top->fe_f4_exp_3};
      fprintf(fef, "%llu ic[v=%d d=%016llx] | r0a[in=%08x rvc=%d out=%08x] r0[in=%08x rvc=%d out=%08x] | r1[in=%08x rvc=%d out=%08x]\n",
              (unsigned long long)cyc, (unsigned)top->fe_ic_resp_valid, (unsigned long long)top->fe_bank_data,
              (unsigned)top->fe_r0a_in, (unsigned)top->fe_r0a_rvc, (unsigned)top->fe_r0a_out,
              (unsigned)top->fe_r0_in, (unsigned)top->fe_r0_rvc, (unsigned)top->fe_r0_out,
              (unsigned)top->fe_r1_in, (unsigned)top->fe_r1_rvc, (unsigned)top->fe_r1_out);
      fprintf(fef, "        f3[v=%d pc=%05llx i=%08x %08x %08x %08x e=%08x %08x %08x %08x]\n",
              (int)top->fe_f3_valid, (unsigned long long)top->fe_f3_pc,
              f3i[0], f3i[1], f3i[2], f3i[3], f3e[0], f3e[1], f3e[2], f3e[3]);
      fprintf(fef, "        f4[v=%d pc=%05llx i=%08x %08x %08x %08x e=%08x %08x %08x %08x]\n",
              (int)top->fe_f4_valid, (unsigned long long)top->fe_f4_pc,
              f4i[0], f4i[1], f4i[2], f4i[3], f4e[0], f4e[1], f4e[2], f4e[3]);
    }
  };

  for (int i = 0; i < reset_cycles; i++) step(1);
  for (uint64_t i = 0; i < maxcycles; i++) {
    step(0);
    top->clock = 0; top->eval();
    uint64_t tohost = top->tohost_word_o;
    if (tohost) {
      bool ok = tohost == 1;
      end_cyc = cyc;
      printf("program end: cycle %llu (%llu after reset release), tohost=%llx -> %s\n", (unsigned long long)cyc,
             (unsigned long long)(cyc - reset_cycles), (unsigned long long)tohost, ok ? "PASS" : "FAIL");
      for (uint64_t k = 0; k < tail; k++) step(0);
      int nonzero = 0; FILE *f = dump ? fopen(dump, "w") : nullptr;
      for (uint32_t wd = 0; wd < sig_words; wd++) {
        uint64_t v = mem_peek(wd);
        if (!v) continue;
        nonzero++;
        if (f) fprintf(f, "%x: %016llx\n", wd, (unsigned long long)v);
      }
      if (f) fclose(f);
      double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
      printf("RESULT: %s — %llu cycles after reset release to tohost, %llu cycles total, %u words scanned, %d non-zero, %.1f kcycles/s (model)\n",
             ok ? "PASS" : "FAIL(code)", (unsigned long long)(end_cyc - reset_cycles), (unsigned long long)cyc, sig_words, nonzero, cyc / secs / 1000.0);
      rc = ok ? 0 : 2;
      break;
    }
  }
  if (rc == 3) printf("RESULT: TIMEOUT — tohost still 0 after %llu cycles\n", (unsigned long long)maxcycles);
  if (arf) fclose(arf);
  if (fef) fclose(fef);
  top->final();
  delete top;
  return rc;
}

// soc_run.cpp — BOOM (BoomTrimHarness: MediumBOOM on the RocketChip ExampleRocketSystem perimeter,
// fir2pyc -> pycc C++ model) bare-metal program driver.
//
// Same observation contract as Rocket_1/soc_run.cpp: tohost is a plain word of main memory
// (0x80010000, word index 8192), peeked directly from the SimAXIMem byte lanes after every
// rising edge; after the program ends the first +sig_words words of main memory are dumped so the
// two models can be compared byte for byte.
//
// Differences from the Rocket driver: this configuration has no Boot ROM and no Debug module.
// reset_vector_0 is tied to 0x80000000 inside the design, so the hart simply starts executing
// there once reset is released -- no DMI boot sequence.
//
// Usage: soc_run +memhex=<img.hex> [+tohost_word=<n>] [+maxcycles=<n>] [+reset_cycles=<n>]
//                  [+tail=<n>] [+sig_words=<n>] [+sig_dump=<file>]
// Exit code: 0 = program passed (tohost == 1); 2 = program failed; 3 = timeout; 4 = usage.
#include "BoomTrimHarness_gen.cpp"
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

using Dut = pyc::gen::BoomTrimHarness;
// fir2pyc >= 353a8c1 lowers FIRRTL `smem` to pyc.sync_mem_nm (registered read, read_mode=forward);
// older fir2pyc lowered it to pyc.async_mem_nm (combinational read of the registered address).
// Both runtime classes expose a single entry as an integer, so the driver is written against a
// small accessor shim and MEM_KIND selects which one the generated model uses.
#ifndef MEM_KIND
#define MEM_KIND 2 // 1 = pycAsyncMemNM (old fir2pyc), 2 = pycSyncMemNM (fir2pyc >= PR #53)
#endif
#if MEM_KIND == 1
using Mem = pyc::cpp::pycAsyncMemNM<25, 8, 33554432, 1, 1>;
static inline uint8_t mem_peek_entry(const Mem *m, uint64_t w) { return m->peekByte(w); }
static inline void mem_poke_entry(Mem *m, uint64_t w, uint8_t b) { m->pokeByte(w, b); }
#else
using Mem = pyc::cpp::pycSyncMemNM<25, 8, 33554432, 1, 1, false>;
static inline uint8_t mem_peek_entry(const Mem *m, uint64_t w) { return (uint8_t)m->peekEntry(w); }
static inline void mem_poke_entry(Mem *m, uint64_t w, uint8_t b) { m->pokeEntry(w, b); }
#endif
// The live SimAXIMem instance in the design. fir2pyc emits a "_rst_i1" reset-variant module for
// every module that owns reset-tracked state and the top instantiates that variant, so the
// generated member names carry the suffix (MEM_PREFIX = "AXI4RAM_rst_i1_"). The base-named
// struct is still emitted but never instantiated.
#ifndef RAM_FIELD_PREFIX
#define RAM_FIELD_PREFIX AXI4RAM_rst_i1_mem_
#endif
#define PASTE_(a, b) a##b
#define PASTE(a, b) PASTE_(a, b)

// ---------------------------------------------------------------------------------------------
// Main memory: FIRRTL `smem mem : UInt<8>[8][33554432]` is lowered by fir2pyc to 8 byte-lane
// memories (one per lane), each holding one byte lane of every 64-bit word.
//
// Lane numbering: fir2pyc names the lanes of a FIRRTL vector-of-UInt `mem_1 .. mem_8` by
// VECTOR INDEX (mem_1 = mem[0] = data[7:0], mem_8 = mem[7] = data[63:56]), matching firtool's
// `wdata_0 = data[7:0]`. Read data, write data and write strobes all use that same mapping inside
// the generated model. (Before fir2pyc fix "mem lanes named by vector index" the lanes were
// numbered in emission order -- MSB lane first -- so an image loaded this way came out
// byte-swapped; see tests/test_mem_abi.py::test_vector_mem_lanes_named_by_vector_index.)
// Word index w, byte j (bits [8j+7:8j]) lives in lane index j, i.e. field mem_{j+1}.
struct MainMem {
  Mem *lane[8];
  explicit MainMem(Dut &d) {
    auto *ram = d.mem__inst->srams__inst.get();
    lane[0] = ram->PASTE(RAM_FIELD_PREFIX, 1); lane[1] = ram->PASTE(RAM_FIELD_PREFIX, 2);
    lane[2] = ram->PASTE(RAM_FIELD_PREFIX, 3); lane[3] = ram->PASTE(RAM_FIELD_PREFIX, 4);
    lane[4] = ram->PASTE(RAM_FIELD_PREFIX, 5); lane[5] = ram->PASTE(RAM_FIELD_PREFIX, 6);
    lane[6] = ram->PASTE(RAM_FIELD_PREFIX, 7); lane[7] = ram->PASTE(RAM_FIELD_PREFIX, 8);
  }
  uint64_t peek(uint64_t w) const {
    uint64_t v = 0;
    for (int j = 7; j >= 0; --j) v = (v << 8) | mem_peek_entry(lane[j], w);
    return v;
  }
  void poke(uint64_t w, uint64_t v) {
    for (int j = 0; j < 8; ++j) mem_poke_entry(lane[j], w, (uint8_t)(v >> (8 * j)));
  }
  // readmemh: "@<hex word index>" sets the cursor, then one 64-bit hex word per line.
  int load(const char *path) {
    std::ifstream f(path);
    if (!f) { fprintf(stderr, "cannot open %s\n", path); return -1; }
    std::string line; uint64_t cur = 0; int n = 0;
    while (std::getline(f, line)) {
      size_t a = line.find_first_not_of(" \t\r\n");
      if (a == std::string::npos) continue;
      line = line.substr(a);
      if (line[0] == '@') { cur = strtoull(line.c_str() + 1, nullptr, 16); continue; }
      if (line[0] == '/') continue;                       // comment
      poke(cur++, strtoull(line.c_str(), nullptr, 16)); n++;
    }
    fprintf(stderr, "[mem] loaded %d words from %s\n", n, path);
    return n;
  }
};

// ---------------------------------------------------------------------------------------------
const char *plusarg(int argc, char **argv, const char *name) {
  for (int i = 1; i < argc; i++)
    if (!strncmp(argv[i], name, strlen(name)) && argv[i][strlen(name)] == '=') return argv[i] + strlen(name) + 1;
  return nullptr;
}

int main(int argc, char **argv) {
  const char *s;
  uint32_t tohost_word = (s = plusarg(argc, argv, "+tohost_word")) ? strtoul(s, nullptr, 0) : 8192;
  uint64_t maxcycles = (s = plusarg(argc, argv, "+maxcycles")) ? strtoull(s, nullptr, 0) : 20000000;
  int reset_cycles = (s = plusarg(argc, argv, "+reset_cycles")) ? atoi(s) : 100;
  uint32_t sig_words = (s = plusarg(argc, argv, "+sig_words")) ? strtoul(s, nullptr, 0) : 0x20000;
  uint64_t tail = (s = plusarg(argc, argv, "+tail")) ? strtoull(s, nullptr, 0) : 50000;
  const char *dump = plusarg(argc, argv, "+sig_dump");
  const char *hex = plusarg(argc, argv, "+memhex");
  if (!hex) { fprintf(stderr, "need +memhex=<image>\n"); return 4; }

  Dut dut;
  MainMem mm(dut);
  mm.load(hex);
  dut.pyc_clk = pyc::cpp::Wire<1>{0};
  dut.pyc_rst = pyc::cpp::Wire<1>{0};
  dut.reset = pyc::cpp::Wire<1>{1};
  dut.clock = pyc::cpp::Wire<1>{0};
  dut.eval();

  uint64_t cyc = 0, end_cyc = 0;
  int rc = 3;
  auto t0 = std::chrono::steady_clock::now();

  // One cycle: pyCircuit tick protocol (runtime/cpp/pyc_tb.hpp Testbench::tick): every half
  // period calls tick_sample() so each module's _pyc_clk_prev tracks the level, otherwise no
  // posedge is ever seen after the first one.
  //   low:  comb settle -> tick_sample (negedge bookkeeping)
  //   high: tick_sample (posedge: registers commit) -> tick_commit -> comb settle
  // Optional first-divergence diagnostic: one line per cycle with the top-level AXI AR request
  // (valid, addr), the only micro-architectural event visible from outside the core. Diffing the
  // golden and DUT traces locates the first cycle at which the two models disagree.
  const char *artrace = plusarg(argc, argv, "+artrace");
  FILE *arf = artrace ? fopen(artrace, "w") : nullptr;
  // Write-back trace (L2 -> main-memory write-address channel), same format as gold_trace_run.cpp.
  const char *awtrace = plusarg(argc, argv, "+awtrace");
  FILE *awf = awtrace ? fopen(awtrace, "w") : nullptr;
  // Branch-predictor trace (same format as gold_trace_run.cpp's +bpdtrace).
  const char *bptrace = plusarg(argc, argv, "+bpdtrace");
  FILE *bpf = bptrace ? fopen(bptrace, "w") : nullptr;
  // ROB observation window (same format as gold_trace_run.cpp's +robtrace): per cycle, the ROB
  // writeback ports (instruction *completion* order) and commit ports (in-order *retire*),
  // each tagged with the ROB entry index. rob_head/rob_tail/rob_pnr come from the Rob module's
  // io_rob_*_idx output ports (6 bits: 32 entries + wrap bit), the same nets the golden wrapper reads.
  // rob_tail moving backwards = the frontend was flushed (branch mispredict / exception recovery).
  const char *rt = plusarg(argc, argv, "+robtrace");
  FILE *robf = rt ? fopen(rt, "w") : nullptr;
  // FTQ trace (same format as gold_trace_run.cpp's +ftqtrace): per cycle, the FTQ port values
  // that gate the predictor-update pointer.
  const char *ftqf = plusarg(argc, argv, "+ftqtrace");
  FILE *ftq_file = ftqf ? fopen(ftqf, "w") : nullptr;
  uint64_t ft_begin = (s = plusarg(argc, argv, "+ftq_begin")) ? strtoull(s, nullptr, 0) : 0;
  uint64_t ft_end = (s = plusarg(argc, argv, "+ftq_end")) ? strtoull(s, nullptr, 0) : ~0ull;
  uint64_t rt_begin = (s = plusarg(argc, argv, "+trace_begin")) ? strtoull(s, nullptr, 0) : 0;
  uint64_t rt_end = (s = plusarg(argc, argv, "+trace_end")) ? strtoull(s, nullptr, 0) : ~0ull;
  // F1 predictor-output probe: which bank claims "taken" and where it steers the fetch.
  const char *f1trace = plusarg(argc, argv, "+f1trace");
  FILE *f1f = f1trace ? fopen(f1trace, "w") : nullptr;
  uint64_t f1_begin = (s = plusarg(argc, argv, "+f1_begin")) ? strtoull(s, nullptr, 0) : 0;
  uint64_t f1_end = (s = plusarg(argc, argv, "+f1_end")) ? strtoull(s, nullptr, 0) : ~0ull;

  auto step = [&](int reset) {
    dut.reset = pyc::cpp::Wire<1>{(uint64_t)reset};
    dut.clock = pyc::cpp::Wire<1>{0}; dut.eval(); dut.tick_sample(); dut.tick_commit();
    dut.clock = pyc::cpp::Wire<1>{1}; dut.tick_sample(); dut.tick_commit(); dut.eval();
    cyc++;
    if (f1f && !reset && cyc >= f1_begin && cyc < f1_end) {
      // Frontend fetch-data probe. Walks the instruction bytes from the ICache response through
      // the RVC expanders to the F4 dequeue, so the first stage that corrupts the instruction
      // stream can be pinpointed:
      //   icache.resp  : raw 64-bit line data returned by the ICache (bank_data in the FIRRTL)
      //   rvc[0..3]    : RVCExpander io.in -> io.out.bits (rvc flag), slot 0 has two expanders
      //                  (prev-half / aligned), the muxed result is what F2 pushes into f3
      //   f3/f4 deq    : FetchBundle at the F3 and F4 queue outputs (pc, insts, exp_insts)
      auto *fe = dut.ldut__inst->tile_prci_domain__inst->element_reset_domain__inst->boom_tile__inst->frontend__inst.get();
      auto *ic = fe->icache__inst.get();
      auto *r0 = fe->f2_fetch_bundle_exp_insts_0_rvc_exp__inst.get();   // f2_prev_is_half
      auto *r0a = fe->f2_fetch_bundle_exp_insts_0_rvc_exp_1__inst.get(); // aligned (else branch)
      auto *r1 = fe->f2_fetch_bundle_exp_insts_1_rvc_exp__inst.get();
      auto *r2 = fe->f2_fetch_bundle_exp_insts_2_rvc_exp__inst.get();
      auto *r3 = fe->f2_fetch_bundle_exp_insts_3_rvc_exp__inst.get();
      auto *f3 = fe->f3__inst.get();
      auto *f4 = fe->f4__inst.get();
      fprintf(f1f, "%llu ic[v=%d d=%016llx] | r0a[in=%08x rvc=%d out=%08x] r0[in=%08x rvc=%d out=%08x] | r1[in=%08x rvc=%d out=%08x] r2[in=%08x rvc=%d out=%08x] r3[in=%08x rvc=%d out=%08x]\n",
              (unsigned long long)cyc,
              (int)ic->ioresp_valid.value(), (unsigned long long)ic->ioresp_bits_data.value(),
              (unsigned)r0a->ioin.value(), (int)r0a->iorvc.value(), (unsigned)r0a->ioout_bits.value(),
              (unsigned)r0->ioin.value(), (int)r0->iorvc.value(), (unsigned)r0->ioout_bits.value(),
              (unsigned)r1->ioin.value(), (int)r1->iorvc.value(), (unsigned)r1->ioout_bits.value(),
              (unsigned)r2->ioin.value(), (int)r2->iorvc.value(), (unsigned)r2->ioout_bits.value(),
              (unsigned)r3->ioin.value(), (int)r3->iorvc.value(), (unsigned)r3->ioout_bits.value());
      fprintf(f1f, "        f3[v=%d r=%d pc=%05llx i=%08x %08x %08x %08x e=%08x %08x %08x %08x]\n",
              (int)f3->iodeq_valid.value(), (int)f3->iodeq_ready.value(), (unsigned long long)f3->iodeq_bits_pc.value(),
              (unsigned)f3->iodeq_bits_insts_0_.value(), (unsigned)f3->iodeq_bits_insts_1_.value(),
              (unsigned)f3->iodeq_bits_insts_2_.value(), (unsigned)f3->iodeq_bits_insts_3_.value(),
              (unsigned)f3->iodeq_bits_exp_insts_0_.value(), (unsigned)f3->iodeq_bits_exp_insts_1_.value(),
              (unsigned)f3->iodeq_bits_exp_insts_2_.value(), (unsigned)f3->iodeq_bits_exp_insts_3_.value());
      fprintf(f1f, "        f4[v=%d r=%d pc=%05llx i=%08x %08x %08x %08x e=%08x %08x %08x %08x]\n",
              (int)f4->iodeq_valid.value(), (int)f4->iodeq_ready.value(), (unsigned long long)f4->iodeq_bits_pc.value(),
              (unsigned)f4->iodeq_bits_insts_0_.value(), (unsigned)f4->iodeq_bits_insts_1_.value(),
              (unsigned)f4->iodeq_bits_insts_2_.value(), (unsigned)f4->iodeq_bits_insts_3_.value(),
              (unsigned)f4->iodeq_bits_exp_insts_0_.value(), (unsigned)f4->iodeq_bits_exp_insts_1_.value(),
              (unsigned)f4->iodeq_bits_exp_insts_2_.value(), (unsigned)f4->iodeq_bits_exp_insts_3_.value());
    }
    if (arf) {
      // Two observation points: the core-side AXI master port (ldut.mem_axi4, before SimAXIMem's
      // xbar/buffers) and the top-level port (after). Comparing the two streams on both models
      // bisects any cycle divergence to "inside the core/TL-AXI bridge" or "inside SimAXIMem".
      auto *sys = dut.ldut__inst.get();
      fprintf(arf, "%llu %llu %llx %llu %llx\n", (unsigned long long)cyc,
              (unsigned long long)dut.iomem_arvalid.value(), (unsigned long long)dut.iomem_araddr.value(),
              (unsigned long long)sys->mem_axi4f0_ar_valid.value(), (unsigned long long)sys->mem_axi4f0_ar_bits_addr.value());
    }
    if (awf && !reset) {
      // Same net as the golden wrapper's awaddr_o: the L2 -> main-memory write-address channel.
      auto *sys = dut.ldut__inst.get();
      if (sys->mem_axi4f0_aw_valid.value())
        fprintf(awf, "%llu %08x\n", (unsigned long long)cyc, (unsigned)sys->mem_axi4f0_aw_bits_addr.value());
    }
    if (bpf && !reset) {
      auto *fe = dut.ldut__inst->tile_prci_domain__inst->element_reset_domain__inst->boom_tile__inst->frontend__inst.get();
      auto *bpd = fe->bpd__inst.get();
      if (bpd->ioupdate_valid.value())
        fprintf(bpf, "%llu U %05x %d %x\n", (unsigned long long)cyc, (unsigned)bpd->ioupdate_bits_pc.value(),
                (int)bpd->ioupdate_bits_cfi_taken.value(), (unsigned)bpd->ioupdate_bits_br_mask.value());
      if (bpd->iof3_fire.value()) {
        // List the four slots explicitly: pointer arithmetic across struct members would rely on
        // there being no padding between them, which is not guaranteed.
        const unsigned tk[4] = {(unsigned)bpd->ioresp_f3_preds_0__taken.value(), (unsigned)bpd->ioresp_f3_preds_1__taken.value(),
                                (unsigned)bpd->ioresp_f3_preds_2__taken.value(), (unsigned)bpd->ioresp_f3_preds_3__taken.value()};
        const uint64_t tg[4] = {bpd->ioresp_f3_preds_0__predicted_pc_bits.value(), bpd->ioresp_f3_preds_1__predicted_pc_bits.value(),
                                bpd->ioresp_f3_preds_2__predicted_pc_bits.value(), bpd->ioresp_f3_preds_3__predicted_pc_bits.value()};
        fprintf(bpf, "%llu F3 %05x %x %x", (unsigned long long)cyc, (unsigned)bpd->ioresp_f3_pc.value(),
                tk[0] | (tk[1] << 1) | (tk[2] << 2) | (tk[3] << 3),
                (unsigned)bpd->ioresp_f3_preds_0__predicted_pc_valid.value() | ((unsigned)bpd->ioresp_f3_preds_1__predicted_pc_valid.value() << 1) |
                ((unsigned)bpd->ioresp_f3_preds_2__predicted_pc_valid.value() << 2) | ((unsigned)bpd->ioresp_f3_preds_3__predicted_pc_valid.value() << 3));
        for (int k = 0; k < 4; k++) fprintf(bpf, " %05llx", (unsigned long long)tg[k]);
        fputc('\n', bpf);
      }
    }
    if (robf && !reset && cyc >= rt_begin && cyc < rt_end) {
      auto *rob = dut.ldut__inst->tile_prci_domain__inst->element_reset_domain__inst->boom_tile__inst->core__inst->rob__inst.get();
      const int valid[6] = {(int)rob->iowb_resps_0__valid.value(), (int)rob->iowb_resps_1__valid.value(), (int)rob->iowb_resps_2__valid.value(),
                            (int)rob->iowb_resps_3__valid.value(), (int)rob->iowb_resps_4__valid.value(), (int)rob->iowb_resps_5__valid.value()};
      const uint64_t widx[6] = {rob->iowb_resps_0__bits_uop_rob_idx.value(), rob->iowb_resps_1__bits_uop_rob_idx.value(),
                                rob->iowb_resps_2__bits_uop_rob_idx.value(), rob->iowb_resps_3__bits_uop_rob_idx.value(),
                                rob->iowb_resps_4__bits_uop_rob_idx.value(), rob->iowb_resps_5__bits_uop_rob_idx.value()};
      const uint64_t wpc[6] = {rob->iowb_resps_0__bits_uop_debug_pc.value(), rob->iowb_resps_1__bits_uop_debug_pc.value(),
                               rob->iowb_resps_2__bits_uop_debug_pc.value(), rob->iowb_resps_3__bits_uop_debug_pc.value(),
                               rob->iowb_resps_4__bits_uop_debug_pc.value(), rob->iowb_resps_5__bits_uop_debug_pc.value()};
      const int cvalid[2] = {(int)rob->iocommit_valids_0_.value(), (int)rob->iocommit_valids_1_.value()};
      const uint64_t cidx[2] = {rob->iocommit_uops_0__rob_idx.value(), rob->iocommit_uops_1__rob_idx.value()};
      const uint64_t cpc[2] = {rob->iocommit_uops_0__debug_pc.value(), rob->iocommit_uops_1__debug_pc.value()};
      bool any = false;
      for (int p = 0; p < 6; p++) any |= valid[p] != 0;
      for (int p = 0; p < 2; p++) any |= cvalid[p] != 0;
      if (any) {
        fprintf(robf, "%llu H%02llx T%02llx P%02llx", (unsigned long long)cyc,
                (unsigned long long)(rob->iorob_head_idx.value() & 0x3f), (unsigned long long)(rob->iorob_tail_idx.value() & 0x3f),
                (unsigned long long)(rob->iorob_pnr_idx.value() & 0x3f));
        for (int p = 0; p < 6; p++)
          if (valid[p]) fprintf(robf, "  W%llx:%05llx", (unsigned long long)(widx[p] & 0x3f), (unsigned long long)(wpc[p] & 0xffffffffff));
        fputs(" |", robf);
        for (int p = 0; p < 2; p++)
          if (cvalid[p]) fprintf(robf, "  C%llx:%05llx", (unsigned long long)(cidx[p] & 0x3f), (unsigned long long)(cpc[p] & 0xffffffffff));
        fputc('\n', robf);
      }
    }
    if (ftq_file && !reset && cyc >= ft_begin && cyc < ft_end) {
      auto *ftq = dut.ldut__inst->tile_prci_domain__inst->element_reset_domain__inst->boom_tile__inst->frontend__inst->ftq__inst.get();
      // Same 16 port columns as the golden driver, then the FTQ-internal registers that decide
      // io.bpdupdate.valid (same layout as dut_verilog_run.cpp's +ftqtrace):
      //   pyc_reg_600 first_empty | pyc_reg_614 bpd_pc | pyc_reg_608 bpd_repair_pc
      //   pyc_reg_605 bpd_update_repair | pyc_reg_616 RegNext(b2.mispredict)
      //   pyc_reg_619 6-bit RegNext vector (bit2 = REG_2, bit3 = is_repair) | pyc_comb_924 first_empty's enable
      fprintf(ftq_file, "%llu %d %02x %d %02x %d %d %d %d %05x %d %x %d %d %d %05x | %d %05x %05x %d %d %02x %d\n", (unsigned long long)cyc,
              (int)ftq->iodeq_valid.value(), (unsigned)ftq->iodeq_bits.value(), (int)ftq->ioredirect_valid.value(),
              (unsigned)ftq->ioredirect_bits.value(), (int)ftq->iobrupdate_b2_mispredict.value(),
              (int)ftq->ioenq_valid.value(), (int)ftq->ioenq_ready.value(), (int)ftq->iobpdupdate_valid.value(),
              (unsigned)ftq->iobpdupdate_bits_pc.value(), (int)ftq->iobpdupdate_bits_cfi_idx_valid.value(),
              (unsigned)ftq->iobpdupdate_bits_br_mask.value(), (int)ftq->iobpdupdate_bits_is_repair_update.value(),
              (int)ftq->iobpdupdate_bits_is_mispredict_update.value(), (int)ftq->iobpdupdate_bits_cfi_taken.value(),
              (unsigned long long)ftq->iobpdupdate_bits_target.value(),
              (int)ftq->pyc_reg_600.value(), (unsigned)ftq->pyc_reg_614.value(), (unsigned)ftq->pyc_reg_608.value(),
              (int)ftq->pyc_reg_605.value(), (int)ftq->pyc_reg_616.value(), (unsigned)ftq->pyc_reg_619.value(),
              (int)ftq->pyc_comb_924.value());
    }
  };

  for (int i = 0; i < reset_cycles; i++) step(1);
  for (uint64_t i = 0; i < maxcycles; i++) {
    step(0);
    uint64_t tohost = mm.peek(tohost_word);
    if (!tohost) continue;
    bool ok = tohost == 1;
    end_cyc = cyc;
    printf("program end: cycle %llu (%llu after reset release), tohost=%llx -> %s\n", (unsigned long long)cyc,
           (unsigned long long)(cyc - reset_cycles), (unsigned long long)tohost, ok ? "PASS" : "FAIL");
    for (uint64_t k = 0; k < tail; k++) step(0);
    // Memory scan: compare against the golden side's dump.
    int nonzero = 0; FILE *f = dump ? fopen(dump, "w") : nullptr;
    for (uint32_t w = 0; w < sig_words; w++) {
      uint64_t v = mm.peek(w);
      if (!v) continue;
      nonzero++;
      if (f) fprintf(f, "%x: %016llx\n", w, (unsigned long long)v);
    }
    if (f) fclose(f);
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    printf("RESULT: %s — %llu cycles after reset release to tohost, %llu cycles total, %u words scanned, %d non-zero, %.1f kcycles/s (model)\n",
           ok ? "PASS" : "FAIL(code)", (unsigned long long)(end_cyc - reset_cycles), (unsigned long long)cyc, sig_words, nonzero, cyc / secs / 1000.0);
    rc = ok ? 0 : 2;
    break;
  }
  if (arf) fclose(arf);
  if (robf) fclose(robf);
  if (ftq_file) fclose(ftq_file);
  if (f1f) fclose(f1f);
  if (rc == 3) printf("RESULT: TIMEOUT — tohost still 0 after %llu cycles\n", (unsigned long long)maxcycles);
  return rc;
}

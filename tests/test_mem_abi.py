"""pyc.async_mem_nm ABI (operand segments) and single-counted stats."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
ROCKET_FIR = Path(os.environ.get("ROCKET_FIR", "/nonexistent/ROCKET_FIR_not_set"))

EXT_FIR = """\
FIRRTL version 1.1.0
circuit E :
  extmodule BlackBox :
    input clock : Clock
    input in : UInt<8>
    output out : UInt<8>

  module E :
    input clock : Clock
    input in : UInt<8>
    output out : UInt<8>
    inst b of BlackBox
    b.clock <= clock
    b.in <= in
    out <= b.out
"""


def run_emit(tmp_path: Path, fir_text: str, extra: tuple[str, ...] = ()):
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         *extra],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    return out.read_text(), proc.stdout + proc.stderr


def test_stats_are_counted_once(tmp_path):
    _mlir, log = run_emit(tmp_path, EXT_FIR)
    m = re.search(r"\[stats\] extmod_inst=(\d+)", log)
    assert m, log
    assert m.group(1) == "1", log


@pytest.mark.skipif(not ROCKET_FIR.exists(),
                    reason=f"Rocket FIRRTL fixture not present ({ROCKET_FIR})")
def test_mem_nm_ports(tmp_path):
    fir = tmp_path / "rocket.fir"
    fir.write_text(ROCKET_FIR.read_text())
    out = tmp_path / "axi4ram.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir),
         "--module", "AXI4RAM", "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    text = out.read_text()
    lines = [ln for ln in text.splitlines()
             if re.search(r"pyc\.(async|sync)_mem_nm", ln)]
    assert lines, "no pyc.async_mem_nm / pyc.sync_mem_nm emitted"
    for ln in lines:
        assert "rd_ports = 1" in ln and "wr_ports = 1" in ln, ln


WIDE_MEM_FIR = """\
FIRRTL version 1.1.0
circuit M :
  module M :
    input clock : Clock
    input reset : UInt<1>
    input raddr : UInt<7>
    input waddr : UInt<7>
    input wdata : UInt<32>
    input we : UInt<1>
    output rdata : UInt<32>

    cmem m : UInt<32> [100]

    read mport r = m[raddr], clock
    write mport w = m[waddr], clock
    when we :
      w <= wdata
    rdata <= r
"""


def test_async_mem_nm_byte_address(tmp_path):
    # 100 entries of 4 bytes: the entry index must be scaled to a byte address
    text, _ = run_emit(tmp_path, WIDE_MEM_FIR)
    op = next(ln for ln in text.splitlines() if "pyc.async_mem_nm" in ln)
    assert "depth = 400" in op, op
    assert "(i1, i9, i1, i9, i32, i4, !pyc.clock) -> i32" in op, op
    lines = [ln.strip() for ln in text.splitlines()]
    ops = [ln for ln in lines if '"pyc.async_mem_nm"(' in ln]
    read_addrs = []
    for ln in ops:
        _ren, raddr, _wv, waddr, _wd, _ws, _clk = ln.split(
            '"pyc.async_mem_nm"(', 1)[1].split(") {", 1)[0].split(", ")
        read_addrs.append(raddr)
        shift = next(x for x in lines if x.startswith(waddr + " = "))
        assert re.fullmatch(
            re.escape(waddr) + r" = pyc\.shli %\S+ \{amount = 2\} : i9", shift), shift
    shifted = [a for a in read_addrs if re.fullmatch(r"%v\d+", a) and any(
        re.fullmatch(re.escape(a) + r" = pyc\.shli %\S+ \{amount = 2\} : i9", x) for x in lines)]
    assert len(shifted) == len(ops), (ops, read_addrs)


WIDE_SMEM_FIR = WIDE_MEM_FIR.replace("cmem m", "smem m")


def test_sync_mem_nm_entry_address(tmp_path):
    # a registered-read memory is entry-addressed: the index is used as is
    text, _ = run_emit(tmp_path, WIDE_SMEM_FIR)
    lines = [ln.strip() for ln in text.splitlines()]
    ops = [ln for ln in lines if '"pyc.sync_mem_nm"(' in ln]
    assert len(ops) == 1, ops
    _ren, raddr, _wv, waddr, _wd, _ws, _clk = ops[0].split(
        '"pyc.sync_mem_nm"(', 1)[1].split(") {", 1)[0].split(", ")
    assert "depth = 100" in ops[0] and "(i1, i7, i1, i7, i32, i4," in ops[0], ops[0]
    assert 'read_mode = "forward"' in ops[0], ops[0]
    for name in (raddr, waddr):
        assert not any(x.startswith(name + " = pyc.shli ") for x in lines), name


PARTIAL_FIR = """\
FIRRTL version 1.1.0
circuit M :
  module M :
    input clock : Clock
    input reset : UInt<1>
    input en0 : UInt<1>
    input en1 : UInt<1>
    input waddr : UInt<2>
    input d0 : UInt<8>
    input d1 : UInt<8>
    input raddr : UInt<2>
    output q0 : UInt<8>
    output q1 : UInt<8>

    smem m : { a : UInt<8>, b : UInt<8>} [4]

    read mport r = m[raddr], clock
    write mport w0 = m[waddr], clock
    write mport w1 = m[waddr], clock
    when en0 :
      w0.a <= d0
    when en1 :
      w1.b <= d1
    q0 <= r.a
    q1 <= r.b
"""


def test_mem_port_writing_other_field_keeps_leaf(tmp_path):
    # each write port drives one leaf: 2 leaves x 4 entries address decodes
    text, _ = run_emit(tmp_path, PARTIAL_FIR)
    decode = [ln for ln in text.splitlines()
              if re.search(r"= pyc\.eq %arg\d+, %v\d+ : i2, i2 -> i1", ln)]
    assert len(decode) == 8, len(decode)


LANE_MEM_FIR = """\
FIRRTL version 1.1.0
circuit M :
  module M :
    input clock : Clock
    input reset : UInt<1>
    input raddr : UInt<7>
    input waddr : UInt<7>
    input wdata : UInt<32>
    input we : UInt<1>
    output rdata : UInt<32>

    smem m : UInt<8>[4] [128]

    read mport r = m[raddr], clock
    write mport w = m[waddr], clock
    when we :
      w[0] <= bits(wdata, 7, 0)
      w[1] <= bits(wdata, 15, 8)
      w[2] <= bits(wdata, 23, 16)
      w[3] <= bits(wdata, 31, 24)
    node lo = cat(r[1], r[0])
    node hi = cat(r[3], r[2])
    rdata <= cat(hi, lo)
"""


def test_vector_mem_lanes_named_by_vector_index(tmp_path):
    # Chisel splits a wide memory into byte lanes `UInt<8>[N]` and reassembles the
    # read data with a `cat` whose MSB lane (`r[N-1]`) is resolved FIRST. The lane
    # storage ops must still be numbered by vector index (lane [0] -> _mem_1), not by
    # that discovery order ([N-1] -> _mem_1), so an external image loader can address
    # `mem_k` as byte k-1 exactly like firtool's `wdata_0 = data[7:0]`.
    text, _ = run_emit(tmp_path, LANE_MEM_FIR)
    lines = [ln.strip() for ln in text.splitlines()]
    extract_lsb = {}  # ssa value -> lsb of the wdata byte slice it holds
    for ln in lines:
        m = re.match(r"(%v\d+) = pyc\.extract %arg4 \{lsb = (\d+), msb = \d+\} : i32 -> i8", ln)
        if m:
            extract_lsb[m.group(1)] = int(m.group(2))
    assert len(extract_lsb) == 4, extract_lsb
    ops = [ln for ln in lines if 'pyc.sync_mem_nm"(' in ln]
    assert len(ops) == 4, ops
    lane_to_byte = {}
    for ln in ops:
        name = re.search(r'name = "M_mem_(\d+)"', ln).group(1)
        wd = ln.split('pyc.sync_mem_nm"(', 1)[1].split(") {", 1)[0].split(", ")[4]
        lane_to_byte[int(name)] = extract_lsb[wd]
    # lane k holds byte k-1, i.e. bits [8(k-1)+7 : 8(k-1)] of the written word
    assert lane_to_byte == {1: 0, 2: 8, 3: 16, 4: 24}, lane_to_byte


def mem_op_names(text: str) -> list:
    return [re.search(r'name = "([^"]*)"', ln).group(1)
            for ln in text.splitlines()
            if re.search(r'"pyc\.(async|sync)_mem_nm"\(', ln)]


def test_storage_op_names_unique_in_module(tmp_path):
    # The lanes are read only through `node`s feeding an output port, so their
    # reads are resolved after the body. Every storage op of the module must
    # still get its own name, and the lane number must belong to the op the
    # outputs read from (one op per lane here).
    text, _ = run_emit(tmp_path, LANE_MEM_FIR)
    names = mem_op_names(text)
    assert len(names) == len(set(names)), names
    assert sorted(names) == [f"M_mem_{k}" for k in range(1, 5)], names


TWO_READS_FIR = """\
FIRRTL version 1.1.0
circuit M :
  module M :
    input clock : Clock
    input reset : UInt<1>
    input raddr0 : UInt<7>
    input raddr1 : UInt<7>
    input waddr : UInt<7>
    input wdata : UInt<8>
    input we : UInt<1>
    output q0 : UInt<8>
    output q1 : UInt<8>

    smem m : UInt<8>[128]

    read mport r0 = m[raddr0], clock
    read mport r1 = m[raddr1], clock
    write mport w = m[waddr], clock
    when we :
      w <= wdata
    q0 <= r0
    q1 <= r1
"""


def test_each_read_port_storage_op_has_unique_name(tmp_path):
    # one storage op per read port of a field: the second one must not reuse
    # the field's number
    text, _ = run_emit(tmp_path, TWO_READS_FIR)
    names = mem_op_names(text)
    assert len(names) == 2, names
    assert names[0] != names[1], names

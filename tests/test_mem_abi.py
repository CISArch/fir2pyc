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
    assert len(shifted) == len(ops) - 1, (ops, read_addrs)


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

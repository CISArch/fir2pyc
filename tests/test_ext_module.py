"""FIRRTL extmodule -> pyc.ext_module / pyc.instance emission."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

FIR = """\
FIRRTL version 1.1.0
circuit E :
  extmodule plusarg_reader :
    output out : UInt<32>
    parameter FORMAT = "tilelink_timeout=%d"
    parameter WIDTH = 32
    parameter DEFAULT = 0

  extmodule EICG_wrapper :
    input in : Clock
    input test_en : UInt<1>
    input en : UInt<1>
    output out : Clock

  extmodule SimDTM :
    input clk : Clock
    input reset : UInt<1>
    output debug : { req : { flip ready : UInt<1>, valid : UInt<1>, bits : { addr : UInt<7>, data : UInt<32>, op : UInt<2>}}, flip resp : { flip ready : UInt<1>, valid : UInt<1>, bits : { data : UInt<32>, resp : UInt<2>}}}
    output exit : UInt<32>

  module E :
    input clock : Clock
    input reset : UInt<1>
    output o1 : UInt<32>
    output o2 : UInt<32>
    inst gg of EICG_wrapper
    gg.in <= clock
    gg.test_en <= UInt<1>(0h0)
    gg.en <= UInt<1>(0h1)
    inst pr of plusarg_reader
    inst dd of SimDTM
    dd.clk <= gg.out
    dd.reset <= reset
    dd.debug.req.ready <= UInt<1>(0h0)
    dd.debug.resp.valid <= UInt<1>(0h0)
    dd.debug.resp.bits.data <= UInt<32>(0h0)
    dd.debug.resp.bits.resp <= UInt<2>(0h0)
    o1 <= pr.out
    o2 <= dd.exit
"""


def emit(tmp_path: Path) -> str:
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    return out.read_text()


def test_extmodule_declarations_and_instances(tmp_path):
    mlir = emit(tmp_path)
    assert "pyc.ext_module @plusarg_tilelink_timeout" in mlir
    assert "pyc.ext_module @EICG_wrapper" in mlir
    assert "pyc.ext_module @SimDTM" in mlir
    assert "callee = @plusarg_tilelink_timeout" in mlir
    assert "callee = @EICG_wrapper" in mlir
    assert "callee = @SimDTM" in mlir
    # ext outputs are real SSA results, not stubbed constants
    line = next(l for l in mlir.splitlines() if "callee = @plusarg_tilelink_timeout" in l)
    assert re.search(r"%\w+ = pyc.instance", line)


def test_ext_clock_output_is_preserved(tmp_path):
    mlir = emit(tmp_path)
    line = next(l for l in mlir.splitlines() if "callee = @SimDTM" in l)
    first = line.split("pyc.instance ", 1)[1].split(",", 1)[0].strip()
    assert first.startswith("%"), line
    assert first != "%arg0", line


def test_stub_extmodules_bypass(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--stub-extmodules", "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text()
    assert "pyc.ext_module" not in text
    assert "callee = @SimDTM" not in text
    assert "pyc.constant" in text


FIR_CYCLE = """\
FIRRTL version 1.1.0
circuit E :
  extmodule SimDTM :
    input clk : Clock
    input reset : UInt<1>
    input req_ready : UInt<1>
    output req_valid : UInt<1>
    output req_bits : UInt<7>
    output exit : UInt<32>

  module Echo :
    input clock : Clock
    input reset : UInt<1>
    input valid : UInt<1>
    input bits : UInt<7>
    output ready : UInt<1>
    output out : UInt<7>
    ready <= valid
    out <= bits

  module E :
    input clock : Clock
    input reset : UInt<1>
    output o : UInt<7>
    output x : UInt<32>
    inst m of Echo
    m.clock <= clock
    m.reset <= reset
    inst dd of SimDTM
    dd.clk <= clock
    dd.reset <= reset
    m.valid <= dd.req_valid
    m.bits <= dd.req_bits
    dd.req_ready <= m.ready
    o <= m.out
    x <= dd.exit
"""


def test_ext_output_read_before_emission_is_prewired(tmp_path):
    # m and dd form a cycle, so m (declared first) emits before its ext provider
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR_CYCLE)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    lines = out.read_text().splitlines()
    i_m = next(i for i, l in enumerate(lines) if "callee = @Echo" in l)
    i_dd = next(i for i, l in enumerate(lines) if "callee = @SimDTM" in l)
    assert i_m < i_dd
    req_valid = lines[i_dd].split(",", 1)[0].strip().lstrip("%")
    assign = next(l for l in lines[i_dd:] if l.strip().startswith("pyc.assign ") and l.strip().endswith(f"%{req_valid} : i1"))
    wire = assign.split()[1].rstrip(",")
    m_ops = lines[i_m].split("pyc.instance ", 1)[1].split(" {callee")[0].split(", ")
    assert wire in m_ops, lines[i_m]

def test_keep_extmodules_with_stub(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--stub-extmodules", "--keep-extmodules", "SimDTM,plusarg_reader",
         "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text()
    assert "pyc.ext_module @SimDTM" in text
    assert "pyc.ext_module @plusarg_tilelink_timeout" in text
    assert "callee = @SimDTM" in text
    assert "callee = @plusarg_tilelink_timeout" in text
    assert "pyc.ext_module @EICG_wrapper" not in text
    assert "callee = @EICG_wrapper" not in text

FIR_REGCLK = """\
FIRRTL version 1.1.0
circuit E :
  module ClkGen :
    input clock : Clock
    input reset : UInt<1>
    output out : Clock
    out <= clock

  extmodule SimDTM :
    input clk : Clock
    input reset : UInt<1>
    output exit : UInt<32>

  module E :
    input clock : Clock
    input reset : UInt<1>
    output o2 : UInt<32>
    inst cg of ClkGen
    cg.clock <= clock
    cg.reset <= reset
    inst dd of SimDTM
    dd.clk <= clock
    dd.reset <= reset
    dd.clk <= cg.out
    o2 <= dd.exit
"""


def test_keep_extmodules_approximates_regular_instance_clock(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR_REGCLK)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--stub-extmodules", "--keep-extmodules", "SimDTM", "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text()
    # a clock produced by a regular module stays approximated, as with full stubbing
    line = next(l for l in text.splitlines() if "callee = @SimDTM" in l)
    first = line.split("pyc.instance ", 1)[1].split(",", 1)[0].strip()
    assert first == "%arg0", line


def test_keep_extmodules_prewires_kept_output_in_cycle(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR_CYCLE)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--stub-extmodules", "--keep-extmodules", "SimDTM", "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    lines = out.read_text().splitlines()
    i_dd = next(i for i, l in enumerate(lines) if "callee = @SimDTM" in l)
    req_valid = lines[i_dd].split(",", 1)[0].strip().lstrip("%")
    assert any(l.strip().startswith("pyc.assign ") and l.strip().endswith(f"%{req_valid} : i1")
               for l in lines[i_dd:])


FIR_REGCYCLE = """\
FIRRTL version 1.1.0
circuit E :
  extmodule SimDTM :
    input clk : Clock
    input reset : UInt<1>
    output exit : UInt<32>

  module A :
    input clock : Clock
    input reset : UInt<1>
    input y : UInt<1>
    output x : UInt<1>
    x <= y

  module B :
    input clock : Clock
    input reset : UInt<1>
    input x : UInt<1>
    output y : UInt<1>
    y <= x

  module E :
    input clock : Clock
    input reset : UInt<1>
    output o : UInt<1>
    output z : UInt<32>
    inst a of A
    a.clock <= clock
    a.reset <= reset
    inst b of B
    b.clock <= clock
    b.reset <= reset
    a.y <= b.y
    b.x <= a.x
    o <= a.x
    inst dd of SimDTM
    dd.clk <= clock
    dd.reset <= reset
    z <= dd.exit
"""


def test_regular_instance_cycle_stays_prewired_under_extmodule_flags(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR_REGCYCLE)
    for flags in ([], ["--stub-extmodules"],
                  ["--stub-extmodules", "--keep-extmodules", "SimDTM"]):
        out = tmp_path / "dut.mlir"
        proc = subprocess.run(
            [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
             *flags, "-o", str(out)],
            capture_output=True, text=True,
            env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
        )
        assert proc.returncode == 0, proc.stderr
        lines = out.read_text().splitlines()
        i_a = next(i for i, l in enumerate(lines) if "callee = @A" in l)
        i_b = next(i for i, l in enumerate(lines) if "callee = @B" in l)
        assert i_a < i_b
        b_y = lines[i_b].split(" = pyc.instance")[0].strip().lstrip("%")
        wire = lines[i_a].split("pyc.instance ", 1)[1].split(" {callee")[0].split(", ")[2]
        assert re.search(rf"^\s*{re.escape(wire)} = pyc\.wire : i1$", "\n".join(lines[:i_a]), re.M), flags
        assert any(l.strip() == f"pyc.assign {wire}, %{b_y} : i1" for l in lines[i_b:]), flags


def test_ext_registered_emits_comb_cut(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--ext-registered", "SimDTM", "-o", str(out)],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    lines = out.read_text().splitlines()
    decl = next(l for l in lines if l.startswith("  pyc.ext_module @SimDTM"))
    assert 'comb_cut = {"clk" = [' in decl and '"debug_req_ready" = [' in decl, decl
    assert '"exit"' in decl.split('" = [', 1)[1].split(']')[0], decl
    assert "comb_cut" not in next(l for l in lines if l.startswith("  pyc.ext_module @EICG_wrapper"))

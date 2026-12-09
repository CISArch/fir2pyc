#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/ClockCrossingReg_w43.mlir":3:52)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/ClockCrossingReg_w43.mlir":3:78)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/ClockCrossingReg_w43.mlir":3:105)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<d flip: uint<43>, q: uint<43>, en flip: uint<1>>):
      %0 = "firrtl.subfield"(%arg2) {fieldIndex = 1 : i32} : (!firrtl.bundle<d flip: uint<43>, q: uint<43>, en flip: uint<1>>) -> !firrtl.uint<43>
      %1 = "firrtl.subfield"(%arg2) {fieldIndex = 0 : i32} : (!firrtl.bundle<d flip: uint<43>, q: uint<43>, en flip: uint<1>>) -> !firrtl.uint<43>
      %2 = "firrtl.subfield"(%arg2) {fieldIndex = 2 : i32} : (!firrtl.bundle<d flip: uint<43>, q: uint<43>, en flip: uint<1>>) -> !firrtl.uint<1>
      %3 = "firrtl.reg"(%arg0) {annotations = [], name = "cdc_reg", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.clock) -> !firrtl.uint<43>
      "firrtl.when"(%2) ({
        "firrtl.strictconnect"(%3, %1) : (!firrtl.uint<43>, !firrtl.uint<43>) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      "firrtl.strictconnect"(%0, %3) : (!firrtl.uint<43>, !firrtl.uint<43>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc, #loc1, #loc2], portNames = ["clock", "reset", "io"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<d flip: uint<43>, q: uint<43>, en flip: uint<1>>], sym_name = "ClockCrossingReg_w43", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

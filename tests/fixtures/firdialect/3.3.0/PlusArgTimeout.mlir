#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PlusArgTimeout.mlir":3:127)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PlusArgTimeout.mlir":4:46)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PlusArgTimeout.mlir":4:72)
#loc3 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PlusArgTimeout.mlir":4:99)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.extmodule"() ({
    }) {annotations = [], convention = #firrtl<convention scalarized>, defname = "plusarg_reader", parameters = [#firrtl.param.decl<"DEFAULT": ui32 = 0> : ui32, #firrtl.param.decl<"FORMAT": none = "max_core_cycles=%d">, #firrtl.param.decl<"WIDTH": ui32 = 32> : ui32], portAnnotations = [], portDirections = true, portLocations = [#loc], portNames = ["out"], portSyms = [], portTypes = [!firrtl.uint<32>], sym_name = "plusarg_reader_48", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<count flip: uint<32>>):
      %0 = "firrtl.subfield"(%arg2) {fieldIndex = 0 : i32} : (!firrtl.bundle<count flip: uint<32>>) -> !firrtl.uint<32>
      %1 = "firrtl.instance"() {annotations = [], moduleName = @plusarg_reader_48, name = "plusarg_reader", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[]], portDirections = true, portNames = ["out"]} : () -> !firrtl.uint<32>
      %2 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %3 = "firrtl.gt"(%1, %2) : (!firrtl.uint<32>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %4 = "firrtl.node"(%3) {annotations = [], name = "_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %5 = "firrtl.constant"() {value = 1 : ui1} : () -> !firrtl.const.uint<1>
      "firrtl.when"(%4) ({
        %6 = "firrtl.lt"(%0, %1) : (!firrtl.uint<32>, !firrtl.uint<32>) -> !firrtl.uint<1>
        %7 = "firrtl.node"(%6) {annotations = [], name = "_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
        %8 = "firrtl.asUInt"(%arg1) : (!firrtl.reset) -> !firrtl.uint<1>
        %9 = "firrtl.node"(%8) {annotations = [], name = "_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
        %10 = "firrtl.eq"(%9, %2) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
        %11 = "firrtl.node"(%10) {annotations = [], name = "_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
        "firrtl.when"(%11) ({
          %12 = "firrtl.eq"(%7, %2) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
          %13 = "firrtl.node"(%12) {annotations = [], name = "_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
          %14 = "firrtl.not"(%13) : (!firrtl.uint<1>) -> !firrtl.uint<1>
          "firrtl.assert"(%arg0, %14, %5) {eventControl = 0 : i32, format = "ifElseFatal", isConcurrent = true, message = "Assertion failed: Timeout exceeded: Kill the emulation after INT rdtime cycles. Off if 0.\0A    at PlusArg.scala:64 assert (io.count < max, s\22Timeout exceeded: $docstring\22)\0A", name = "chisel3_builtin"} : (!firrtl.clock, !firrtl.uint<1>, !firrtl.const.uint<1>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc1, #loc2, #loc3], portNames = ["clock", "reset", "io"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<count flip: uint<32>>], sym_name = "PlusArgTimeout", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

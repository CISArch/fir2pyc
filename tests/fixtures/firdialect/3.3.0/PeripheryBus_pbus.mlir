#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":3:58)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":37:45)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":69:54)
#loc3 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":99:61)
#loc4 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":110:45)
#loc5 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":110:71)
#loc6 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":110:98)
#loc7 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":113:64)
#loc8 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":113:90)
#loc9 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":113:117)
#loc10 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":117:65)
#loc11 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":117:91)
#loc12 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":117:118)
#loc13 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":121:40)
#loc14 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":121:66)
#loc15 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":121:93)
#loc16 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":124:53)
#loc17 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":124:79)
#loc18 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":124:106)
#loc19 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":127:42)
#loc20 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":127:68)
#loc21 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":127:95)
#loc22 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":130:50)
#loc23 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":130:172)
#loc24 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/PeripheryBus_pbus.mlir":130:199)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>):
      %0 = "firrtl.subfield"(%arg0) {fieldIndex = 0 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %1 = "firrtl.subfield"(%arg0) {fieldIndex = 1 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %2 = "firrtl.wire"() {annotations = [], name = "childClock", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.clock
      %3 = "firrtl.wire"() {annotations = [], name = "childReset", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.reset
      %4 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %5 = "firrtl.asClock"(%4) : (!firrtl.const.uint<1>) -> !firrtl.const.clock
      %6 = "firrtl.node"(%5) {annotations = [], name = "_childClock_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.const.clock) -> !firrtl.const.clock
      %7 = "firrtl.constCast"(%6) : (!firrtl.const.clock) -> !firrtl.clock
      "firrtl.strictconnect"(%2, %7) : (!firrtl.clock, !firrtl.clock) -> ()
      %8 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%3, %8) : (!firrtl.reset, !firrtl.reset) -> ()
      %9 = "firrtl.wire"() {annotations = [], name = "nodeOut", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %10 = "firrtl.subfield"(%9) {fieldIndex = 0 : i32} : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> !firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>
      %11 = "firrtl.subfield"(%10) {fieldIndex = 0 : i32} : (!firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %12 = "firrtl.subfield"(%11) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %13 = "firrtl.subfield"(%11) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %14 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%13, %14) : (!firrtl.reset, !firrtl.reset) -> ()
      %15 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%12, %15) : (!firrtl.clock, !firrtl.clock) -> ()
      %16 = "firrtl.wire"() {annotations = [], name = "nodeIn", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %17 = "firrtl.subfield"(%16) {fieldIndex = 0 : i32} : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> !firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>
      %18 = "firrtl.subfield"(%17) {fieldIndex = 0 : i32} : (!firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %19 = "firrtl.subfield"(%18) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %20 = "firrtl.subfield"(%18) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %21 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%20, %21) : (!firrtl.reset, !firrtl.reset) -> ()
      %22 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%19, %22) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%1, %9) : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> ()
      "firrtl.strictconnect"(%16, %0) : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> ()
      "firrtl.strictconnect"(%11, %18) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = true, portLocations = [#loc], portNames = ["auto"], portSyms = [], portTypes = [!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>], sym_name = "ClockGroupAggregator_pbus", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>):
      %0 = "firrtl.subfield"(%arg0) {fieldIndex = 0 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %1 = "firrtl.subfield"(%arg0) {fieldIndex = 1 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %2 = "firrtl.wire"() {annotations = [], name = "childClock", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.clock
      %3 = "firrtl.wire"() {annotations = [], name = "childReset", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.reset
      %4 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %5 = "firrtl.asClock"(%4) : (!firrtl.const.uint<1>) -> !firrtl.const.clock
      %6 = "firrtl.node"(%5) {annotations = [], name = "_childClock_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.const.clock) -> !firrtl.const.clock
      %7 = "firrtl.constCast"(%6) : (!firrtl.const.clock) -> !firrtl.clock
      "firrtl.strictconnect"(%2, %7) : (!firrtl.clock, !firrtl.clock) -> ()
      %8 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%3, %8) : (!firrtl.reset, !firrtl.reset) -> ()
      %9 = "firrtl.wire"() {annotations = [], name = "nodeOut", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<clock: clock, reset: reset>
      %10 = "firrtl.subfield"(%9) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %11 = "firrtl.subfield"(%9) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %12 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%11, %12) : (!firrtl.reset, !firrtl.reset) -> ()
      %13 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%10, %13) : (!firrtl.clock, !firrtl.clock) -> ()
      %14 = "firrtl.wire"() {annotations = [], name = "nodeIn", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %15 = "firrtl.subfield"(%14) {fieldIndex = 0 : i32} : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> !firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>
      %16 = "firrtl.subfield"(%15) {fieldIndex = 0 : i32} : (!firrtl.bundle<pbus_0: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %17 = "firrtl.subfield"(%16) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %18 = "firrtl.subfield"(%16) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %19 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%18, %19) : (!firrtl.reset, !firrtl.reset) -> ()
      %20 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%17, %20) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%1, %9) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
      "firrtl.strictconnect"(%14, %0) : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> ()
      "firrtl.strictconnect"(%9, %16) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = true, portLocations = [#loc1], portNames = ["auto"], portSyms = [], portTypes = [!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>], sym_name = "ClockGroup_1", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>):
      %0 = "firrtl.subfield"(%arg0) {fieldIndex = 0 : i32} : (!firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %1 = "firrtl.subfield"(%arg0) {fieldIndex = 1 : i32} : (!firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %2 = "firrtl.wire"() {annotations = [], name = "childClock", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.clock
      %3 = "firrtl.wire"() {annotations = [], name = "childReset", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.reset
      %4 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %5 = "firrtl.asClock"(%4) : (!firrtl.const.uint<1>) -> !firrtl.const.clock
      %6 = "firrtl.node"(%5) {annotations = [], name = "_childClock_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.const.clock) -> !firrtl.const.clock
      %7 = "firrtl.constCast"(%6) : (!firrtl.const.clock) -> !firrtl.clock
      "firrtl.strictconnect"(%2, %7) : (!firrtl.clock, !firrtl.clock) -> ()
      %8 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%3, %8) : (!firrtl.reset, !firrtl.reset) -> ()
      %9 = "firrtl.wire"() {annotations = [], name = "anonOut", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<clock: clock, reset: reset>
      %10 = "firrtl.subfield"(%9) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %11 = "firrtl.subfield"(%9) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %12 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%11, %12) : (!firrtl.reset, !firrtl.reset) -> ()
      %13 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%10, %13) : (!firrtl.clock, !firrtl.clock) -> ()
      %14 = "firrtl.wire"() {annotations = [], name = "anonIn", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<clock: clock, reset: reset>
      %15 = "firrtl.subfield"(%14) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %16 = "firrtl.subfield"(%14) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %17 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%16, %17) : (!firrtl.reset, !firrtl.reset) -> ()
      %18 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%15, %18) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%1, %9) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
      "firrtl.strictconnect"(%14, %0) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
      "firrtl.strictconnect"(%9, %14) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = true, portLocations = [#loc2], portNames = ["auto"], portSyms = [], portTypes = [!firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>], sym_name = "FixedClockBroadcast_1", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.bundle<>):
      %0 = "firrtl.wire"() {annotations = [], name = "childClock", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.clock
      %1 = "firrtl.wire"() {annotations = [], name = "childReset", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.reset
      %2 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %3 = "firrtl.asClock"(%2) : (!firrtl.const.uint<1>) -> !firrtl.const.clock
      %4 = "firrtl.node"(%3) {annotations = [], name = "_childClock_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.const.clock) -> !firrtl.const.clock
      %5 = "firrtl.constCast"(%4) : (!firrtl.const.clock) -> !firrtl.clock
      "firrtl.strictconnect"(%0, %5) : (!firrtl.clock, !firrtl.clock) -> ()
      %6 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%1, %6) : (!firrtl.reset, !firrtl.reset) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = true, portLocations = [#loc3], portNames = ["auto"], portSyms = [], portTypes = [!firrtl.bundle<>], sym_name = "BundleBridgeNexus_NoOutput_1", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      "firrtl.skip"() : () -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc4, #loc5, #loc6], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLFIFOFixer_1", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      %0 = "firrtl.wire"() {annotations = [], name = "in", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.vector<bundle<a: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<3>, size: uint<1>, source: uint<1>, address: uint<1>, user: bundle<>, echo: bundle<>, mask: uint<1>, data: uint<8>, corrupt: uint<1>>>, d flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<2>, size: uint<1>, source: uint<1>, sink: uint<1>, denied: uint<1>, user: bundle<>, echo: bundle<>, data: uint<8>, corrupt: uint<1>>>>, 0>
      %1 = "firrtl.wire"() {annotations = [], name = "out", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.vector<bundle<a: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<3>, size: uint<1>, source: uint<1>, address: uint<1>, user: bundle<>, echo: bundle<>, mask: uint<1>, data: uint<8>, corrupt: uint<1>>>, d flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<2>, size: uint<1>, source: uint<1>, sink: uint<1>, denied: uint<1>, user: bundle<>, echo: bundle<>, data: uint<8>, corrupt: uint<1>>>>, 0>
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc7, #loc8, #loc9], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLXbar_pbus_in_i0_o0_a1d8s1k1z1u", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      %0 = "firrtl.wire"() {annotations = [], name = "in", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.vector<bundle<a: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<3>, size: uint<1>, source: uint<1>, address: uint<1>, user: bundle<>, echo: bundle<>, mask: uint<1>, data: uint<8>, corrupt: uint<1>>>, d flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<2>, size: uint<1>, source: uint<1>, sink: uint<1>, denied: uint<1>, user: bundle<>, echo: bundle<>, data: uint<8>, corrupt: uint<1>>>>, 0>
      %1 = "firrtl.wire"() {annotations = [], name = "out", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.vector<bundle<a: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<3>, size: uint<1>, source: uint<1>, address: uint<1>, user: bundle<>, echo: bundle<>, mask: uint<1>, data: uint<8>, corrupt: uint<1>>>, d flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<opcode: uint<3>, param: uint<2>, size: uint<1>, source: uint<1>, sink: uint<1>, denied: uint<1>, user: bundle<>, echo: bundle<>, data: uint<8>, corrupt: uint<1>>>>, 0>
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc10, #loc11, #loc12], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLXbar_pbus_out_i0_o0_a1d8s1k1z1u", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      "firrtl.skip"() : () -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc13, #loc14, #loc15], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLBuffer", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      "firrtl.skip"() : () -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc16, #loc17, #loc18], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLAtomicAutomata_pbus", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<>):
      "firrtl.skip"() : () -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc19, #loc20, #loc21], portNames = ["clock", "reset", "auto"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<>], sym_name = "TLBuffer_1", sym_visibility = "private"} : () -> ()
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.bundle<pbus_clock_groups_in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>, %arg1: !firrtl.clock, %arg2: !firrtl.reset):
      %0 = "firrtl.subfield"(%arg0) {fieldIndex = 0 : i32} : (!firrtl.bundle<pbus_clock_groups_in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %1 = "firrtl.wire"() {annotations = [], name = "childClock", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.clock
      %2 = "firrtl.wire"() {annotations = [], name = "childReset", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.reset
      %3 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %4 = "firrtl.asClock"(%3) : (!firrtl.const.uint<1>) -> !firrtl.const.clock
      %5 = "firrtl.node"(%4) {annotations = [], name = "_childClock_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.const.clock) -> !firrtl.const.clock
      %6 = "firrtl.constCast"(%5) : (!firrtl.const.clock) -> !firrtl.clock
      "firrtl.strictconnect"(%1, %6) : (!firrtl.clock, !firrtl.clock) -> ()
      %7 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%2, %7) : (!firrtl.reset, !firrtl.reset) -> ()
      %8 = "firrtl.instance"() {annotations = [], moduleName = @ClockGroupAggregator_pbus, name = "pbus_clock_groups", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[]], portDirections = true, portNames = ["auto"]} : () -> !firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>
      %9 = "firrtl.subfield"(%8) {fieldIndex = 0 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %10 = "firrtl.subfield"(%8) {fieldIndex = 1 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %11 = "firrtl.instance"() {annotations = [], moduleName = @ClockGroup_1, name = "clockGroup", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[]], portDirections = true, portNames = ["auto"]} : () -> !firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>
      %12 = "firrtl.subfield"(%11) {fieldIndex = 1 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %13 = "firrtl.subfield"(%11) {fieldIndex = 0 : i32} : (!firrtl.bundle<in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>
      %14 = "firrtl.instance"() {annotations = [], moduleName = @FixedClockBroadcast_1, name = "fixedClockNode", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[]], portDirections = true, portNames = ["auto"]} : () -> !firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>
      %15 = "firrtl.subfield"(%14) {fieldIndex = 1 : i32} : (!firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %16 = "firrtl.subfield"(%14) {fieldIndex = 0 : i32} : (!firrtl.bundle<anon_in flip: bundle<clock: clock, reset: reset>, anon_out: bundle<clock: clock, reset: reset>>) -> !firrtl.bundle<clock: clock, reset: reset>
      %17 = "firrtl.instance"() {annotations = [], moduleName = @BundleBridgeNexus_NoOutput_1, name = "broadcast", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[]], portDirections = true, portNames = ["auto"]} : () -> !firrtl.bundle<>
      %18:3 = "firrtl.instance"() {annotations = [], moduleName = @TLFIFOFixer_1, name = "fixer", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%18#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%18#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %19:3 = "firrtl.instance"() {annotations = [], moduleName = @TLXbar_pbus_in_i0_o0_a1d8s1k1z1u, name = "in_xbar", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%19#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%19#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %20:3 = "firrtl.instance"() {annotations = [], moduleName = @TLXbar_pbus_out_i0_o0_a1d8s1k1z1u, name = "out_xbar", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%20#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%20#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %21:3 = "firrtl.instance"() {annotations = [], moduleName = @TLBuffer, name = "buffer", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%21#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%21#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %22:3 = "firrtl.instance"() {annotations = [], moduleName = @TLAtomicAutomata_pbus, name = "atomics", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%22#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%22#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %23:3 = "firrtl.instance"() {annotations = [], moduleName = @TLBuffer_1, name = "buffer_1", nameKind = #firrtl<name_kind interesting_name>, portAnnotations = [[], [], []], portDirections = -4 : i3, portNames = ["clock", "reset", "auto"]} : () -> (!firrtl.clock, !firrtl.reset, !firrtl.bundle<>)
      "firrtl.strictconnect"(%23#0, %1) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%23#1, %2) : (!firrtl.reset, !firrtl.reset) -> ()
      %24 = "firrtl.wire"() {annotations = [], name = "clockSinkNodeIn", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<clock: clock, reset: reset>
      %25 = "firrtl.subfield"(%24) {fieldIndex = 0 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.clock
      %26 = "firrtl.subfield"(%24) {fieldIndex = 1 : i32} : (!firrtl.bundle<clock: clock, reset: reset>) -> !firrtl.reset
      %27 = "firrtl.invalidvalue"() : () -> !firrtl.reset
      "firrtl.strictconnect"(%26, %27) : (!firrtl.reset, !firrtl.reset) -> ()
      %28 = "firrtl.invalidvalue"() : () -> !firrtl.clock
      "firrtl.strictconnect"(%25, %28) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%13, %10) : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> ()
      "firrtl.strictconnect"(%16, %12) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
      "firrtl.strictconnect"(%24, %15) : (!firrtl.bundle<clock: clock, reset: reset>, !firrtl.bundle<clock: clock, reset: reset>) -> ()
      "firrtl.strictconnect"(%9, %0) : (!firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>, !firrtl.bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>) -> ()
      "firrtl.strictconnect"(%1, %25) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%2, %26) : (!firrtl.reset, !firrtl.reset) -> ()
      "firrtl.strictconnect"(%arg1, %25) : (!firrtl.clock, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%arg2, %26) : (!firrtl.reset, !firrtl.reset) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -1 : i3, portLocations = [#loc22, #loc23, #loc24], portNames = ["auto", "clock", "reset"], portSyms = [], portTypes = [!firrtl.bundle<pbus_clock_groups_in flip: bundle<member: bundle<pbus_0: bundle<clock: clock, reset: reset>>>>, !firrtl.clock, !firrtl.reset], sym_name = "PeripheryBus_pbus", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

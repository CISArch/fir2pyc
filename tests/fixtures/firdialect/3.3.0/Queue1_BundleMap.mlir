#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/Queue1_BundleMap.mlir":3:48)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/Queue1_BundleMap.mlir":3:74)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/Queue1_BundleMap.mlir":3:101)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<enq flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, deq: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, count: uint<1>>):
      %0 = "firrtl.subfield"(%arg2) {fieldIndex = 2 : i32} : (!firrtl.bundle<enq flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, deq: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, count: uint<1>>) -> !firrtl.uint<1>
      %1 = "firrtl.subfield"(%arg2) {fieldIndex = 1 : i32} : (!firrtl.bundle<enq flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, deq: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, count: uint<1>>) -> !firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>
      %2 = "firrtl.subfield"(%1) {fieldIndex = 2 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>
      %3 = "firrtl.subfield"(%1) {fieldIndex = 1 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.uint<1>
      %4 = "firrtl.subfield"(%1) {fieldIndex = 0 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.uint<1>
      %5 = "firrtl.subfield"(%arg2) {fieldIndex = 0 : i32} : (!firrtl.bundle<enq flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, deq: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, count: uint<1>>) -> !firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>
      %6 = "firrtl.subfield"(%5) {fieldIndex = 2 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>
      %7 = "firrtl.subfield"(%5) {fieldIndex = 1 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.uint<1>
      %8 = "firrtl.subfield"(%5) {fieldIndex = 0 : i32} : (!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>) -> !firrtl.uint<1>
      %9 = "chirrtl.combmem"() {annotations = [], name = "ram", nameKind = #firrtl<name_kind interesting_name>} : () -> !chirrtl.cmemory<bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, 1>
      %10:2 = "chirrtl.memoryport"(%9) {annotations = [], direction = 0 : i32, name = "io_deq_bits_MPORT"} : (!chirrtl.cmemory<bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, 1>) -> (!firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, !chirrtl.cmemoryport)
      %11:2 = "chirrtl.memoryport"(%9) {annotations = [], direction = 0 : i32, name = "MPORT"} : (!chirrtl.cmemory<bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, 1>) -> (!firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, !chirrtl.cmemoryport)
      %12 = "firrtl.wire"() {annotations = [], name = "enq_ptr_value", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint
      %13 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      "firrtl.connect"(%12, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
      %14 = "firrtl.wire"() {annotations = [], name = "deq_ptr_value", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint
      "firrtl.connect"(%14, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
      %15 = "firrtl.regreset"(%arg0, %arg1, %13) {annotations = [], name = "maybe_full", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.clock, !firrtl.reset, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %16 = "firrtl.eq"(%12, %14) : (!firrtl.uint, !firrtl.uint) -> !firrtl.uint<1>
      %17 = "firrtl.node"(%16) {annotations = [], name = "ptr_match", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %18 = "firrtl.eq"(%15, %13) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %19 = "firrtl.node"(%18) {annotations = [], name = "_empty_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %20 = "firrtl.and"(%17, %19) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %21 = "firrtl.node"(%20) {annotations = [], name = "empty", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %22 = "firrtl.and"(%17, %15) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %23 = "firrtl.node"(%22) {annotations = [], name = "full", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %24 = "firrtl.and"(%8, %7) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %25 = "firrtl.node"(%24) {annotations = [], name = "_do_enq_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %26 = "firrtl.wire"() {annotations = [], name = "do_enq", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint<1>
      "firrtl.strictconnect"(%26, %25) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %27 = "firrtl.and"(%4, %3) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %28 = "firrtl.node"(%27) {annotations = [], name = "_do_deq_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %29 = "firrtl.wire"() {annotations = [], name = "do_deq", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint<1>
      "firrtl.strictconnect"(%29, %28) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      "firrtl.when"(%26) ({
        %48 = "firrtl.wire"() {annotations = [], name = "_WIRE", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint
        "firrtl.connect"(%48, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
        "chirrtl.memoryport.access"(%11#1, %48, %arg0) : (!chirrtl.cmemoryport, !firrtl.uint, !firrtl.clock) -> ()
        "firrtl.strictconnect"(%11#0, %6) : (!firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, !firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      "firrtl.when"(%29) ({
        "firrtl.skip"() : () -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      %30 = "firrtl.neq"(%26, %29) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %31 = "firrtl.node"(%30) {annotations = [], name = "_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.when"(%31) ({
        "firrtl.strictconnect"(%15, %26) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      "firrtl.when"(%13) ({
        "firrtl.connect"(%12, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
        "firrtl.connect"(%14, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
        %48 = "firrtl.constCast"(%13) : (!firrtl.const.uint<1>) -> !firrtl.uint<1>
        "firrtl.strictconnect"(%15, %48) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      }, {
      }) : (!firrtl.const.uint<1>) -> ()
      %32 = "firrtl.eq"(%21, %13) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %33 = "firrtl.node"(%32) {annotations = [], name = "_io_deq_valid_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.strictconnect"(%3, %33) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %34 = "firrtl.eq"(%23, %13) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %35 = "firrtl.node"(%34) {annotations = [], name = "_io_enq_ready_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.strictconnect"(%8, %35) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %36 = "firrtl.wire"() {annotations = [], name = "_io_deq_bits_WIRE", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint
      "firrtl.connect"(%36, %13) : (!firrtl.uint, !firrtl.const.uint<1>) -> ()
      "chirrtl.memoryport.access"(%10#1, %36, %arg0) : (!chirrtl.cmemoryport, !firrtl.uint, !firrtl.clock) -> ()
      "firrtl.strictconnect"(%2, %10#0) : (!firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>, !firrtl.bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>) -> ()
      %37 = "firrtl.sub"(%12, %14) : (!firrtl.uint, !firrtl.uint) -> !firrtl.uint
      %38 = "firrtl.node"(%37) {annotations = [], name = "_ptr_diff_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint) -> !firrtl.uint
      %39 = "firrtl.tail"(%38) {amount = 1 : i32} : (!firrtl.uint) -> !firrtl.uint
      %40 = "firrtl.node"(%39) {annotations = [], name = "ptr_diff", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint) -> !firrtl.uint
      %41 = "firrtl.and"(%15, %17) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %42 = "firrtl.node"(%41) {annotations = [], name = "_io_count_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %43 = "firrtl.constant"() {value = 1 : ui1} : () -> !firrtl.const.uint<1>
      %44 = "firrtl.mux"(%42, %43, %13) : (!firrtl.uint<1>, !firrtl.const.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %45 = "firrtl.node"(%44) {annotations = [], name = "_io_count_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %46 = "firrtl.or"(%45, %40) : (!firrtl.uint<1>, !firrtl.uint) -> !firrtl.uint
      %47 = "firrtl.node"(%46) {annotations = [], name = "_io_count_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint) -> !firrtl.uint
      "firrtl.connect"(%0, %47) : (!firrtl.uint<1>, !firrtl.uint) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc, #loc1, #loc2], portNames = ["clock", "reset", "io"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<enq flip: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, deq: bundle<ready flip: uint<1>, valid: uint<1>, bits: bundle<tl_state: bundle<size: uint<4>, source: uint<5>>>>, count: uint<1>>], sym_name = "Queue1_BundleMap", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

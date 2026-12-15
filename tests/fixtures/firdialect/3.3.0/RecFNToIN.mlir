#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/RecFNToIN.mlir":3:41)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/RecFNToIN.mlir":3:67)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/RecFNToIN.mlir":3:94)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>):
      %0 = "firrtl.subfield"(%arg2) {fieldIndex = 4 : i32} : (!firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>) -> !firrtl.uint<3>
      %1 = "firrtl.subfield"(%arg2) {fieldIndex = 3 : i32} : (!firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>) -> !firrtl.uint<64>
      %2 = "firrtl.subfield"(%arg2) {fieldIndex = 2 : i32} : (!firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>) -> !firrtl.uint<1>
      %3 = "firrtl.subfield"(%arg2) {fieldIndex = 1 : i32} : (!firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>) -> !firrtl.uint<3>
      %4 = "firrtl.subfield"(%arg2) {fieldIndex = 0 : i32} : (!firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>) -> !firrtl.uint<65>
      %5 = "firrtl.bits"(%4) {hi = 63 : i32, lo = 52 : i32} : (!firrtl.uint<65>) -> !firrtl.uint<12>
      %6 = "firrtl.node"(%5) {annotations = [], name = "rawIn_exp", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<12>) -> !firrtl.uint<12>
      %7 = "firrtl.bits"(%6) {hi = 11 : i32, lo = 9 : i32} : (!firrtl.uint<12>) -> !firrtl.uint<3>
      %8 = "firrtl.node"(%7) {annotations = [], name = "_rawIn_isZero_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<3>) -> !firrtl.uint<3>
      %9 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %10 = "firrtl.eq"(%8, %9) : (!firrtl.uint<3>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %11 = "firrtl.node"(%10) {annotations = [], name = "rawIn_isZero", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %12 = "firrtl.bits"(%6) {hi = 11 : i32, lo = 10 : i32} : (!firrtl.uint<12>) -> !firrtl.uint<2>
      %13 = "firrtl.node"(%12) {annotations = [], name = "_rawIn_isSpecial_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %14 = "firrtl.constant"() {value = 3 : ui2} : () -> !firrtl.const.uint<2>
      %15 = "firrtl.eq"(%13, %14) : (!firrtl.uint<2>, !firrtl.const.uint<2>) -> !firrtl.uint<1>
      %16 = "firrtl.node"(%15) {annotations = [], name = "rawIn_isSpecial", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %17 = "firrtl.wire"() {annotations = [], name = "rawIn", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>
      %18 = "firrtl.subfield"(%17) {fieldIndex = 5 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.uint<54>
      %19 = "firrtl.subfield"(%17) {fieldIndex = 4 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.sint<13>
      %20 = "firrtl.subfield"(%17) {fieldIndex = 3 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.uint<1>
      %21 = "firrtl.subfield"(%17) {fieldIndex = 2 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.uint<1>
      %22 = "firrtl.subfield"(%17) {fieldIndex = 1 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.uint<1>
      %23 = "firrtl.subfield"(%17) {fieldIndex = 0 : i32} : (!firrtl.bundle<isNaN: uint<1>, isInf: uint<1>, isZero: uint<1>, sign: uint<1>, sExp: sint<13>, sig: uint<54>>) -> !firrtl.uint<1>
      %24 = "firrtl.bits"(%6) {hi = 9 : i32, lo = 9 : i32} : (!firrtl.uint<12>) -> !firrtl.uint<1>
      %25 = "firrtl.node"(%24) {annotations = [], name = "_rawIn_out_isNaN_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %26 = "firrtl.and"(%16, %25) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %27 = "firrtl.node"(%26) {annotations = [], name = "_rawIn_out_isNaN_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.strictconnect"(%23, %27) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %28 = "firrtl.bits"(%6) {hi = 9 : i32, lo = 9 : i32} : (!firrtl.uint<12>) -> !firrtl.uint<1>
      %29 = "firrtl.node"(%28) {annotations = [], name = "_rawIn_out_isInf_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %30 = "firrtl.eq"(%29, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %31 = "firrtl.node"(%30) {annotations = [], name = "_rawIn_out_isInf_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %32 = "firrtl.and"(%16, %31) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %33 = "firrtl.node"(%32) {annotations = [], name = "_rawIn_out_isInf_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.strictconnect"(%22, %33) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      "firrtl.strictconnect"(%21, %11) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %34 = "firrtl.bits"(%4) {hi = 64 : i32, lo = 64 : i32} : (!firrtl.uint<65>) -> !firrtl.uint<1>
      %35 = "firrtl.node"(%34) {annotations = [], name = "_rawIn_out_sign_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.strictconnect"(%20, %35) : (!firrtl.uint<1>, !firrtl.uint<1>) -> ()
      %36 = "firrtl.cvt"(%6) : (!firrtl.uint<12>) -> !firrtl.sint<13>
      %37 = "firrtl.node"(%36) {annotations = [], name = "_rawIn_out_sExp_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.sint<13>) -> !firrtl.sint<13>
      "firrtl.strictconnect"(%19, %37) : (!firrtl.sint<13>, !firrtl.sint<13>) -> ()
      %38 = "firrtl.eq"(%11, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %39 = "firrtl.node"(%38) {annotations = [], name = "_rawIn_out_sig_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %40 = "firrtl.cat"(%9, %39) : (!firrtl.const.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<2>
      %41 = "firrtl.node"(%40) {annotations = [], name = "_rawIn_out_sig_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %42 = "firrtl.bits"(%4) {hi = 51 : i32, lo = 0 : i32} : (!firrtl.uint<65>) -> !firrtl.uint<52>
      %43 = "firrtl.node"(%42) {annotations = [], name = "_rawIn_out_sig_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<52>) -> !firrtl.uint<52>
      %44 = "firrtl.cat"(%41, %43) : (!firrtl.uint<2>, !firrtl.uint<52>) -> !firrtl.uint<54>
      %45 = "firrtl.node"(%44) {annotations = [], name = "_rawIn_out_sig_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<54>) -> !firrtl.uint<54>
      "firrtl.strictconnect"(%18, %45) : (!firrtl.uint<54>, !firrtl.uint<54>) -> ()
      %46 = "firrtl.bits"(%19) {hi = 11 : i32, lo = 11 : i32} : (!firrtl.sint<13>) -> !firrtl.uint<1>
      %47 = "firrtl.node"(%46) {annotations = [], name = "magGeOne", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %48 = "firrtl.bits"(%19) {hi = 10 : i32, lo = 0 : i32} : (!firrtl.sint<13>) -> !firrtl.uint<11>
      %49 = "firrtl.node"(%48) {annotations = [], name = "posExp", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<11>) -> !firrtl.uint<11>
      %50 = "firrtl.eq"(%47, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %51 = "firrtl.node"(%50) {annotations = [], name = "_magJustBelowOne_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %52 = "firrtl.andr"(%49) : (!firrtl.uint<11>) -> !firrtl.uint<1>
      %53 = "firrtl.node"(%52) {annotations = [], name = "_magJustBelowOne_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %54 = "firrtl.and"(%51, %53) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %55 = "firrtl.node"(%54) {annotations = [], name = "magJustBelowOne", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %56 = "firrtl.constant"() {value = 0 : ui3} : () -> !firrtl.const.uint<3>
      %57 = "firrtl.eq"(%3, %56) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %58 = "firrtl.node"(%57) {annotations = [], name = "roundingMode_near_even", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %59 = "firrtl.constant"() {value = 1 : ui3} : () -> !firrtl.const.uint<3>
      %60 = "firrtl.eq"(%3, %59) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %61 = "firrtl.node"(%60) {annotations = [], name = "roundingMode_minMag", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %62 = "firrtl.constant"() {value = 2 : ui3} : () -> !firrtl.const.uint<3>
      %63 = "firrtl.eq"(%3, %62) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %64 = "firrtl.node"(%63) {annotations = [], name = "roundingMode_min", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %65 = "firrtl.constant"() {value = 3 : ui3} : () -> !firrtl.const.uint<3>
      %66 = "firrtl.eq"(%3, %65) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %67 = "firrtl.node"(%66) {annotations = [], name = "roundingMode_max", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %68 = "firrtl.constant"() {value = 4 : ui3} : () -> !firrtl.const.uint<3>
      %69 = "firrtl.eq"(%3, %68) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %70 = "firrtl.node"(%69) {annotations = [], name = "roundingMode_near_maxMag", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %71 = "firrtl.constant"() {value = 6 : ui3} : () -> !firrtl.const.uint<3>
      %72 = "firrtl.eq"(%3, %71) : (!firrtl.uint<3>, !firrtl.const.uint<3>) -> !firrtl.uint<1>
      %73 = "firrtl.node"(%72) {annotations = [], name = "roundingMode_odd", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %74 = "firrtl.bits"(%18) {hi = 51 : i32, lo = 0 : i32} : (!firrtl.uint<54>) -> !firrtl.uint<52>
      %75 = "firrtl.node"(%74) {annotations = [], name = "_shiftedSig_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<52>) -> !firrtl.uint<52>
      %76 = "firrtl.cat"(%47, %75) : (!firrtl.uint<1>, !firrtl.uint<52>) -> !firrtl.uint<53>
      %77 = "firrtl.node"(%76) {annotations = [], name = "_shiftedSig_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<53>) -> !firrtl.uint<53>
      %78 = "firrtl.bits"(%19) {hi = 5 : i32, lo = 0 : i32} : (!firrtl.sint<13>) -> !firrtl.uint<6>
      %79 = "firrtl.node"(%78) {annotations = [], name = "_shiftedSig_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<6>) -> !firrtl.uint<6>
      %80 = "firrtl.mux"(%47, %79, %9) : (!firrtl.uint<1>, !firrtl.uint<6>, !firrtl.const.uint<1>) -> !firrtl.uint<6>
      %81 = "firrtl.node"(%80) {annotations = [], name = "_shiftedSig_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<6>) -> !firrtl.uint<6>
      %82 = "firrtl.dshl"(%77, %81) : (!firrtl.uint<53>, !firrtl.uint<6>) -> !firrtl.uint<116>
      %83 = "firrtl.node"(%82) {annotations = [], name = "shiftedSig", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<116>) -> !firrtl.uint<116>
      %84 = "firrtl.shr"(%83) {amount = 51 : i32} : (!firrtl.uint<116>) -> !firrtl.uint<65>
      %85 = "firrtl.node"(%84) {annotations = [], name = "_alignedSig_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<65>) -> !firrtl.uint<65>
      %86 = "firrtl.bits"(%83) {hi = 50 : i32, lo = 0 : i32} : (!firrtl.uint<116>) -> !firrtl.uint<51>
      %87 = "firrtl.node"(%86) {annotations = [], name = "_alignedSig_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<51>) -> !firrtl.uint<51>
      %88 = "firrtl.orr"(%87) : (!firrtl.uint<51>) -> !firrtl.uint<1>
      %89 = "firrtl.node"(%88) {annotations = [], name = "_alignedSig_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %90 = "firrtl.cat"(%85, %89) : (!firrtl.uint<65>, !firrtl.uint<1>) -> !firrtl.uint<66>
      %91 = "firrtl.node"(%90) {annotations = [], name = "alignedSig", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<66>) -> !firrtl.uint<66>
      %92 = "firrtl.shr"(%91) {amount = 2 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<64>
      %93 = "firrtl.node"(%92) {annotations = [], name = "_unroundedInt_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %94 = "firrtl.constant"() {value = 0 : ui64} : () -> !firrtl.const.uint<64>
      %95 = "firrtl.or"(%94, %93) : (!firrtl.const.uint<64>, !firrtl.uint<64>) -> !firrtl.uint<64>
      %96 = "firrtl.node"(%95) {annotations = [], name = "unroundedInt", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %97 = "firrtl.bits"(%91) {hi = 1 : i32, lo = 0 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<2>
      %98 = "firrtl.node"(%97) {annotations = [], name = "_common_inexact_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %99 = "firrtl.orr"(%98) : (!firrtl.uint<2>) -> !firrtl.uint<1>
      %100 = "firrtl.node"(%99) {annotations = [], name = "_common_inexact_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %101 = "firrtl.eq"(%21, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %102 = "firrtl.node"(%101) {annotations = [], name = "_common_inexact_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %103 = "firrtl.mux"(%47, %100, %102) : (!firrtl.uint<1>, !firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %104 = "firrtl.node"(%103) {annotations = [], name = "common_inexact", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %105 = "firrtl.bits"(%91) {hi = 2 : i32, lo = 1 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<2>
      %106 = "firrtl.node"(%105) {annotations = [], name = "_roundIncr_near_even_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %107 = "firrtl.andr"(%106) : (!firrtl.uint<2>) -> !firrtl.uint<1>
      %108 = "firrtl.node"(%107) {annotations = [], name = "_roundIncr_near_even_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %109 = "firrtl.bits"(%91) {hi = 1 : i32, lo = 0 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<2>
      %110 = "firrtl.node"(%109) {annotations = [], name = "_roundIncr_near_even_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %111 = "firrtl.andr"(%110) : (!firrtl.uint<2>) -> !firrtl.uint<1>
      %112 = "firrtl.node"(%111) {annotations = [], name = "_roundIncr_near_even_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %113 = "firrtl.or"(%108, %112) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %114 = "firrtl.node"(%113) {annotations = [], name = "_roundIncr_near_even_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %115 = "firrtl.and"(%47, %114) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %116 = "firrtl.node"(%115) {annotations = [], name = "_roundIncr_near_even_T_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %117 = "firrtl.bits"(%91) {hi = 1 : i32, lo = 0 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<2>
      %118 = "firrtl.node"(%117) {annotations = [], name = "_roundIncr_near_even_T_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %119 = "firrtl.orr"(%118) : (!firrtl.uint<2>) -> !firrtl.uint<1>
      %120 = "firrtl.node"(%119) {annotations = [], name = "_roundIncr_near_even_T_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %121 = "firrtl.and"(%55, %120) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %122 = "firrtl.node"(%121) {annotations = [], name = "_roundIncr_near_even_T_8", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %123 = "firrtl.or"(%116, %122) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %124 = "firrtl.node"(%123) {annotations = [], name = "roundIncr_near_even", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %125 = "firrtl.bits"(%91) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<66>) -> !firrtl.uint<1>
      %126 = "firrtl.node"(%125) {annotations = [], name = "_roundIncr_near_maxMag_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %127 = "firrtl.and"(%47, %126) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %128 = "firrtl.node"(%127) {annotations = [], name = "_roundIncr_near_maxMag_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %129 = "firrtl.or"(%128, %55) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %130 = "firrtl.node"(%129) {annotations = [], name = "roundIncr_near_maxMag", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %131 = "firrtl.and"(%58, %124) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %132 = "firrtl.node"(%131) {annotations = [], name = "_roundIncr_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %133 = "firrtl.and"(%70, %130) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %134 = "firrtl.node"(%133) {annotations = [], name = "_roundIncr_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %135 = "firrtl.or"(%132, %134) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %136 = "firrtl.node"(%135) {annotations = [], name = "_roundIncr_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %137 = "firrtl.or"(%64, %73) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %138 = "firrtl.node"(%137) {annotations = [], name = "_roundIncr_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %139 = "firrtl.and"(%20, %104) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %140 = "firrtl.node"(%139) {annotations = [], name = "_roundIncr_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %141 = "firrtl.and"(%138, %140) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %142 = "firrtl.node"(%141) {annotations = [], name = "_roundIncr_T_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %143 = "firrtl.or"(%136, %142) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %144 = "firrtl.node"(%143) {annotations = [], name = "_roundIncr_T_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %145 = "firrtl.eq"(%20, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %146 = "firrtl.node"(%145) {annotations = [], name = "_roundIncr_T_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %147 = "firrtl.and"(%146, %104) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %148 = "firrtl.node"(%147) {annotations = [], name = "_roundIncr_T_8", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %149 = "firrtl.and"(%67, %148) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %150 = "firrtl.node"(%149) {annotations = [], name = "_roundIncr_T_9", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %151 = "firrtl.or"(%144, %150) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %152 = "firrtl.node"(%151) {annotations = [], name = "roundIncr", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %153 = "firrtl.not"(%96) : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %154 = "firrtl.node"(%153) {annotations = [], name = "_complUnroundedInt_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %155 = "firrtl.mux"(%20, %154, %96) : (!firrtl.uint<1>, !firrtl.uint<64>, !firrtl.uint<64>) -> !firrtl.uint<64>
      %156 = "firrtl.node"(%155) {annotations = [], name = "complUnroundedInt", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %157 = "firrtl.xor"(%152, %20) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %158 = "firrtl.node"(%157) {annotations = [], name = "_roundedInt_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %159 = "firrtl.constant"() {value = 1 : ui1} : () -> !firrtl.const.uint<1>
      %160 = "firrtl.add"(%156, %159) : (!firrtl.uint<64>, !firrtl.const.uint<1>) -> !firrtl.uint<65>
      %161 = "firrtl.node"(%160) {annotations = [], name = "_roundedInt_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<65>) -> !firrtl.uint<65>
      %162 = "firrtl.tail"(%161) {amount = 1 : i32} : (!firrtl.uint<65>) -> !firrtl.uint<64>
      %163 = "firrtl.node"(%162) {annotations = [], name = "_roundedInt_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %164 = "firrtl.mux"(%158, %163, %156) : (!firrtl.uint<1>, !firrtl.uint<64>, !firrtl.uint<64>) -> !firrtl.uint<64>
      %165 = "firrtl.node"(%164) {annotations = [], name = "_roundedInt_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %166 = "firrtl.and"(%73, %104) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %167 = "firrtl.node"(%166) {annotations = [], name = "_roundedInt_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %168 = "firrtl.or"(%165, %167) : (!firrtl.uint<64>, !firrtl.uint<1>) -> !firrtl.uint<64>
      %169 = "firrtl.node"(%168) {annotations = [], name = "roundedInt", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %170 = "firrtl.constant"() {value = 63 : ui6} : () -> !firrtl.const.uint<6>
      %171 = "firrtl.eq"(%49, %170) : (!firrtl.uint<11>, !firrtl.const.uint<6>) -> !firrtl.uint<1>
      %172 = "firrtl.node"(%171) {annotations = [], name = "magGeOne_atOverflowEdge", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %173 = "firrtl.bits"(%96) {hi = 61 : i32, lo = 0 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<62>
      %174 = "firrtl.node"(%173) {annotations = [], name = "_roundCarryBut2_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<62>) -> !firrtl.uint<62>
      %175 = "firrtl.andr"(%174) : (!firrtl.uint<62>) -> !firrtl.uint<1>
      %176 = "firrtl.node"(%175) {annotations = [], name = "_roundCarryBut2_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %177 = "firrtl.and"(%176, %152) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %178 = "firrtl.node"(%177) {annotations = [], name = "roundCarryBut2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %179 = "firrtl.constant"() {value = 64 : ui7} : () -> !firrtl.const.uint<7>
      %180 = "firrtl.geq"(%49, %179) : (!firrtl.uint<11>, !firrtl.const.uint<7>) -> !firrtl.uint<1>
      %181 = "firrtl.node"(%180) {annotations = [], name = "_common_overflow_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %182 = "firrtl.bits"(%96) {hi = 62 : i32, lo = 0 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<63>
      %183 = "firrtl.node"(%182) {annotations = [], name = "_common_overflow_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<63>) -> !firrtl.uint<63>
      %184 = "firrtl.orr"(%183) : (!firrtl.uint<63>) -> !firrtl.uint<1>
      %185 = "firrtl.node"(%184) {annotations = [], name = "_common_overflow_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %186 = "firrtl.or"(%185, %152) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %187 = "firrtl.node"(%186) {annotations = [], name = "_common_overflow_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %188 = "firrtl.and"(%172, %187) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %189 = "firrtl.node"(%188) {annotations = [], name = "_common_overflow_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %190 = "firrtl.constant"() {value = 62 : ui6} : () -> !firrtl.const.uint<6>
      %191 = "firrtl.eq"(%49, %190) : (!firrtl.uint<11>, !firrtl.const.uint<6>) -> !firrtl.uint<1>
      %192 = "firrtl.node"(%191) {annotations = [], name = "_common_overflow_T_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %193 = "firrtl.and"(%192, %178) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %194 = "firrtl.node"(%193) {annotations = [], name = "_common_overflow_T_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %195 = "firrtl.or"(%172, %194) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %196 = "firrtl.node"(%195) {annotations = [], name = "_common_overflow_T_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %197 = "firrtl.mux"(%20, %189, %196) : (!firrtl.uint<1>, !firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %198 = "firrtl.node"(%197) {annotations = [], name = "_common_overflow_T_8", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %199 = "firrtl.bits"(%96) {hi = 62 : i32, lo = 62 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<1>
      %200 = "firrtl.node"(%199) {annotations = [], name = "_common_overflow_T_9", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %201 = "firrtl.and"(%172, %200) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %202 = "firrtl.node"(%201) {annotations = [], name = "_common_overflow_T_10", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %203 = "firrtl.and"(%202, %178) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %204 = "firrtl.node"(%203) {annotations = [], name = "_common_overflow_T_11", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %205 = "firrtl.or"(%20, %204) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %206 = "firrtl.node"(%205) {annotations = [], name = "_common_overflow_T_12", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %207 = "firrtl.mux"(%2, %198, %206) : (!firrtl.uint<1>, !firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %208 = "firrtl.node"(%207) {annotations = [], name = "_common_overflow_T_13", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %209 = "firrtl.or"(%181, %208) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %210 = "firrtl.node"(%209) {annotations = [], name = "_common_overflow_T_14", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %211 = "firrtl.eq"(%2, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %212 = "firrtl.node"(%211) {annotations = [], name = "_common_overflow_T_15", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %213 = "firrtl.and"(%212, %20) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %214 = "firrtl.node"(%213) {annotations = [], name = "_common_overflow_T_16", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %215 = "firrtl.and"(%214, %152) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %216 = "firrtl.node"(%215) {annotations = [], name = "_common_overflow_T_17", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %217 = "firrtl.mux"(%47, %210, %216) : (!firrtl.uint<1>, !firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %218 = "firrtl.node"(%217) {annotations = [], name = "common_overflow", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %219 = "firrtl.or"(%23, %22) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %220 = "firrtl.node"(%219) {annotations = [], name = "invalidExc", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %221 = "firrtl.eq"(%220, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %222 = "firrtl.node"(%221) {annotations = [], name = "_overflow_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %223 = "firrtl.and"(%222, %218) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %224 = "firrtl.node"(%223) {annotations = [], name = "overflow", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %225 = "firrtl.eq"(%220, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %226 = "firrtl.node"(%225) {annotations = [], name = "_inexact_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %227 = "firrtl.eq"(%218, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %228 = "firrtl.node"(%227) {annotations = [], name = "_inexact_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %229 = "firrtl.and"(%226, %228) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %230 = "firrtl.node"(%229) {annotations = [], name = "_inexact_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %231 = "firrtl.and"(%230, %104) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %232 = "firrtl.node"(%231) {annotations = [], name = "inexact", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %233 = "firrtl.eq"(%23, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %234 = "firrtl.node"(%233) {annotations = [], name = "_excSign_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %235 = "firrtl.and"(%234, %20) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %236 = "firrtl.node"(%235) {annotations = [], name = "excSign", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %237 = "firrtl.eq"(%2, %236) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %238 = "firrtl.node"(%237) {annotations = [], name = "_excOut_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %239 = "firrtl.constant"() {value = 9223372036854775808 : ui64} : () -> !firrtl.const.uint<64>
      %240 = "firrtl.mux"(%238, %239, %9) : (!firrtl.uint<1>, !firrtl.const.uint<64>, !firrtl.const.uint<1>) -> !firrtl.uint<64>
      %241 = "firrtl.node"(%240) {annotations = [], name = "_excOut_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %242 = "firrtl.eq"(%236, %9) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %243 = "firrtl.node"(%242) {annotations = [], name = "_excOut_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %244 = "firrtl.constant"() {value = 9223372036854775807 : ui63} : () -> !firrtl.const.uint<63>
      %245 = "firrtl.mux"(%243, %244, %9) : (!firrtl.uint<1>, !firrtl.const.uint<63>, !firrtl.const.uint<1>) -> !firrtl.uint<63>
      %246 = "firrtl.node"(%245) {annotations = [], name = "_excOut_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<63>) -> !firrtl.uint<63>
      %247 = "firrtl.or"(%241, %246) : (!firrtl.uint<64>, !firrtl.uint<63>) -> !firrtl.uint<64>
      %248 = "firrtl.node"(%247) {annotations = [], name = "excOut", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %249 = "firrtl.or"(%220, %218) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %250 = "firrtl.node"(%249) {annotations = [], name = "_io_out_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %251 = "firrtl.mux"(%250, %248, %169) : (!firrtl.uint<1>, !firrtl.uint<64>, !firrtl.uint<64>) -> !firrtl.uint<64>
      %252 = "firrtl.node"(%251) {annotations = [], name = "_io_out_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      "firrtl.strictconnect"(%1, %252) : (!firrtl.uint<64>, !firrtl.uint<64>) -> ()
      %253 = "firrtl.cat"(%220, %224) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<2>
      %254 = "firrtl.node"(%253) {annotations = [], name = "_io_intExceptionFlags_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<2>) -> !firrtl.uint<2>
      %255 = "firrtl.cat"(%254, %232) : (!firrtl.uint<2>, !firrtl.uint<1>) -> !firrtl.uint<3>
      %256 = "firrtl.node"(%255) {annotations = [], name = "_io_intExceptionFlags_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<3>) -> !firrtl.uint<3>
      "firrtl.strictconnect"(%0, %256) : (!firrtl.uint<3>, !firrtl.uint<3>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc, #loc1, #loc2], portNames = ["clock", "reset", "io"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<in flip: uint<65>, roundingMode flip: uint<3>, signedOut flip: uint<1>, out: uint<64>, intExceptionFlags: uint<3>>], sym_name = "RecFNToIN", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

#loc = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/DCacheDataArray.mlir":3:47)
#loc1 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/DCacheDataArray.mlir":3:73)
#loc2 = loc("/home/lidongzhe/pycircuit-workspace/fir2pyc-mlir/tests/fixtures/firdialect/3.3.0/DCacheDataArray.mlir":3:100)
"builtin.module"() ({
  "firrtl.circuit"() ({
    "firrtl.module"() ({
    ^bb0(%arg0: !firrtl.clock, %arg1: !firrtl.reset, %arg2: !firrtl.bundle<req flip: bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>, resp: vector<uint<64>, 4>>):
      %0 = "firrtl.subfield"(%arg2) {fieldIndex = 1 : i32} : (!firrtl.bundle<req flip: bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>, resp: vector<uint<64>, 4>>) -> !firrtl.vector<uint<64>, 4>
      %1 = "firrtl.subindex"(%0) {index = 3 : i32} : (!firrtl.vector<uint<64>, 4>) -> !firrtl.uint<64>
      %2 = "firrtl.subindex"(%0) {index = 2 : i32} : (!firrtl.vector<uint<64>, 4>) -> !firrtl.uint<64>
      %3 = "firrtl.subindex"(%0) {index = 1 : i32} : (!firrtl.vector<uint<64>, 4>) -> !firrtl.uint<64>
      %4 = "firrtl.subindex"(%0) {index = 0 : i32} : (!firrtl.vector<uint<64>, 4>) -> !firrtl.uint<64>
      %5 = "firrtl.subfield"(%arg2) {fieldIndex = 0 : i32} : (!firrtl.bundle<req flip: bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>, resp: vector<uint<64>, 4>>) -> !firrtl.bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>
      %6 = "firrtl.subfield"(%5) {fieldIndex = 0 : i32} : (!firrtl.bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>) -> !firrtl.uint<1>
      %7 = "firrtl.subfield"(%5) {fieldIndex = 1 : i32} : (!firrtl.bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>) -> !firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>
      %8 = "firrtl.subfield"(%7) {fieldIndex = 1 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<1>
      %9 = "firrtl.subfield"(%7) {fieldIndex = 3 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<1>
      %10 = "firrtl.subfield"(%7) {fieldIndex = 0 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<12>
      %11 = "firrtl.subfield"(%7) {fieldIndex = 2 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<64>
      %12 = "firrtl.subfield"(%7) {fieldIndex = 5 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<4>
      %13 = "firrtl.subfield"(%7) {fieldIndex = 4 : i32} : (!firrtl.bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>) -> !firrtl.uint<8>
      %14 = "firrtl.bits"(%13) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %15 = "firrtl.node"(%14) {annotations = [], name = "eccMask_0", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %16 = "firrtl.bits"(%13) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %17 = "firrtl.node"(%16) {annotations = [], name = "eccMask_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %18 = "firrtl.bits"(%13) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %19 = "firrtl.node"(%18) {annotations = [], name = "eccMask_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %20 = "firrtl.bits"(%13) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %21 = "firrtl.node"(%20) {annotations = [], name = "eccMask_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %22 = "firrtl.bits"(%13) {hi = 4 : i32, lo = 4 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %23 = "firrtl.node"(%22) {annotations = [], name = "eccMask_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %24 = "firrtl.bits"(%13) {hi = 5 : i32, lo = 5 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %25 = "firrtl.node"(%24) {annotations = [], name = "eccMask_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %26 = "firrtl.bits"(%13) {hi = 6 : i32, lo = 6 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %27 = "firrtl.node"(%26) {annotations = [], name = "eccMask_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %28 = "firrtl.bits"(%13) {hi = 7 : i32, lo = 7 : i32} : (!firrtl.uint<8>) -> !firrtl.uint<1>
      %29 = "firrtl.node"(%28) {annotations = [], name = "eccMask_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %30 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %31 = "firrtl.node"(%30) {annotations = [], name = "_wMask_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %32 = "firrtl.and"(%15, %31) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %33 = "firrtl.node"(%32) {annotations = [], name = "wMask_0", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %34 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %35 = "firrtl.node"(%34) {annotations = [], name = "_wMask_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %36 = "firrtl.and"(%17, %35) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %37 = "firrtl.node"(%36) {annotations = [], name = "wMask_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %38 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %39 = "firrtl.node"(%38) {annotations = [], name = "_wMask_T_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %40 = "firrtl.and"(%19, %39) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %41 = "firrtl.node"(%40) {annotations = [], name = "wMask_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %42 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %43 = "firrtl.node"(%42) {annotations = [], name = "_wMask_T_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %44 = "firrtl.and"(%21, %43) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %45 = "firrtl.node"(%44) {annotations = [], name = "wMask_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %46 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %47 = "firrtl.node"(%46) {annotations = [], name = "_wMask_T_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %48 = "firrtl.and"(%23, %47) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %49 = "firrtl.node"(%48) {annotations = [], name = "wMask_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %50 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %51 = "firrtl.node"(%50) {annotations = [], name = "_wMask_T_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %52 = "firrtl.and"(%25, %51) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %53 = "firrtl.node"(%52) {annotations = [], name = "wMask_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %54 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %55 = "firrtl.node"(%54) {annotations = [], name = "_wMask_T_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %56 = "firrtl.and"(%27, %55) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %57 = "firrtl.node"(%56) {annotations = [], name = "wMask_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %58 = "firrtl.bits"(%12) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %59 = "firrtl.node"(%58) {annotations = [], name = "_wMask_T_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %60 = "firrtl.and"(%29, %59) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %61 = "firrtl.node"(%60) {annotations = [], name = "wMask_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %62 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %63 = "firrtl.node"(%62) {annotations = [], name = "_wMask_T_8", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %64 = "firrtl.and"(%15, %63) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %65 = "firrtl.node"(%64) {annotations = [], name = "wMask_8", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %66 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %67 = "firrtl.node"(%66) {annotations = [], name = "_wMask_T_9", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %68 = "firrtl.and"(%17, %67) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %69 = "firrtl.node"(%68) {annotations = [], name = "wMask_9", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %70 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %71 = "firrtl.node"(%70) {annotations = [], name = "_wMask_T_10", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %72 = "firrtl.and"(%19, %71) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %73 = "firrtl.node"(%72) {annotations = [], name = "wMask_10", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %74 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %75 = "firrtl.node"(%74) {annotations = [], name = "_wMask_T_11", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %76 = "firrtl.and"(%21, %75) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %77 = "firrtl.node"(%76) {annotations = [], name = "wMask_11", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %78 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %79 = "firrtl.node"(%78) {annotations = [], name = "_wMask_T_12", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %80 = "firrtl.and"(%23, %79) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %81 = "firrtl.node"(%80) {annotations = [], name = "wMask_12", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %82 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %83 = "firrtl.node"(%82) {annotations = [], name = "_wMask_T_13", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %84 = "firrtl.and"(%25, %83) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %85 = "firrtl.node"(%84) {annotations = [], name = "wMask_13", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %86 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %87 = "firrtl.node"(%86) {annotations = [], name = "_wMask_T_14", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %88 = "firrtl.and"(%27, %87) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %89 = "firrtl.node"(%88) {annotations = [], name = "wMask_14", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %90 = "firrtl.bits"(%12) {hi = 1 : i32, lo = 1 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %91 = "firrtl.node"(%90) {annotations = [], name = "_wMask_T_15", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %92 = "firrtl.and"(%29, %91) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %93 = "firrtl.node"(%92) {annotations = [], name = "wMask_15", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %94 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %95 = "firrtl.node"(%94) {annotations = [], name = "_wMask_T_16", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %96 = "firrtl.and"(%15, %95) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %97 = "firrtl.node"(%96) {annotations = [], name = "wMask_16", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %98 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %99 = "firrtl.node"(%98) {annotations = [], name = "_wMask_T_17", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %100 = "firrtl.and"(%17, %99) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %101 = "firrtl.node"(%100) {annotations = [], name = "wMask_17", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %102 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %103 = "firrtl.node"(%102) {annotations = [], name = "_wMask_T_18", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %104 = "firrtl.and"(%19, %103) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %105 = "firrtl.node"(%104) {annotations = [], name = "wMask_18", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %106 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %107 = "firrtl.node"(%106) {annotations = [], name = "_wMask_T_19", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %108 = "firrtl.and"(%21, %107) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %109 = "firrtl.node"(%108) {annotations = [], name = "wMask_19", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %110 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %111 = "firrtl.node"(%110) {annotations = [], name = "_wMask_T_20", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %112 = "firrtl.and"(%23, %111) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %113 = "firrtl.node"(%112) {annotations = [], name = "wMask_20", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %114 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %115 = "firrtl.node"(%114) {annotations = [], name = "_wMask_T_21", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %116 = "firrtl.and"(%25, %115) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %117 = "firrtl.node"(%116) {annotations = [], name = "wMask_21", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %118 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %119 = "firrtl.node"(%118) {annotations = [], name = "_wMask_T_22", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %120 = "firrtl.and"(%27, %119) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %121 = "firrtl.node"(%120) {annotations = [], name = "wMask_22", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %122 = "firrtl.bits"(%12) {hi = 2 : i32, lo = 2 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %123 = "firrtl.node"(%122) {annotations = [], name = "_wMask_T_23", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %124 = "firrtl.and"(%29, %123) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %125 = "firrtl.node"(%124) {annotations = [], name = "wMask_23", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %126 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %127 = "firrtl.node"(%126) {annotations = [], name = "_wMask_T_24", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %128 = "firrtl.and"(%15, %127) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %129 = "firrtl.node"(%128) {annotations = [], name = "wMask_24", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %130 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %131 = "firrtl.node"(%130) {annotations = [], name = "_wMask_T_25", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %132 = "firrtl.and"(%17, %131) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %133 = "firrtl.node"(%132) {annotations = [], name = "wMask_25", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %134 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %135 = "firrtl.node"(%134) {annotations = [], name = "_wMask_T_26", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %136 = "firrtl.and"(%19, %135) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %137 = "firrtl.node"(%136) {annotations = [], name = "wMask_26", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %138 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %139 = "firrtl.node"(%138) {annotations = [], name = "_wMask_T_27", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %140 = "firrtl.and"(%21, %139) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %141 = "firrtl.node"(%140) {annotations = [], name = "wMask_27", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %142 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %143 = "firrtl.node"(%142) {annotations = [], name = "_wMask_T_28", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %144 = "firrtl.and"(%23, %143) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %145 = "firrtl.node"(%144) {annotations = [], name = "wMask_28", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %146 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %147 = "firrtl.node"(%146) {annotations = [], name = "_wMask_T_29", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %148 = "firrtl.and"(%25, %147) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %149 = "firrtl.node"(%148) {annotations = [], name = "wMask_29", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %150 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %151 = "firrtl.node"(%150) {annotations = [], name = "_wMask_T_30", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %152 = "firrtl.and"(%27, %151) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %153 = "firrtl.node"(%152) {annotations = [], name = "wMask_30", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %154 = "firrtl.bits"(%12) {hi = 3 : i32, lo = 3 : i32} : (!firrtl.uint<4>) -> !firrtl.uint<1>
      %155 = "firrtl.node"(%154) {annotations = [], name = "_wMask_T_31", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %156 = "firrtl.and"(%29, %155) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %157 = "firrtl.node"(%156) {annotations = [], name = "wMask_31", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %158 = "firrtl.bits"(%11) {hi = 63 : i32, lo = 0 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %159 = "firrtl.node"(%158) {annotations = [], name = "wWords_0", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %160 = "firrtl.shr"(%10) {amount = 3 : i32} : (!firrtl.uint<12>) -> !firrtl.uint<9>
      %161 = "firrtl.node"(%160) {annotations = [], name = "addr", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<9>) -> !firrtl.uint<9>
      %162 = "chirrtl.seqmem"() {annotations = [], name = "rockettile_dcache_data_arrays_0", nameKind = #firrtl<name_kind interesting_name>, ruw = 0 : i32} : () -> !chirrtl.cmemory<vector<uint<8>, 32>, 512>
      %163:2 = "chirrtl.memoryport"(%162) {annotations = [], direction = 1 : i32, name = "rdata_data"} : (!chirrtl.cmemory<vector<uint<8>, 32>, 512>) -> (!firrtl.vector<uint<8>, 32>, !chirrtl.cmemoryport)
      %164 = "firrtl.subindex"(%163#0) {index = 30 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %165 = "firrtl.subindex"(%163#0) {index = 31 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %166 = "firrtl.subindex"(%163#0) {index = 28 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %167 = "firrtl.subindex"(%163#0) {index = 29 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %168 = "firrtl.subindex"(%163#0) {index = 26 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %169 = "firrtl.subindex"(%163#0) {index = 27 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %170 = "firrtl.subindex"(%163#0) {index = 24 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %171 = "firrtl.subindex"(%163#0) {index = 25 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %172 = "firrtl.subindex"(%163#0) {index = 22 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %173 = "firrtl.subindex"(%163#0) {index = 23 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %174 = "firrtl.subindex"(%163#0) {index = 20 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %175 = "firrtl.subindex"(%163#0) {index = 21 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %176 = "firrtl.subindex"(%163#0) {index = 18 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %177 = "firrtl.subindex"(%163#0) {index = 19 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %178 = "firrtl.subindex"(%163#0) {index = 16 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %179 = "firrtl.subindex"(%163#0) {index = 17 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %180 = "firrtl.subindex"(%163#0) {index = 14 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %181 = "firrtl.subindex"(%163#0) {index = 15 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %182 = "firrtl.subindex"(%163#0) {index = 12 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %183 = "firrtl.subindex"(%163#0) {index = 13 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %184 = "firrtl.subindex"(%163#0) {index = 10 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %185 = "firrtl.subindex"(%163#0) {index = 11 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %186 = "firrtl.subindex"(%163#0) {index = 8 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %187 = "firrtl.subindex"(%163#0) {index = 9 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %188 = "firrtl.subindex"(%163#0) {index = 6 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %189 = "firrtl.subindex"(%163#0) {index = 7 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %190 = "firrtl.subindex"(%163#0) {index = 4 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %191 = "firrtl.subindex"(%163#0) {index = 5 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %192 = "firrtl.subindex"(%163#0) {index = 2 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %193 = "firrtl.subindex"(%163#0) {index = 3 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %194 = "firrtl.subindex"(%163#0) {index = 0 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %195 = "firrtl.subindex"(%163#0) {index = 1 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %196:2 = "chirrtl.memoryport"(%162) {annotations = [], direction = 2 : i32, name = "rdata_MPORT"} : (!chirrtl.cmemory<vector<uint<8>, 32>, 512>) -> (!firrtl.vector<uint<8>, 32>, !chirrtl.cmemoryport)
      %197 = "firrtl.subindex"(%196#0) {index = 31 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %198 = "firrtl.subindex"(%196#0) {index = 30 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %199 = "firrtl.subindex"(%196#0) {index = 29 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %200 = "firrtl.subindex"(%196#0) {index = 28 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %201 = "firrtl.subindex"(%196#0) {index = 27 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %202 = "firrtl.subindex"(%196#0) {index = 26 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %203 = "firrtl.subindex"(%196#0) {index = 25 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %204 = "firrtl.subindex"(%196#0) {index = 24 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %205 = "firrtl.subindex"(%196#0) {index = 23 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %206 = "firrtl.subindex"(%196#0) {index = 22 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %207 = "firrtl.subindex"(%196#0) {index = 21 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %208 = "firrtl.subindex"(%196#0) {index = 20 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %209 = "firrtl.subindex"(%196#0) {index = 19 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %210 = "firrtl.subindex"(%196#0) {index = 18 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %211 = "firrtl.subindex"(%196#0) {index = 17 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %212 = "firrtl.subindex"(%196#0) {index = 16 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %213 = "firrtl.subindex"(%196#0) {index = 15 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %214 = "firrtl.subindex"(%196#0) {index = 14 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %215 = "firrtl.subindex"(%196#0) {index = 13 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %216 = "firrtl.subindex"(%196#0) {index = 12 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %217 = "firrtl.subindex"(%196#0) {index = 11 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %218 = "firrtl.subindex"(%196#0) {index = 10 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %219 = "firrtl.subindex"(%196#0) {index = 9 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %220 = "firrtl.subindex"(%196#0) {index = 8 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %221 = "firrtl.subindex"(%196#0) {index = 7 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %222 = "firrtl.subindex"(%196#0) {index = 6 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %223 = "firrtl.subindex"(%196#0) {index = 5 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %224 = "firrtl.subindex"(%196#0) {index = 4 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %225 = "firrtl.subindex"(%196#0) {index = 3 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %226 = "firrtl.subindex"(%196#0) {index = 2 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %227 = "firrtl.subindex"(%196#0) {index = 1 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %228 = "firrtl.subindex"(%196#0) {index = 0 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
      %229 = "firrtl.bits"(%9) {hi = 0 : i32, lo = 0 : i32} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %230 = "firrtl.node"(%229) {annotations = [], name = "_rdata_valid_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %231 = "firrtl.constant"() {value = 1 : ui1} : () -> !firrtl.const.uint<1>
      %232 = "firrtl.or"(%231, %230) : (!firrtl.const.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %233 = "firrtl.node"(%232) {annotations = [], name = "_rdata_valid_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %234 = "firrtl.and"(%6, %233) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %235 = "firrtl.node"(%234) {annotations = [], name = "rdata_valid", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %236 = "firrtl.and"(%235, %8) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %237 = "firrtl.node"(%236) {annotations = [], name = "_rdata_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      "firrtl.when"(%237) ({
        %301 = "firrtl.bits"(%159) {hi = 7 : i32, lo = 0 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %302 = "firrtl.node"(%301) {annotations = [], name = "rdata_wData_0", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %303 = "firrtl.bits"(%159) {hi = 15 : i32, lo = 8 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %304 = "firrtl.node"(%303) {annotations = [], name = "rdata_wData_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %305 = "firrtl.bits"(%159) {hi = 23 : i32, lo = 16 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %306 = "firrtl.node"(%305) {annotations = [], name = "rdata_wData_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %307 = "firrtl.bits"(%159) {hi = 31 : i32, lo = 24 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %308 = "firrtl.node"(%307) {annotations = [], name = "rdata_wData_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %309 = "firrtl.bits"(%159) {hi = 39 : i32, lo = 32 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %310 = "firrtl.node"(%309) {annotations = [], name = "rdata_wData_4", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %311 = "firrtl.bits"(%159) {hi = 47 : i32, lo = 40 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %312 = "firrtl.node"(%311) {annotations = [], name = "rdata_wData_5", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %313 = "firrtl.bits"(%159) {hi = 55 : i32, lo = 48 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %314 = "firrtl.node"(%313) {annotations = [], name = "rdata_wData_6", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %315 = "firrtl.bits"(%159) {hi = 63 : i32, lo = 56 : i32} : (!firrtl.uint<64>) -> !firrtl.uint<8>
        %316 = "firrtl.node"(%315) {annotations = [], name = "rdata_wData_7", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<8>) -> !firrtl.uint<8>
        %317 = "firrtl.wire"() {annotations = [], name = "_rdata_WIRE", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.vector<uint<8>, 32>
        %318 = "firrtl.subindex"(%317) {index = 31 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %319 = "firrtl.subindex"(%317) {index = 30 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %320 = "firrtl.subindex"(%317) {index = 29 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %321 = "firrtl.subindex"(%317) {index = 28 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %322 = "firrtl.subindex"(%317) {index = 27 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %323 = "firrtl.subindex"(%317) {index = 26 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %324 = "firrtl.subindex"(%317) {index = 25 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %325 = "firrtl.subindex"(%317) {index = 24 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %326 = "firrtl.subindex"(%317) {index = 23 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %327 = "firrtl.subindex"(%317) {index = 22 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %328 = "firrtl.subindex"(%317) {index = 21 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %329 = "firrtl.subindex"(%317) {index = 20 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %330 = "firrtl.subindex"(%317) {index = 19 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %331 = "firrtl.subindex"(%317) {index = 18 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %332 = "firrtl.subindex"(%317) {index = 17 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %333 = "firrtl.subindex"(%317) {index = 16 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %334 = "firrtl.subindex"(%317) {index = 15 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %335 = "firrtl.subindex"(%317) {index = 14 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %336 = "firrtl.subindex"(%317) {index = 13 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %337 = "firrtl.subindex"(%317) {index = 12 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %338 = "firrtl.subindex"(%317) {index = 11 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %339 = "firrtl.subindex"(%317) {index = 10 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %340 = "firrtl.subindex"(%317) {index = 9 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %341 = "firrtl.subindex"(%317) {index = 8 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %342 = "firrtl.subindex"(%317) {index = 7 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %343 = "firrtl.subindex"(%317) {index = 6 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %344 = "firrtl.subindex"(%317) {index = 5 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %345 = "firrtl.subindex"(%317) {index = 4 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %346 = "firrtl.subindex"(%317) {index = 3 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %347 = "firrtl.subindex"(%317) {index = 2 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %348 = "firrtl.subindex"(%317) {index = 1 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        %349 = "firrtl.subindex"(%317) {index = 0 : i32} : (!firrtl.vector<uint<8>, 32>) -> !firrtl.uint<8>
        "firrtl.strictconnect"(%349, %302) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%348, %304) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%347, %306) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%346, %308) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%345, %310) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%344, %312) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%343, %314) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%342, %316) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%341, %302) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%340, %304) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%339, %306) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%338, %308) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%337, %310) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%336, %312) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%335, %314) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%334, %316) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%333, %302) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%332, %304) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%331, %306) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%330, %308) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%329, %310) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%328, %312) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%327, %314) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%326, %316) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%325, %302) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%324, %304) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%323, %306) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%322, %308) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%321, %310) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%320, %312) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%319, %314) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "firrtl.strictconnect"(%318, %316) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        "chirrtl.memoryport.access"(%196#1, %161, %arg0) : (!chirrtl.cmemoryport, !firrtl.uint<9>, !firrtl.clock) -> ()
        "firrtl.when"(%33) ({
          "firrtl.strictconnect"(%228, %349) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%37) ({
          "firrtl.strictconnect"(%227, %348) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%41) ({
          "firrtl.strictconnect"(%226, %347) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%45) ({
          "firrtl.strictconnect"(%225, %346) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%49) ({
          "firrtl.strictconnect"(%224, %345) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%53) ({
          "firrtl.strictconnect"(%223, %344) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%57) ({
          "firrtl.strictconnect"(%222, %343) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%61) ({
          "firrtl.strictconnect"(%221, %342) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%65) ({
          "firrtl.strictconnect"(%220, %341) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%69) ({
          "firrtl.strictconnect"(%219, %340) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%73) ({
          "firrtl.strictconnect"(%218, %339) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%77) ({
          "firrtl.strictconnect"(%217, %338) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%81) ({
          "firrtl.strictconnect"(%216, %337) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%85) ({
          "firrtl.strictconnect"(%215, %336) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%89) ({
          "firrtl.strictconnect"(%214, %335) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%93) ({
          "firrtl.strictconnect"(%213, %334) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%97) ({
          "firrtl.strictconnect"(%212, %333) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%101) ({
          "firrtl.strictconnect"(%211, %332) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%105) ({
          "firrtl.strictconnect"(%210, %331) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%109) ({
          "firrtl.strictconnect"(%209, %330) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%113) ({
          "firrtl.strictconnect"(%208, %329) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%117) ({
          "firrtl.strictconnect"(%207, %328) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%121) ({
          "firrtl.strictconnect"(%206, %327) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%125) ({
          "firrtl.strictconnect"(%205, %326) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%129) ({
          "firrtl.strictconnect"(%204, %325) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%133) ({
          "firrtl.strictconnect"(%203, %324) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%137) ({
          "firrtl.strictconnect"(%202, %323) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%141) ({
          "firrtl.strictconnect"(%201, %322) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%145) ({
          "firrtl.strictconnect"(%200, %321) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%149) ({
          "firrtl.strictconnect"(%199, %320) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%153) ({
          "firrtl.strictconnect"(%198, %319) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
        "firrtl.when"(%157) ({
          "firrtl.strictconnect"(%197, %318) : (!firrtl.uint<8>, !firrtl.uint<8>) -> ()
        }, {
        }) : (!firrtl.uint<1>) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      %238 = "firrtl.constant"() {value = 0 : ui1} : () -> !firrtl.const.uint<1>
      %239 = "firrtl.eq"(%8, %238) : (!firrtl.uint<1>, !firrtl.const.uint<1>) -> !firrtl.uint<1>
      %240 = "firrtl.node"(%239) {annotations = [], name = "_rdata_data_T", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %241 = "firrtl.and"(%235, %240) : (!firrtl.uint<1>, !firrtl.uint<1>) -> !firrtl.uint<1>
      %242 = "firrtl.node"(%241) {annotations = [], name = "_rdata_data_T_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<1>) -> !firrtl.uint<1>
      %243 = "firrtl.wire"() {annotations = [], name = "_rdata_data_WIRE", nameKind = #firrtl<name_kind interesting_name>} : () -> !firrtl.uint<9>
      %244 = "firrtl.invalidvalue"() : () -> !firrtl.uint<9>
      "firrtl.strictconnect"(%243, %244) : (!firrtl.uint<9>, !firrtl.uint<9>) -> ()
      "firrtl.when"(%242) ({
        "firrtl.strictconnect"(%243, %161) : (!firrtl.uint<9>, !firrtl.uint<9>) -> ()
        "chirrtl.memoryport.access"(%163#1, %243, %arg0) : (!chirrtl.cmemoryport, !firrtl.uint<9>, !firrtl.clock) -> ()
      }, {
      }) : (!firrtl.uint<1>) -> ()
      %245 = "firrtl.cat"(%195, %194) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %246 = "firrtl.node"(%245) {annotations = [], name = "rdata_lo_lo", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %247 = "firrtl.cat"(%193, %192) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %248 = "firrtl.node"(%247) {annotations = [], name = "rdata_lo_hi", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %249 = "firrtl.cat"(%248, %246) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %250 = "firrtl.node"(%249) {annotations = [], name = "rdata_lo", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %251 = "firrtl.cat"(%191, %190) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %252 = "firrtl.node"(%251) {annotations = [], name = "rdata_hi_lo", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %253 = "firrtl.cat"(%189, %188) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %254 = "firrtl.node"(%253) {annotations = [], name = "rdata_hi_hi", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %255 = "firrtl.cat"(%254, %252) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %256 = "firrtl.node"(%255) {annotations = [], name = "rdata_hi", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %257 = "firrtl.cat"(%256, %250) : (!firrtl.uint<32>, !firrtl.uint<32>) -> !firrtl.uint<64>
      %258 = "firrtl.node"(%257) {annotations = [], name = "rdata_0_0", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %259 = "firrtl.cat"(%187, %186) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %260 = "firrtl.node"(%259) {annotations = [], name = "rdata_lo_lo_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %261 = "firrtl.cat"(%185, %184) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %262 = "firrtl.node"(%261) {annotations = [], name = "rdata_lo_hi_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %263 = "firrtl.cat"(%262, %260) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %264 = "firrtl.node"(%263) {annotations = [], name = "rdata_lo_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %265 = "firrtl.cat"(%183, %182) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %266 = "firrtl.node"(%265) {annotations = [], name = "rdata_hi_lo_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %267 = "firrtl.cat"(%181, %180) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %268 = "firrtl.node"(%267) {annotations = [], name = "rdata_hi_hi_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %269 = "firrtl.cat"(%268, %266) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %270 = "firrtl.node"(%269) {annotations = [], name = "rdata_hi_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %271 = "firrtl.cat"(%270, %264) : (!firrtl.uint<32>, !firrtl.uint<32>) -> !firrtl.uint<64>
      %272 = "firrtl.node"(%271) {annotations = [], name = "rdata_0_1", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %273 = "firrtl.cat"(%179, %178) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %274 = "firrtl.node"(%273) {annotations = [], name = "rdata_lo_lo_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %275 = "firrtl.cat"(%177, %176) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %276 = "firrtl.node"(%275) {annotations = [], name = "rdata_lo_hi_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %277 = "firrtl.cat"(%276, %274) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %278 = "firrtl.node"(%277) {annotations = [], name = "rdata_lo_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %279 = "firrtl.cat"(%175, %174) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %280 = "firrtl.node"(%279) {annotations = [], name = "rdata_hi_lo_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %281 = "firrtl.cat"(%173, %172) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %282 = "firrtl.node"(%281) {annotations = [], name = "rdata_hi_hi_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %283 = "firrtl.cat"(%282, %280) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %284 = "firrtl.node"(%283) {annotations = [], name = "rdata_hi_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %285 = "firrtl.cat"(%284, %278) : (!firrtl.uint<32>, !firrtl.uint<32>) -> !firrtl.uint<64>
      %286 = "firrtl.node"(%285) {annotations = [], name = "rdata_0_2", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      %287 = "firrtl.cat"(%171, %170) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %288 = "firrtl.node"(%287) {annotations = [], name = "rdata_lo_lo_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %289 = "firrtl.cat"(%169, %168) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %290 = "firrtl.node"(%289) {annotations = [], name = "rdata_lo_hi_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %291 = "firrtl.cat"(%290, %288) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %292 = "firrtl.node"(%291) {annotations = [], name = "rdata_lo_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %293 = "firrtl.cat"(%167, %166) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %294 = "firrtl.node"(%293) {annotations = [], name = "rdata_hi_lo_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %295 = "firrtl.cat"(%165, %164) : (!firrtl.uint<8>, !firrtl.uint<8>) -> !firrtl.uint<16>
      %296 = "firrtl.node"(%295) {annotations = [], name = "rdata_hi_hi_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<16>) -> !firrtl.uint<16>
      %297 = "firrtl.cat"(%296, %294) : (!firrtl.uint<16>, !firrtl.uint<16>) -> !firrtl.uint<32>
      %298 = "firrtl.node"(%297) {annotations = [], name = "rdata_hi_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<32>) -> !firrtl.uint<32>
      %299 = "firrtl.cat"(%298, %292) : (!firrtl.uint<32>, !firrtl.uint<32>) -> !firrtl.uint<64>
      %300 = "firrtl.node"(%299) {annotations = [], name = "rdata_0_3", nameKind = #firrtl<name_kind interesting_name>} : (!firrtl.uint<64>) -> !firrtl.uint<64>
      "firrtl.strictconnect"(%4, %258) : (!firrtl.uint<64>, !firrtl.uint<64>) -> ()
      "firrtl.strictconnect"(%3, %272) : (!firrtl.uint<64>, !firrtl.uint<64>) -> ()
      "firrtl.strictconnect"(%2, %286) : (!firrtl.uint<64>, !firrtl.uint<64>) -> ()
      "firrtl.strictconnect"(%1, %300) : (!firrtl.uint<64>, !firrtl.uint<64>) -> ()
    }) {annotations = [], convention = #firrtl<convention internal>, parameters = [], portAnnotations = [], portDirections = -4 : i3, portLocations = [#loc, #loc1, #loc2], portNames = ["clock", "reset", "io"], portSyms = [], portTypes = [!firrtl.clock, !firrtl.reset, !firrtl.bundle<req flip: bundle<valid: uint<1>, bits: bundle<addr: uint<12>, write: uint<1>, wdata: uint<64>, wordMask: uint<1>, eccMask: uint<8>, way_en: uint<4>>>, resp: vector<uint<64>, 4>>], sym_name = "DCacheDataArray", sym_visibility = "private"} : () -> ()
  }) {annotations = [], name = "TestHarness"} : () -> ()
}) : () -> ()

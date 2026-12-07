FIRRTL version 1.1.0
circuit IntXbarSample :
  module IntXbar :
    input clock : Clock
    input reset : Reset
    output auto : { flip int_in : UInt<1>[2], int_out : UInt<1>[2]}

    clock is invalid
    reset is invalid
    auto is invalid
    wire bundleIn_0 : UInt<1>[2] @[Nodes.scala 1215:84]
    bundleIn_0 is invalid @[Nodes.scala 1215:84]
    wire x1 : UInt<1>[2] @[Nodes.scala 1212:84]
    x1 is invalid @[Nodes.scala 1212:84]
    auto.int_out <- x1 @[LazyModule.scala 368:12]
    bundleIn_0 <- auto.int_in @[LazyModule.scala 366:16]
    x1[0] <= bundleIn_0[0] @[Xbar.scala 24:44]
    x1[1] <= bundleIn_0[1] @[Xbar.scala 24:44]


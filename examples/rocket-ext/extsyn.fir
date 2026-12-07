FIRRTL version 1.1.0
circuit E :
  extmodule EICG_wrapper :
    input in : Clock
    input test_en : UInt<1>
    input en : UInt<1>
    output out : Clock

  extmodule plusarg_reader :
    output out : UInt<32>
    parameter FORMAT = "tilelink_timeout=%d"
    parameter WIDTH = 32
    parameter DEFAULT = 0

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

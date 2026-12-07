module plusarg_max_core_cycles(output wire [31:0] out);
  reg [31:0] v;
  initial begin
    if (!$value$plusargs("max_core_cycles=%d", v))
      v = 32'd0;
  end
  assign out = v;
endmodule

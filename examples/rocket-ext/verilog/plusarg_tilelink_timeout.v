module plusarg_tilelink_timeout(output wire [31:0] out);
  reg [31:0] v;
  initial begin
    if (!$value$plusargs("tilelink_timeout=%d", v))
      v = 32'd0;
  end
  assign out = v;
endmodule

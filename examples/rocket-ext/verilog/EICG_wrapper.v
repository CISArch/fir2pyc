module EICG_wrapper(
  input wire in,
  input wire test_en,
  input wire en,
  output wire out
);
  assign out = in & (en | test_en);
endmodule

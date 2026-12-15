module SimDTM(
  input wire clk,
  input wire reset,
  input wire debug_req_ready,
  input wire debug_resp_valid,
  input wire [31:0] debug_resp_bits_data,
  input wire [1:0] debug_resp_bits_resp,
  output wire debug_req_valid,
  output wire [6:0] debug_req_bits_addr,
  output wire [31:0] debug_req_bits_data,
  output wire [1:0] debug_req_bits_op,
  output wire debug_resp_ready,
  output wire [31:0] exit
);
  assign debug_req_valid = 1'b0;
  assign debug_req_bits_addr = 7'd0;
  assign debug_req_bits_data = 32'd0;
  assign debug_req_bits_op = 2'd0;
  assign debug_resp_ready = 1'b1;
  assign exit = 32'd0;
endmodule

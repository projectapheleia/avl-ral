module example_hdl();


    logic clk, rst_n;

    logic         READY;
    logic [3:0]   ERROR_CODE;
    logic         INT_PEND;

    logic         EN;
    logic [7:0]   PARAM0;
    logic [15:0]  PARAM1;

    logic        valid;
    logic [31:0] addr;
    logic        r_not_w;
    logic [31:0] rdata;
    logic [31:0] wdata;


    always @(posedge clk or negedge rst_n) begin

        if (!rst_n) begin
            READY <= '0;
            ERROR_CODE <= '0;
            INT_PEND <= '0;

            EN <= '0;
            PARAM0 <= '0;
            PARAM1 <= '0;
        end
        else begin

            if (valid) begin
                case(addr)
                    32'h00000000: begin
                        if (r_not_w) begin
                            rdata[0:0] <= READY;
                            rdata[7:4] <= ERROR_CODE;
                            rdata[31:31] <= INT_PEND;
                        end
                        else begin
                            READY <= wdata[0:0];
                            ERROR_CODE <= wdata[4:1];
                            INT_PEND <= wdata[31:31];
                        end
                    end
                    32'h00000004: begin
                        if (r_not_w) begin
                            rdata[0:0] <= EN;
                            rdata[15:8] <= PARAM0;
                            rdata[31:16] <= PARAM1;
                        end
                        else begin
                            EN <= wdata[0:0];
                            PARAM0 <= wdata[15:8];
                            PARAM1 <= wdata[31:16];
                        end
                    end
                    default: begin
                        rdata <= '0;
                    end
                endcase
            end
            else begin
                rdata <= '0;
            end
        end
    end
endmodule : example_hdl

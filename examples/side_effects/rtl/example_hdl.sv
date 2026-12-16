module example_hdl();


    logic clk, rst_n;

    logic         EN;
    logic [2:0]   MODE;

    logic         DONE;
    logic         ERR;

    logic [7:0]   COUNT;
    logic [7:0]   LIMIT;
    logic [3:0]   STEP;

    logic        valid;
    logic [31:0] addr;
    logic        r_not_w;
    logic [31:0] rdata;
    logic [31:0] wdata;


    always @(posedge clk or negedge rst_n) begin

        if (!rst_n) begin
            EN <= '0;
            MODE <= '0;

            DONE <= '0;
            ERR <= '0;

            COUNT <= '0;
            LIMIT <= '0;
            STEP <= '0;

            rdata <= '0;
        end
        else begin

            rdata <= '0;

            if (valid) begin
                case(addr)
                    32'h00000000: begin
                        if (r_not_w) begin
                            rdata[0:0] <= EN;
                            rdata[3:1] <= MODE;
                        end
                        else begin
                            EN <= wdata[0:0];
                            MODE <= wdata[3:1];
                        end
                    end
                    32'h00000004: begin
                        if (r_not_w) begin
                            rdata[0:0] <= DONE;
                            rdata[1:1] <= ERR;
                        end
                        else begin
                            // A write of 1 clears the bit, a write of 0 leaves it
                            DONE <= DONE & ~wdata[0:0];
                            ERR <= ERR & ~wdata[1:1];
                        end
                    end
                    32'h00000008: begin
                        if (r_not_w) begin
                            rdata[7:0] <= COUNT;
                            rdata[15:8] <= LIMIT;
                            rdata[19:16] <= STEP;

                            // A read clears the count
                            COUNT <= '0;
                        end
                        else begin
                            LIMIT <= wdata[15:8];
                            STEP <= wdata[19:16];
                        end
                    end
                    default: begin
                    end
                endcase
            end
        end
    end
endmodule : example_hdl

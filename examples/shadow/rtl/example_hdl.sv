module example_hdl();


    logic clk, rst_n;

    logic         EN;
    logic [2:0]   MODE;
    logic [7:0]   GAIN;

    logic         START;
    logic [2:0]   SPEED;

    logic [7:0]   COUNT;
    logic [7:0]   LIMIT;

    logic         DONE;
    logic         OVERFLOW;

    logic [15:0]  TRIM0;
    logic [15:0]  TRIM1;

    logic        valid;
    logic [31:0] addr;
    logic        r_not_w;
    logic [31:0] rdata;
    logic [31:0] wdata;


    always @(posedge clk or negedge rst_n) begin

        if (!rst_n) begin
            EN <= '0;
            MODE <= '0;
            GAIN <= 8'h80;

            START <= '0;
            SPEED <= '0;

            COUNT <= '0;
            LIMIT <= '0;

            DONE <= '0;
            OVERFLOW <= '0;

            TRIM0 <= '0;
            TRIM1 <= '0;

            rdata <= '0;
        end
        else begin

            rdata <= '0;

            // The command runs in a cycle: hardware clears START, counts it and raises DONE
            if (START) begin
                START <= '0;
                COUNT <= COUNT + 8'd1;
                DONE <= '1;
            end

            if (valid) begin
                case(addr)
                    32'h00000000: begin
                        if (r_not_w) begin
                            rdata[0:0] <= EN;
                            rdata[3:1] <= MODE;
                            rdata[15:8] <= GAIN;
                        end
                        else begin
                            EN <= wdata[0:0];
                            MODE <= wdata[3:1];
                            GAIN <= wdata[15:8];
                        end
                    end
                    32'h00000004: begin
                        if (r_not_w) begin
                            rdata[0:0] <= START;
                            rdata[3:1] <= SPEED;
                        end
                        else begin
                            START <= wdata[0:0];
                            SPEED <= wdata[3:1];
                        end
                    end
                    32'h00000008: begin
                        if (r_not_w) begin
                            rdata[7:0] <= COUNT;
                            rdata[15:8] <= LIMIT;
                        end
                        else begin
                            COUNT <= wdata[7:0];
                            LIMIT <= wdata[15:8];
                        end
                    end
                    32'h0000000c: begin
                        if (r_not_w) begin
                            rdata[0:0] <= DONE;
                            rdata[1:1] <= OVERFLOW;
                        end
                        else begin
                            // A write of 1 clears the bit, a write of 0 leaves it
                            DONE <= DONE & ~wdata[0:0];
                            OVERFLOW <= OVERFLOW & ~wdata[1:1];
                        end
                    end
                    32'h00000100: begin
                        if (r_not_w) begin
                            rdata[15:0] <= TRIM0;
                        end
                        else begin
                            TRIM0 <= wdata[15:0];
                        end
                    end
                    32'h00000104: begin
                        if (r_not_w) begin
                            rdata[15:0] <= TRIM1;
                        end
                        else begin
                            TRIM1 <= wdata[15:0];
                        end
                    end
                    default: begin
                    end
                endcase
            end
        end
    end
endmodule : example_hdl

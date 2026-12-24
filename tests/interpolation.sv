// Exhaustive positions, including wrap at x/y=0, using an independent
// four-weight sum and a nonuniform full-range 6-bit field.
module interpolation;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  function automatic int cell_value(input int x,input int y);
    cell_value=(x*19+y*23+x*y*7+11)%64;
  endfunction
  int gx,gy,ix,iy,fx,fy,expected;
  initial begin
    wait(!dut.reset && dut.state==1); @(negedge clk);
    dut.running=0; dut.idx=0; dut.bank=0;
    for(int y=0;y<16;y++)
      for(int x=0;x<16;x++)
        dut.field_map[y*16+x]=6'(cell_value(x,y));
    for(int y=0;y<256;y++) begin
      for(int x=0;x<256;x++) begin
        gx=(x+248)%256; gy=(y+248)%256;
        ix=gx/16; iy=gy/16; fx=gx%16; fy=gy%16;
        expected=(cell_value(ix,iy)*(16-fx)*(16-fy)
                 +cell_value((ix+1)%16,iy)*fx*(16-fy)
                 +cell_value(ix,(iy+1)%16)*(16-fx)*fy
                 +cell_value((ix+1)%16,(iy+1)%16)*fx*fy)/256;
        dut.x[0]=8'(x);dut.y[0]=8'(y);dut.phase=0;dut.state=12;
        repeat(12) @(negedge clk);
        if(dut.state!=7 || int'(dut.sample_value)!=expected)
          $fatal(1,"sample mismatch x=%0d y=%0d expected=%0d got=%0d",x,y,expected,dut.sample_value);
        dut.state=1;
      end
    end
    $display("INTERPOLATION PASS: 65536 positions"); $finish;
  end
  initial begin #2000000; $fatal(1,"timeout"); end
endmodule

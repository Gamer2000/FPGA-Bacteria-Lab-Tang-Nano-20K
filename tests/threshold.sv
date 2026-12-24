// Exercise a mutation absent from the default trajectory.
module threshold_test;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  initial begin
    repeat(33100) @(negedge clk);
    dut.running=1;
    dut.food=0;
    dut.energy[0]=201;
    wait(dut.state==4); @(negedge clk);
    dut.rng=32'h00003000;
    wait(dut.step==1); @(negedge clk);
    if(dut.genes[0]!=0 || dut.genes[16]!=4 || dut.mutation[16]!=3) $fatal(1,"threshold mutation");
    dut.energy[0]=185; dut.energy[16]=185;
    wait(dut.step==2); @(negedge clk);
    if(dut.energy[0]!=184 || dut.energy[16]!=92 || dut.energy[17]!=92 ||
       dut.ancestor[17]!=16 || dut.births!=2) $fatal(1,"threshold effect");
    $display("THRESHOLD TEST PASS"); $finish;
  end
  initial begin #200000; $fatal(1,"timeout"); end
endmodule

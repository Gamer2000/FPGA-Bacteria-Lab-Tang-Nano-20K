// Artificial boundary cases, only for simulation.
module capacity;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  initial begin
    repeat(33100) @(negedge clk);
    dut.running=1;
    if(dut.state!=1) $fatal(1,"not ready");
    dut.alive='1; dut.food=0;
    for(integer i=0;i<64;i++) dut.energy[i]=8'd100;
    dut.energy[0]=201;
    wait(dut.step==1); @(negedge clk);
    if(dut.births!=0 || dut.energy[0]!=200 || !(&dut.alive)) $fatal(1,"full");
    dut.alive[63]=0; dut.energy[63]=0;
    dut.energy[0]=202; dut.energy[1]=202; dut.generation[0]=2;
    wait(dut.step==2); @(negedge clk);
    if(dut.births!=1 || !(&dut.alive) || dut.energy[0]!=101 || dut.energy[63]!=100 ||
       dut.energy[1]!=201 || dut.generation[63]!=3 || dut.max_gen!=3 ||
       dut.x[63]!=(dut.x[0]+8'd1) || dut.y[63]!=dut.y[0]) $fatal(1,"last slot");
    dut.energy[0]=1; dut.energy[1]=201;
    wait(dut.step==3); @(negedge clk);
    if(dut.births!=2 || dut.energy[0]!=100 || dut.energy[1]!=100 || dut.generation[0]!=1 ||
       dut.max_gen!=3 || !(&dut.alive)) $fatal(1,"reuse");
    $display("CAPACITY TEST PASS");
    $finish;
  end
  initial begin #200000; $fatal(1,"timeout"); end
endmodule

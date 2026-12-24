module trajectory;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  integer out;
  initial begin
    out=$fopen("trajectory.txt","w");
    wait(dut.state==1); @(negedge clk); dut.running=1;
    for(integer k=0;k<=543;k++) begin
      wait(dut.step==k && dut.state==1); @(negedge clk);
      if(!tx) $fatal(1,"unsolicited TX");
      $fdisplay(out,"%0d %0d %0d",k,dut.births,dut.max_gen);
      for(integer i=0;i<64;i++)
        $fdisplay(out,"%0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
          dut.x[i],dut.y[i],dut.energy[i],dut.alive[i],dut.generation[i],
          dut.sensed[i],dut.heading[i],dut.genes[i],dut.mutation[i],dut.ancestor[i],dut.fx[i],dut.fy[i],dut.food[i]);
    end
    $fclose(out); $finish;
  end
  initial begin #6000000; $fatal(1,"timeout"); end
endmodule

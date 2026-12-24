module rules_modes;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  task prepare(input logic [7:0] flags,input logic [63:0] mask,input logic [31:0] rules);
    dut.running=0;
    dut.config_live[87:80]=flags;
    dut.rules_live=rules;
    dut.alive=mask; dut.active_start=0; dut.food=0; dut.remains=0;
    dut.step=0; dut.timer=0; dut.births=0; dut.killed=0; dut.poisoned=0;
    dut.poison_countdown=rules[7:0]-8'd1;
    for(integer i=0;i<64;i++) begin
      dut.x[i]=100; dut.y[i]=100; dut.energy[i]=mask[i]?8'd100:8'd0;
      dut.genes[i]=0; dut.heading[i]=0; dut.sensed[i]=0;
      dut.lineage[i]=6'(i);
    end
  endtask
  task advance;
    automatic logic [31:0] target_step=dut.step+1;
    dut.running=1;
    wait(dut.step==target_step && dut.state==1); @(negedge clk);
    dut.running=0;
  endtask
  initial begin
    wait(dut.state==1); @(negedge clk);
    prepare(8,3,32'h0100040a); dut.genes[0]=4; dut.genes[1]=4;
    advance(); if(dut.alive!=3 || dut.killed!=0) $fatal(1,"predator immunity");
    prepare(8,3,32'h0100040a); dut.genes[0]=4;
    advance(); if(dut.alive!=1 || dut.killed!=1) $fatal(1,"ordinary prey");
    prepare(8,3,32'h0200040a); dut.genes[0]=4; dut.energy[0]=120;
    advance(); if(dut.alive!=1 || dut.energy[0]!=167 || dut.killed!=1) $fatal(1,"stronger");
    prepare(8,3,32'h0200040a); dut.genes[0]=4; dut.energy[0]=90;
    advance(); if(dut.alive!=3 || dut.killed!=0) $fatal(1,"weaker");
    prepare(8,3,32'h0200040a); dut.genes[0]=4; dut.energy[0]=101;
    advance(); if(dut.alive!=3 || dut.killed!=0) $fatal(1,"tie");
    prepare(8,3,32'h0300040a); dut.genes[0]=4; dut.lineage[1]=0;
    advance(); if(dut.alive!=3 || dut.killed!=0) $fatal(1,"same founder");
    prepare(8,3,32'h0300040a); dut.genes[0]=4;
    advance(); if(dut.alive!=1 || dut.killed!=1) $fatal(1,"different founder");
    prepare(2,3,32'h0000040a); dut.food[60]=1; dut.fx[60]=100; dut.fy[60]=100;
    advance(); if(dut.alive!=2 || dut.food!=0 || dut.poisoned!=1) $fatal(1,"one shot");
    prepare(2,3,32'h0002040a); dut.food[60]=1; dut.fx[60]=100; dut.fy[60]=100;
    advance(); if(dut.alive!=0 || !dut.food[60] || dut.poisoned!=2) $fatal(1,"permanent");
    prepare(2,0,32'h00010202);
    advance(); if(dut.food!=0) $fatal(1,"early renewal");
    repeat(2000) @(negedge clk);
    if(dut.food!=0 || dut.step!=1) $fatal(1,"pause");
    advance(); if($countones(dut.food)!=1 || !dut.food[62]) $fatal(1,"renewal");
    advance(); if($countones(dut.food)!=1) $fatal(1,"interval");
    advance(); if($countones(dut.food)!=2 || !dut.food[63]) $fatal(1,"renewal cap");
    advance(); advance(); if($countones(dut.food)!=2) $fatal(1,"cap");
    prepare(2,0,32'h00010001); advance(); if(dut.food!=0) $fatal(1,"zero reserve");
    prepare(0,0,32'h00014001); advance(); if(dut.food!=0) $fatal(1,"disabled poison");
    prepare(2,0,32'h00014001); advance(); if(dut.food!=1) $fatal(1,"64 reserve");
    $display("RULES MODES PASS"); $finish;
  end
  initial begin #2000000; $fatal(1,"timeout"); end
endmodule

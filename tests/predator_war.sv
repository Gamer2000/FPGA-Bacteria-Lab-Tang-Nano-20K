// Directed single-step tests for the free-for-all rule.
module predator_war;
  bit clk=0;
  always #1 clk=~clk;
  wire tx;
  wire [5:0] led;
  top #(.WAIT_LAST(22'd256)) dut(clk,1'b1,1'b0,tx,led);
  task prepare(input logic [7:0] flags,input logic [63:0] mask);
    dut.running=0;
    dut.config_live[87:80]=flags;
    dut.alive=mask; dut.active_start=0; dut.food=0; dut.remains=0;
    dut.step=0; dut.timer=0; dut.births=0; dut.killed=0;
    for(integer i=0;i<64;i++) begin
      dut.x[i]=8'd100; dut.y[i]=8'd100; dut.energy[i]=mask[i]?8'd100:8'd0;
      dut.genes[i]=0; dut.heading[i]=0; dut.sensed[i]=0;
    end
  endtask
  task advance;
    dut.running=1;
    wait(dut.step==1 && dut.state==1); @(negedge clk);
    dut.running=0;
  endtask
  initial begin
    wait(dut.state==1); @(negedge clk);
    // Predator versus predator: both have identical energy and positions.
    prepare(8'd8,64'd3);
    dut.genes[0]=4; dut.genes[1]=7;
    advance();
    if(dut.alive!=1 || dut.energy[0]!=147 || dut.energy[1]!=0 || dut.killed!=1)
      $fatal(1,"predator must eat another predator");
    // Predator can still attack ordinary cells, including an earlier slot.
    prepare(8'd8,64'd3); dut.genes[1]=4;
    advance();
    if(dut.alive!=2 || dut.energy[1]!=147 || dut.killed!=1) $fatal(1,"ordinary prey");
    // Lone predator cannot target itself.
    prepare(8'd8,64'd1); dut.genes[0]=4;
    advance();
    if(dut.alive!=1 || dut.energy[0]!=99 || dut.killed!=0) $fatal(1,"self attack");
    // Without hunting enabled, two predators do not attack.
    prepare(8'd0,64'd3); dut.genes[0]=4; dut.genes[1]=4;
    advance();
    if(dut.alive!=3 || dut.killed!=0 || dut.energy[0]!=99 || dut.energy[1]!=99)
      $fatal(1,"disabled hunting");
    // No remote attacks.
    prepare(8'd8,64'd3); dut.genes[0]=4; dut.genes[1]=4; dut.x[1]=120;
    advance();
    if(dut.alive!=3 || dut.killed!=0) $fatal(1,"distant attack");
    // One prey per step; another ordinary bacterium survives.
    prepare(8'd8,64'd7); dut.genes[0]=4;
    advance();
    if(dut.alive!=5 || dut.energy[0]!=147 || dut.killed!=1) $fatal(1,"one meal");
    // World wraps at its boundaries.
    prepare(8'd8,64'd3); dut.genes[0]=4; dut.genes[1]=4;
    dut.x[0]=254; dut.x[1]=0;
    advance();
    if(dut.alive!=1 || dut.killed!=1) $fatal(1,"wrap contact");
    $display("PREDATOR WAR PASS (7 cases)"); $finish;
  end
  initial begin #200000; $fatal(1,"timeout"); end
endmodule

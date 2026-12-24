// Tang Nano 20K, 27 MHz, 115200 baud 8N1. Host Edition 1.6.7 (configurable hunting and poison).
// Experimental BRAM implementation, compatible with the 1.6.7 wire protocol.
// One request at a time. S returns one snapshot. ? P G R return !167<cmd> LF.
// R always takes priority. No background UART transmissions.
module top #(parameter [21:0] WAIT_LAST=22'd2699999)
  (input clk, input uart_rx, input key_s1, output uart_tx, output [5:0] led);

reg [15:0] power=0;
wire reset=~power[15];
always @(posedge clk) if(reset) power<=power+1'b1;
reg [24:0] heartbeat=0;
always @(posedge clk) heartbeat<=heartbeat+1'b1;


wire valid, busy;
wire [7:0] cmd;
reg start;
reg [7:0] data;
localparam [2:0] IDLE=0, WAIT_MODEL=1, COPY_FRAME=2, LOAD=3,
                 SEND=4, ACCEPT=5, FINISH=6, GAP=7;
reg [2:0] txstate;
reg [7:0] request;
reg [21:0] elapsed;
// K + 23 binary bytes encoded as hex + XOR byte in hex + LF.
// Config: layout, behavior, flags, period, crisis, limit, initial population, food, energy.
reg [151:0] config_live;
reg [31:0] rules_live;
reg [191:0] staging;
reg [5:0] digits;
reg receiving;
reg [21:0] rx_age;
wire hex_ok=(cmd>=48 && cmd<=57)||(cmd>=65 && cmd<=70);
wire [3:0] nibble=cmd<=57 ? cmd[3:0] : cmd[3:0]+4'd9;
function [7:0] parity;
 input [191:0] word;
 integer i;
 begin parity=0; for(i=0;i<24;i=i+1) parity=parity^word[i*8+:8]; end
endfunction
wire config_ok=staging[127:120]<=31 && staging[63:56]>=1 && staging[63:56]<=64 &&
               staging[55:48]<=64 && staging[47:40]!=0 &&
               staging[39:32]<=3 && staging[31:24]<=2 && staging[23:16]<=64 && staging[15:8]!=0;
wire apply_cfg=valid && receiving && digits==48 && cmd==10 && parity(staging)==0 && config_ok && txstate==IDLE;
wire restart=(valid && cmd=="R") || apply_cfg;
wire [151:0] setup_word=apply_cfg ? staging[191:40] : config_live;
wire [31:0] setup_rules=apply_cfg ? staging[39:8] : rules_live;
wire [127:0] old_config=config_live[151:24];
wire [7:0] initial_bacteria=config_live[23:16], initial_food=config_live[15:8], initial_energy=config_live[7:0];
// Reserve the last N of the same 64 resource slots for poison.
wire [7:0] hunt_mode=rules_live[31:24], poison_mode=rules_live[23:16];
wire [7:0] poison_count=rules_live[15:8], poison_period=rules_live[7:0];
wire [7:0] poison_start=8'd64-poison_count;
wire [7:0] initial_poison=opts[1] ? (initial_food>=poison_count ? poison_count : initial_food) : 8'd0;
wire [7:0] initial_regular=initial_food-initial_poison;
wire [15:0] birth_limit=16'hffff-{8'd0,initial_bacteria};
wire [7:0] opts=old_config[63:56],period=old_config[55:48];
wire [15:0] crisis=old_config[47:32];
wire [31:0] limit_step=old_config[31:0];
always @(posedge clk) begin
 if(reset) begin
   config_live<={32'h12345678,96'd0,8'd16,8'd64,8'd128}; rules_live<=32'h0000040a; receiving<=0; digits<=0; staging<=0; rx_age<=0;
 end else begin
   if(apply_cfg) begin config_live<=staging[191:40]; rules_live<=staging[39:8]; end
   if(valid) begin
     rx_age<=0;
     if(cmd=="K") begin receiving<=1; digits<=0; end
     else if(receiving && hex_ok && digits<48) begin
       staging<={staging[187:0],nibble}; digits<=digits+1'b1;
     end else receiving<=0;
   end else if(receiving) begin
     if(&rx_age) receiving<=0; else rx_age<=rx_age+1'b1;
   end
 end
end
wire take=valid && (txstate==IDLE);
wire pause_req=take && (cmd=="P");
wire run_req=take && (cmd=="G");
wire expired=(txstate!=IDLE) && (elapsed>=22'd4000000);
wire tx_reset=reset || restart || expired;
uart_sender tx(clk,tx_reset,start,data,uart_tx,busy);
uart_receiver rx(clk,reset,uart_rx,cmd,valid);

// 0.2.4 DIAG: observe both sides of the UART without a scope.
// Synchronizers for LED display and the user key. Sample the idle polarity during power-up.
reg [1:0] raw_rx=2'b11, key_sync=2'b11;
reg [18:0] key_count=0;
reg pressed=0;
reg key_idle=0;
wire button_down=key_sync[1]^key_idle;
wire key_event=(button_down && !pressed && (&key_count));
reg local_test=0;
always @(posedge clk) begin
  raw_rx<={raw_rx[0],uart_rx};
  key_sync<={key_sync[0],key_s1};
  if(reset) begin key_idle<=key_sync[1]; key_count<=0; pressed<=0; end
  else if(button_down==pressed) key_count<=0;
  else if(&key_count) begin key_count<=0; pressed<=button_down; end
  else key_count<=key_count+1'b1;
  if(reset || restart) local_test<=0;
  else if(key_event) local_test<=1;
  else if(local_test && txstate==IDLE && !valid) local_test<=0;
end
// Initial all-on test for 0.62 s. LED5 changes on each decoded R.
reg boot=1, reset_mark=0;
reg [22:0] rx_hold, valid_hold, cmd_hold, tx_hold;
wire recognized=restart || (take && (cmd=="?" || cmd=="S" || cmd=="P" || cmd=="G"));
always @(posedge clk) begin
  if(heartbeat[24]) boot<=0;
  if(reset) begin
    rx_hold<=0; valid_hold<=0; cmd_hold<=0; tx_hold<=0; reset_mark<=0;
  end else begin
    if(!raw_rx[1]) rx_hold<=23'd8100000;
    else if(rx_hold!=0) rx_hold<=rx_hold-1'b1;
    if(valid) valid_hold<=23'd8100000;
    else if(valid_hold!=0) valid_hold<=valid_hold-1'b1;
    if(recognized) cmd_hold<=23'd8100000;
    else if(cmd_hold!=0) cmd_hold<=cmd_hold-1'b1;
    if(!uart_tx) tx_hold<=23'd8100000;
    else if(tx_hold!=0) tx_hold<=tx_hold-1'b1;
    if(restart) reset_mark<=~reset_mark;
  end
end
assign led=boot ? 6'b0 : ~{reset_mark,|tx_hold,|cmd_hold,|valid_hold,|rx_hold,heartbeat[24]};

// Reserved internal request B (never taken from UART): 16 copies of !S1TEST LF.
// This bypasses both the UART receiver and the model.
reg [7:0] marker;
always @* begin
  case(pos[2:0])
    0:marker="!";
    1:marker="S";
    2:marker="1";
    3:marker="T";
    4:marker="E";
    5:marker="S";
    6:marker="T";
    default:marker=8'h0a;
  endcase
end
wire [10:0] last_byte=(request=="B") ? 11'd127 : (request=="S" ? 11'd1319 : 11'd5);

// Only a short snapshot copy can postpone a step. No dependency on host polling.
localparam [3:0] INIT=0, READY=1, MOVE=2, SEARCH_SLOT=3, CHILD=4, ADVANCE=5, SCAN=6, NEXT_CELL=7, CLEAR_MAP=8, DIFFUSE=9, INJECT=10, REFILL=11, SAMPLE=12, POISON_REFILL=13;
reg [3:0] state;
(* ram_style = "block" *) reg [15:0] uid[0:63] /* synthesis syn_ramstyle="block_ram" */;
(* ram_style = "block" *) reg [15:0] ancestor[0:63] /* synthesis syn_ramstyle="block_ram" */;
reg [15:0] uid_q, ancestor_q, generation_q;
reg [1:0] mutation_q;
reg [5:0] lineage[0:63];
reg [63:0] remains;
reg [15:0] killed,poisoned,recycled;
reg [9:0] countdown;
reg [31:0] supply;
reg [31:0] poison_supply;
reg [7:0] poison_countdown;
reg pending_poison;
wire renewable=opts[1] && poison_mode==1 && poison_count!=0;
wire poison_due=renewable && poison_countdown==0;
reg [7:0] site;
reg [2:0] phase;
reg bank;
reg [8:0] total;
(* ram_style = "block" *) reg [5:0] field_map[0:511] /* synthesis syn_ramstyle="block_ram" */;
reg field_ready;
reg [7:0] probe;
// Twelve clocks per active bacterium: four reads on the existing single field port,
// two vertical products. Interpolate between pixel centers, with toroidal wrap.
// Keep field stencil, threshold, energy and RNG rules unchanged.
reg [9:0] sample_row;
reg [13:0] sample_top;
reg [5:0] sample_value;
reg [10:0] pos;
wire [7:0] mx=pos[7:0]-8'd31; // prefetch next snapshot byte

reg [7:0] x[0:63],y[0:63],energy[0:63],fx[0:63],fy[0:63];
reg [63:0] alive,food,active_start;
reg [1:0] heading[0:63];
reg [5:0] sensed[0:63];
reg [2:0] genes[0:63];
(* ram_style = "block" *) reg [1:0] mutation[0:63] /* synthesis syn_ramstyle="block_ram" */;

wire [2:0] dna=genes[body_read];
wire [5:0] radius=dna[0] ? 6'd40 : 6'd32;
wire [7:0] threshold=dna[2] ? 8'd184 : 8'd200;
// Sample once at division, using the RNG state following MOVE.
wire [1:0] change=(rng[15:14]==0) ? rng[13:12] : 2'd0;
wire [2:0] flip=(change==1) ? 3'd1 : (change==2) ? 3'd2 : (change==3) ? 3'd4 : 3'd0;
reg [5:0] strength;
reg [1:0] turn_bits;
reg wander;
(* ram_style = "block" *) reg [15:0] generation[0:63] /* synthesis syn_ramstyle="block_ram" */;
reg [15:0] births,max_gen;
reg [5:0] free_idx;
reg [7:0] child_energy;
reg [15:0] child_gen;
reg [31:0] step,rng;
reg [21:0] timer;
reg running,ate;
reg [5:0] idx,fi;
wire [7:0] dx=x[body_read]-fx[food_read],dy=y[body_read]-fy[food_read];
wire near_food=(dx<=8 || dx>=248)&&(dy<=8 || dy>=248);
// Local scalar field. Do not pass source index, distance or bearing to steering.
wire [7:0] ax=dx[7] ? (8'd0-dx) : dx;
wire [7:0] ay=dy[7] ? (8'd0-dy) : dy;
wire [8:0] dist1={1'b0,ax}+{1'b0,ay};
wire [5:0] sample_strength=(dist1<{3'b0,radius}) ? radius-dist1[5:0] : 6'd0;

wire [1:0] turn_mask=(turn_bits==3) ? 2'd1 : turn_bits+2'd1;
wire copying=(txstate==COPY_FRAME) || (txstate==WAIT_MODEL && request=="S");

wire [7:0] bx=x[body_read]-x[fi],by=y[body_read]-y[fi];
wire contact=(bx<=3 || bx>=253)&&(by<=3 || by>=253);
wire toxic=opts[1] && {2'b0,fi}>=poison_start;
// 0: all prey, 1: non-predators, 2: strictly weaker prey, 3: other founder lines.
wire can_hunt=(hunt_mode==0) || (hunt_mode==1 && !genes[fi][2]) ||
              (hunt_mode==2 && energy[body_read]>energy[fi]) ||
              (hunt_mode==3 && lineage[body_read]!=lineage[fi]);
wire famine=crisis!=0 && step>={16'd0,crisis};
wire [9:0] interval=famine ? {period,2'b00} : {2'b0,period};
wire [7:0] source_site={fy[food_read][7:4],fx[food_read][7:4]};
wire [7:0] gx=x[body_read]-8'd8, gy=y[body_read]-8'd8;
wire [3:0] sx=gx[7:4]+((phase==1 || phase==4) ? 4'd1 : 4'd0);
wire [3:0] sy=gy[7:4]+((phase>=3) ? 4'd1 : 4'd0);
wire [4:0] wx=(phase==1 || phase==4) ? {1'b0,gx[3:0]} : 5'd16-{1'b0,gx[3:0]};
wire [4:0] wy=(phase==2) ? 5'd16-{1'b0,gy[3:0]} : {1'b0,gy[3:0]};
always @* begin
 probe=site;
 if(txstate==COPY_FRAME) probe=mx;
 else if(state==INJECT) probe=source_site;
 else if(state==SAMPLE) probe={sy,sx};
 else if(state==DIFFUSE) case(phase)
   1:probe={site[7:4],site[3:0]+4'd1};
   2:probe={site[7:4],site[3:0]-4'd1};
   3:probe=site+8'd16;
   4:probe=site-8'd16;
   default:probe=site;
 endcase
end
reg [5:0] concentration;
wire [8:0] mixed=total+{3'b0,concentration};
// All products fit: 63*16 = 1008, 63*256 = 16128. Divide by 256 once,
// after summing all four weights; no early horizontal truncation.
wire [9:0] sample_x_term=concentration*wx;
wire [13:0] sample_y_term=sample_row*wy;
wire [13:0] sample_sum=sample_top+sample_y_term;
wire [5:0] measured=!opts[4] ? strength : dna[0] ? sample_value :
                       (sample_value>8 ? sample_value-6'd8 : 6'd0);
wire tumble=(measured<sensed[body_read]) || ((measured==sensed[body_read]) && wander);
// A single unified write port, registered read, and one wait cycle
// for each diffusion/sample phase. Snapshot reads prefetch one byte ahead.
wire field_write=(state==CLEAR_MAP) ||
                 (state==DIFFUSE && phase==4 && field_ready) ||
                 (state==INJECT && food[fi] && !toxic);
wire [8:0] field_addr_w=(state==CLEAR_MAP) ? {1'b0,site} :
                       (state==DIFFUSE) ? {~bank,site} : {bank,source_site};
wire [5:0] field_data_w=(state==CLEAR_MAP) ? 6'd0 :
                        (state==DIFFUSE) ? mixed[8:3] : 6'd40;
always @(posedge clk) begin
 concentration<=field_map[{bank,probe}];
 if(field_write && !(reset || restart)) field_map[field_addr_w]<=field_data_w;
end
always @(posedge clk) begin
 if(reset || restart || (state!=DIFFUSE && state!=SAMPLE)) field_ready<=0;
 else field_ready<=~field_ready;
end
always @(posedge clk) begin
  if(reset || restart) begin
    state<=INIT; idx<=0; step<=0; rng<=reset ? 32'h12345678 : setup_word[151:120]; running<=0;
    bank<=0; site<=0; phase<=0; total<=0; sample_row<=0; sample_top<=0; sample_value<=0; remains<=0; killed<=0; poisoned<=0; recycled<=0;
    countdown<=0; supply<=reset ? 32'h12345678 : (setup_word[151:120]^32'h51a9beef);
    poison_countdown<=reset ? 8'd9 : setup_rules[7:0]-8'd1;
    poison_supply<=(reset ? 32'h12345678 : setup_word[151:120])^32'hb4d2a793;
    pending_poison<=0;
    births<=0; max_gen<=0; active_start<=0; free_idx<=0;
    child_energy<=0; child_gen<=0;
    strength<=0; turn_bits<=0; wander<=0;
    timer<=0; alive<=0; food<=0; fi<=0; ate<=0;
  end else begin
    if(pause_req) running<=0;
    if(run_req && (limit_step==0 || step<limit_step)) running<=1;
    case(state)
      INIT: begin
        x[idx]<=rng[7:0]; y[idx]<=rng[15:8]; energy[idx]<=({2'b0,idx}<initial_bacteria) ? initial_energy : 8'd0;
        genes[idx]<=(opts[3] && {2'b0,idx}<initial_bacteria && idx[1:0]==3) ? 3'd4 : 3'd0;    lineage[idx]<=idx;
        heading[idx]<=idx[1:0]; sensed[idx]<=0;
        alive[idx]<=({2'b0,idx}<initial_bacteria); 
        fx[idx]<=rng[23:16]; fy[idx]<=rng[31:24]; food[idx]<=({2'b0,idx}<initial_regular) || (opts[1] && {2'b0,idx}>=poison_start && {2'b0,idx}<poison_start+initial_poison);
        rng<={rng[23:0],rng[31:24]} ^ (rng<<13) ^ (rng>>7) ^ 32'h9e3779b9;
        if(idx==63) begin
          idx<=0; state<=CLEAR_MAP;
          if(old_config[95:64]!=0) rng<=old_config[95:64];
        end
        else idx<=idx+1'b1;
      end
      CLEAR_MAP: begin
        site<=site+1'b1;
        if(site==255) state<=READY;
      end
      DIFFUSE: if(field_ready) begin
        // Explicit stencil (3*C+N+S+W+E)/8 with decay, then clamp food sites.
        if(phase==0) total<={2'b0,concentration,1'b0}+{3'b0,concentration};
        else total<=mixed;
        if(phase==4) begin
          phase<=0; site<=site+1'b1;
          if(site==255) begin bank<=~bank; fi<=0; state<=INJECT; end
        end else phase<=phase+1'b1;
      end
      INJECT: begin
        if(fi==63) state<=MOVE; else fi<=fi+1'b1;
      end
      REFILL: begin
        if(!food[fi] && !toxic) begin
          food[fi]<=1; fx[fi]<=supply[7:0]; fy[fi]<=supply[23:16];
        end
        if((!food[fi] && !toxic) || fi==63) begin
          if(pending_poison) begin fi<=poison_start[5:0]; state<=POISON_REFILL; end
          else state<=opts[4] ? DIFFUSE : MOVE;
        end else fi<=fi+1'b1;
      end
      POISON_REFILL: begin
        // At most one missing reserved poison portion per due interval.
        if(!food[fi]) begin
          food[fi]<=1; fx[fi]<=poison_supply[7:0]; fy[fi]<=poison_supply[23:16];
        end
        if(!food[fi] || fi==63) begin
          pending_poison<=0; state<=opts[4] ? DIFFUSE : MOVE;
        end else fi<=fi+1'b1;
      end
      READY: begin
        // A prepared world stays at step zero indefinitely. Pause also
        // holds the timer; G starts a complete new interval at 27 MHz.
        if(!running || pause_req) timer<=0;
        else if(timer>=WAIT_LAST) begin
          if(!copying) begin
            timer<=0; idx<=0;
            if(running && !pause_req) begin
              active_start<=alive; fi<=0; state<=opts[4] ? DIFFUSE : MOVE;
              pending_poison<=poison_due;
              if(renewable) begin
                if(poison_due) begin
                  poison_countdown<=poison_period-8'd1;
                  poison_supply<={poison_supply[23:0],poison_supply[31:24]} ^ (poison_supply<<13) ^ (poison_supply>>7) ^ 32'h9e3779b9;
                  fi<=poison_start[5:0]; state<=POISON_REFILL;
                end else poison_countdown<=poison_countdown-1'b1;
              end
              if(period!=0) begin
                if(countdown==0) begin
                  countdown<=interval-1'b1; fi<=0; state<=REFILL;
                  supply<={supply[23:0],supply[31:24]} ^ (supply<<13) ^ (supply>>7) ^ 32'h9e3779b9;
                end else countdown<=countdown-1'b1;
              end
            end
          end
        end else timer<=timer+1'b1;
      end
      MOVE: begin
        ate<=0; fi<=0; state<=SCAN;
        strength<=0; turn_bits<=rng[1:0]; wander<=(rng[6:4]==0 && (!dna[1] || !rng[7]));
        rng<={rng[30:0],rng[31]^rng[21]^rng[1]^rng[0]};
        if(active_start[idx]) begin
          case(heading[body_read])
            0:x[idx]<=x[body_read]+1'b1;
            1:x[idx]<=x[body_read]-1'b1;
            2:y[idx]<=y[body_read]+1'b1;
            3:y[idx]<=y[body_read]-1'b1;
          endcase
          if(opts[0] && (dna[0] || (opts[3] && dna[2])) && step[1:0]==3)
            energy[idx]<=energy[body_read]<2 ? 0 : energy[body_read]-8'd2;
          else energy[idx]<=energy[body_read]-1'b1;
        end
      end
      SCAN: begin
        if(active_start[idx] && !ate && food[fi] && near_food) begin
          if(!toxic || poison_mode!=2) food[fi]<=0; ate<=1;
          if(toxic) begin energy[idx]<=0; poisoned<=poisoned+1'b1; end
          else energy[idx]<=energy[body_read]>191 ? 8'd255 : energy[body_read]+8'd64;
        end else if(active_start[idx] && !ate && contact && opts[2] && remains[fi]) begin
          ate<=1; remains[fi]<=0; if(recycled<32767) recycled<=recycled+1'b1;
          energy[idx]<=energy[body_read]>223 ? 8'd255 : energy[body_read]+8'd32;
        end else if(active_start[idx] && !ate && opts[3] && dna[2] && contact &&
                    active_start[fi] && idx!=fi && can_hunt) begin
          ate<=1; active_start[fi]<=0; alive[fi]<=0; energy[fi]<=0; killed<=killed+1'b1;
          energy[idx]<=energy[body_read]>207 ? 8'd255 : energy[body_read]+8'd48;
        end else if(active_start[idx] && food[fi] && !toxic && sample_strength>strength) begin
          strength<=sample_strength;
        end
        if(fi==63) begin
          if(opts[4] && active_start[idx]) begin phase<=0; state<=SAMPLE; end
          else state<=NEXT_CELL;
        end else fi<=fi+1'b1;
      end
      SAMPLE: if(field_ready) begin
        case(phase)
          0,3: sample_row<=sample_x_term;
          1,4: sample_row<=sample_row+sample_x_term;
          2: sample_top<=sample_y_term;
          5: begin sample_value<=sample_sum[13:8]; state<=NEXT_CELL; end
          default: ;
        endcase
        phase<=(phase==5) ? 3'd0 : phase+1'b1;
      end
      NEXT_CELL: begin
        if(active_start[idx]) begin
          sensed[idx]<=measured;
          if(tumble) heading[idx]<=heading[body_read]^turn_mask;
        end
        if(active_start[idx] && energy[body_read]==0) begin
          alive[idx]<=0; active_start[idx]<=0; remains[idx]<=opts[2];
        end
        if(active_start[idx] && births<birth_limit && energy[body_read]>=threshold) begin
          free_idx<=0; state<=SEARCH_SLOT;
        end else state<=ADVANCE;
      end
      // Only debit the parent once a vacancy has been found.
      SEARCH_SLOT: begin
        if(!alive[free_idx]) begin
          child_energy<=energy[body_read]>>1;
          energy[idx]<=energy[body_read]-(energy[body_read]>>1);
          child_gen<=generation_q+1'b1;
          state<=CHILD;
        end else if(free_idx==63) state<=ADVANCE;
        else free_idx<=free_idx+1'b1;
      end
      CHILD: begin
        x[free_idx]<=x[body_read]+8'd1; y[free_idx]<=y[body_read];
        energy[free_idx]<=child_energy; alive[free_idx]<=1;
        
        genes[free_idx]<=dna^flip;  
         lineage[free_idx]<=lineage[body_read]; remains[free_idx]<=0;
        active_start[free_idx]<=0;
        sensed[free_idx]<=0; heading[free_idx]<=heading[body_read]+2'd1;
        births<=births+1'b1;
        if(child_gen>max_gen) max_gen<=child_gen;
        state<=ADVANCE;
      end
      ADVANCE: begin
        if(idx==63) begin step<=step+1'b1; state<=READY;
          if(limit_step!=0 && step+1'b1>=limit_step) running<=0; end
        else begin idx<=idx+1'b1; state<=MOVE; end
      end
      default: begin state<=INIT; idx<=0; end
    endcase
  end
end

wire [5:0] slot=pos[9:4]-6'd2;
// COPY_FRAME can run only in READY; keep the model read muxes shared
// with capture. Their write addresses remain unchanged.
wire [5:0] body_read=(txstate==COPY_FRAME) ? slot : idx;
wire [5:0] food_read=(txstate==COPY_FRAME) ? slot : fi;
wire meta_write=!(reset || restart) && (state==INIT || state==CHILD);
wire [5:0] meta_addr=(state==INIT) ? idx : free_idx;
wire [15:0] meta_uid=(state==INIT) ?
    (({2'b0,idx}<initial_bacteria) ? {10'd0,idx} : 16'hffff) :
    (births+{8'd0,initial_bacteria});
always @(posedge clk) begin
  // Single synchronous read, single write. No full-memory reset.
  // Parent address is stable throughout SCAN/SEARCH_SLOT/CHILD.
  // In COPY_FRAME the first metadata byte is offset 5, after the read settles.
  uid_q<=uid[body_read];
  ancestor_q<=ancestor[body_read];
  generation_q<=generation[body_read];
  mutation_q<=mutation[body_read];
  if(meta_write) begin
    uid[meta_addr]<=meta_uid;
    ancestor[meta_addr]<=(state==INIT) ? 16'hffff : uid_q;
    generation[meta_addr]<=(state==INIT) ? 16'd0 : child_gen;
    mutation[meta_addr]<=(state==INIT) ? 2'd0 : change;
  end
end
reg [7:0] checksum,payload,ack_byte;
reg [7:0] snapshot[0:1318];
reg [7:0] buffered;
always @(posedge clk) begin
  if(txstate==COPY_FRAME && !tx_reset) snapshot[pos]<=payload;
  if(txstate==LOAD && pos<1319) buffered<=snapshot[pos];
end
always @* begin
  payload=0;
  if(pos>=1312) case(pos)
    1312:payload=initial_bacteria;
    1313:payload=initial_food;
    1314:payload=initial_energy;
    1315:payload=hunt_mode;
    1316:payload=poison_mode;
    1317:payload=poison_count;
    1318:payload=poison_period;
    default:payload=0;
  endcase
  else if(pos>=1056) payload={2'b0,concentration};
  else if(pos>=32) case(pos[3:0])
    0:payload=x[body_read];
    1:payload=y[body_read];
    2:payload=energy[body_read];
    3:payload={6'd0,remains[slot],alive[slot]};
    4:payload={2'd0,sensed[body_read]};
    5:payload={3'd0,mutation_q,genes[body_read]};
    6:payload=uid_q[7:0];
    7:payload=uid_q[15:8];
    8:payload=ancestor_q[7:0];
    9:payload=ancestor_q[15:8];
    10:payload=generation_q[7:0];
    11:payload=generation_q[15:8];
    12:payload={2'd0,lineage[body_read]};
    13:payload=fx[body_read];
    14:payload=fy[body_read];
    15:payload={6'd0,(opts[1] && {2'b0,slot}>=poison_start),food[slot]};
  endcase
  else case(pos)
    0:payload=8'hba;
    1:payload=8'h5a;
    2:payload=step[7:0];
    3:payload=step[15:8];
    4:payload=step[23:16];
    5:payload=step[31:24];
    6:payload=births[7:0];
    7:payload=births[15:8];
    8:payload=max_gen[7:0];
    9:payload=max_gen[15:8];
    10:payload=killed[7:0];
    11:payload=killed[15:8];
    12:payload=poisoned[7:0];
    13:payload=poisoned[15:8];
    14:payload={recycled[14:8],running};
    15:payload=recycled[7:0];
    16:payload=old_config[127:120];
    17:payload=old_config[119:112];
    18:payload=old_config[111:104];
    19:payload=old_config[103:96];
    20:payload=old_config[95:88];
    21:payload=old_config[87:80];
    22:payload=old_config[79:72];
    23:payload=old_config[71:64];
    24:payload=old_config[63:56];
    25:payload=old_config[55:48];
    26:payload=old_config[47:40];
    27:payload=old_config[39:32];
    28:payload=old_config[31:24];
    29:payload=old_config[23:16];
    30:payload=old_config[15:8];
    31:payload=old_config[7:0];
    default:payload=0;
  endcase
  case(pos)
    0:ack_byte="!";
    1:ack_byte="1";
    2:ack_byte="6";
    3:ack_byte="7";
    4:ack_byte=request;
    default:ack_byte=8'h0a;
  endcase
end

// The transaction deadline releases only the link. It never resets the world.
always @(posedge clk) begin
  start<=0;
  if(tx_reset) begin
    txstate<=restart && !reset ? GAP : IDLE;
    request<=apply_cfg ? "K" : "R"; elapsed<=0; pos<=0;  checksum<=0; data<=0;
  end else begin
    if(txstate==IDLE) elapsed<=0; else elapsed<=elapsed+1'b1;
    case(txstate)
      IDLE: if(valid) begin
        request<=cmd; pos<=0;  checksum<=0;
        case(cmd)
          "?": txstate<=LOAD;
          "S","P","G": txstate<=WAIT_MODEL;
          default: txstate<=IDLE;
        endcase
      end else if(local_test) begin
        request<="B"; pos<=0; txstate<=LOAD;
      end
      // Allow the line to return high if R interrupted an old transmission.
      GAP: if(elapsed>=22'd27000) txstate<=WAIT_MODEL;
      WAIT_MODEL: if(state==READY) begin
        if(request=="S") txstate<=COPY_FRAME;
        else txstate<=LOAD;
      end
      COPY_FRAME: begin
        if(pos>=2) checksum<=checksum^payload;
        if(pos==1318) begin pos<=0; txstate<=LOAD; end
        else begin
          pos<=pos+1'b1;
        end
      end
      LOAD: txstate<=SEND;
      SEND: if(!busy) begin
        data<=request=="S" ? (pos==1319 ? checksum : buffered) : (request=="B" ? marker : ack_byte);
        start<=1; txstate<=ACCEPT;
      end
      ACCEPT: if(busy) txstate<=FINISH;
      FINISH: if(!busy) begin
        if(pos==last_byte) txstate<=IDLE;
        else begin pos<=pos+1'b1; txstate<=LOAD; end
      end
      default: txstate<=IDLE;
    endcase
  end
end
endmodule
module uart_sender(input clk,reset,start,input [7:0] data,output tx,output reg busy=0);
reg [9:0] sh=10'h3ff; reg [7:0] count=0; reg [3:0] bitnum=0;
assign tx=sh[0];
always @(posedge clk) if(reset) begin sh<=10'h3ff; busy<=0; count<=0; bitnum<=0; end else if(!busy) begin if(start) begin sh<={1'b1,data,1'b0}; busy<=1; count<=233; bitnum<=0; end end else if(count==0) begin sh<={1'b1,sh[9:1]}; count<=233; if(bitnum==9) busy<=0; else bitnum<=bitnum+1'b1; end else count<=count-1'b1;
endmodule
module uart_receiver(input clk,reset,rx,output reg [7:0] data=0,output reg valid=0);
reg a=1,b=1; reg [7:0] count=0; reg [3:0] n=0; reg active=0;
always @(posedge clk) begin a<=rx; b<=a; valid<=0;
if(reset) begin active<=0; count<=0; n<=0; end
else if(!active) begin if(!b) begin active<=1; count<=116; n<=0; end end
else if(count!=0) count<=count-1'b1;
else begin count<=233;
if(n==0) begin if(b) active<=0; else n<=1; end
else if(n<=8) begin data<={b,data[7:1]}; n<=n+1'b1; end
else begin valid<=b; active<=0; end end end
endmodule

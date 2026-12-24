// Verilator harness. Exercise the external UART pins, without reading internal registers.
#include "Vtop.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
#include <fstream>
using namespace std;
Vtop dut;
uint64_t t=0, sample_time=0;
int bitno=0, rx=0;
vector<unsigned char> bytes;
void check(bool v,const char* msg){
    if(!v){fprintf(stderr,"FAIL at %llu / %zu bytes: %s\n",(unsigned long long)t,bytes.size(),msg);exit(1);}
}
void ticks(int count){
    for(int i=0;i<count;i++){
        dut.clk=0;dut.eval();dut.clk=1;dut.eval();++t;
        if(!sample_time && !dut.uart_tx){sample_time=t+351;bitno=0;rx=0;}
        if(sample_time && t==sample_time){
            if(bitno<8){rx|=int(dut.uart_tx)<<bitno++;sample_time+=234;}
            else {check(dut.uart_tx,"stop bit");bytes.push_back(rx);sample_time=0;}
        }
    }
}
void send(char c){
    // 27 MHz / 115200 = 234.375 clocks per bit.
    for(int i=0;i<10;i++){
        dut.uart_rx= i==0?0:(i==9?1:(c>>(i-1))&1);
        ticks((i+1)*1875/8-i*1875/8);
    }
}
void ack(char c){
    bytes.clear();send(c);ticks(60000);
    check(string(bytes.begin(),bytes.end())==string("!167")+c+"\n","incorrect ACK");
}
#ifdef REAL_TIMER
ofstream capture("normal.bin",ios::binary);
#else
ofstream capture("packets.bin",ios::binary);
#endif
void snap(){
    bytes.clear();send('S');ticks(3200000);
    check(bytes.size()==1320 && bytes[0]==186 && bytes[1]==90,"snapshot");
    int crc=0;for(int i=2;i<1320;i++)crc^=bytes[i];check(!crc,"xor");
    capture.write((char*)bytes.data(),bytes.size());capture.flush();
}
int step(){return bytes[2]+256*bytes[3]+65536*bytes[4];}
void setup(string hex,bool corrupt=false,bool rejected=false){
    if(hex.size()==32) hex+="104080";
    if(hex.size()==38) hex+="0000040A";
    check(hex.size()==46,"config length");
    bytes.clear();int x=0;
    for(int i=0;i<46;i+=2)x^=stoi(hex.substr(i,2),nullptr,16);
    char end[4];snprintf(end,sizeof(end),"%02X\n",x^int(corrupt));
    for(auto c:"K"+hex+end) send(c);
    ticks(75000);
    check(string(bytes.begin(),bytes.end())==(corrupt||rejected?"":"!167K\n"),"config");
}
int main(){
    dut.uart_rx=1;dut.key_s1=0;ticks(33000);
    dut.key_s1=1;ticks(1200000);check(bytes.size()==128,"S1");
    dut.key_s1=0;ticks(600000);
    ack('?');snap();check(step()==0 && !(bytes[14]&1),"boot paused");
    auto initial=bytes;
    ticks(6000000);snap();check(bytes==initial,"no spontaneous boot advance");
    ack('G');ticks(3000000);snap();check(step()>0 && (bytes[14]&1),"explicit go");
    ack('P');snap();auto paused=bytes;ticks(4000000);snap();check(bytes==paused,"pause stable");
    ack('G');ticks(3000000);snap();check(step()>int(paused[2]+256*paused[3]),"resume");
    bytes.clear();send('S');ticks(150000);send('R');ticks(75000);
    check(bytes.size()>10 && string(bytes.end()-6,bytes.end())=="!167R\n","priority reset");
    snap();check(bytes==initial,"R pauses at initial");
    ticks(6000000);snap();check(bytes==initial,"no spontaneous reset advance");
#ifdef REAL_TIMER
    setup("12345678876543211F02005000000005");
    ticks(14000000);snap();check(step()==0 && !(bytes[14]&1),"real setup pauses");
    ack('G');ticks(14000000);snap();check(step()==5 && !(bytes[14]&1),"real limit");
    ack('R');snap();check(!step() && !(bytes[14]&1),"real reset");puts("REAL TIMER PASS");dut.final();return 0;
#endif
    setup("1234567800000000000000000000021E");
    ticks(6100000);snap();check(step()==0 && !(bytes[14]&1),"K pauses");
    ack('G');ticks(6100000);snap();check(step()==542 && bytes[6]==15 && !(bytes[14]&1),"legacy extinction");
    ack('?');snap();ack('R');snap();check(step()==0 && !(bytes[14]&1),"reset after extinction");
    for(int opt:{31,31,1,2,4,8,16,0,31}){
        char flags[3];snprintf(flags,sizeof(flags),"%02X",opt);
        string cfg="1234567887654321"+string(flags)+"02005000000190";
        setup(cfg);ticks(5100000);snap();
        check(step()==0 && bytes[24]==opt && !(bytes[14]&1),"prepared");
        ack('G');ticks(5100000);snap();
        check(step()==400 && bytes[24]==opt && !(bytes[14]&1),"limit");
        setup("00000001000000010000000000000000",true);
        snap();check(step()==400 && bytes[24]==opt,"corrupt setup");
    }
    setup("12345678876543210F01000000000BB8");snap();
    check(step()==0 && !(bytes[14]&1),"long initial");
    ack('G');ticks(31000000);snap();
    check(step()==3000 && bytes[6]+256*bytes[7]==721 && bytes[8]==17,"long run");
    // New initial conditions: minimum, maximum, mixed rules, invalid ranges.
    string base="1234567887654321";
    auto verify_initial=[&](int n,int f,int e,int opt){
        check(step()==0 && !(bytes[14]&1) && bytes[1312]==n && bytes[1313]==f && bytes[1314]==e,"initial config");
        int alive=0,food=0,poison=0;
        for(int i=0;i<64;i++){
            int p=32+i*16;
            if(bytes[p+3]&1){
                alive++;
                check(bytes[p+2]==e && bytes[p+6]+256*bytes[p+7]==i && bytes[p+12]==i,"founder energy, uid, lineage");
            } else check(bytes[p+2]==0,"empty cell energy");
            food+=bytes[p+15]&1;poison+=((bytes[p+15]&3)==3);
        }
        check(alive==n && food==f && poison==(opt&2?min(f,4):0),"initial counts");
    };
    for(auto cfg:vector<string>{
        base+"0000000000000001"+"010001", // one cell, no food, energy 1
        base+"0000000000000001"+"0100FF", // one cell, high energy (birth)
        base+"0000000000000001"+"3F00FF", // 63 cells, unique UID 63
        base+"0000000000000001"+"4040FF", // full capacity
        base+"0200000000000001"+"400380", // three poison, zero regular
        base+"1F02005000000190"+"25114B"  // 37 cells, 17 portions, 75 energy, all rules
    }){
        int n=stoi(cfg.substr(32,2),nullptr,16),f=stoi(cfg.substr(34,2),nullptr,16),e=stoi(cfg.substr(36,2),nullptr,16);
        int opt=stoi(cfg.substr(16,2),nullptr,16),limit=stoi(cfg.substr(24,8),nullptr,16);
        setup(cfg);snap();verify_initial(n,f,e,opt);
        auto before=bytes;ticks(5000000);snap();check(bytes==before,"wait for explicit start");
        ack('G');ticks(5200000);snap();check(step()==limit && !(bytes[14]&1),"configured limit");
        if(n==1 && e==1)check(bytes[35]==0,"minimum extinction");
        if(n==1 && e==255)check(bytes[6]==1 && bytes[32+16+6]==1,"first descendant");
        ack('R');snap();check(bytes==before,"reset repeats chosen initial values");
    }
    auto before=bytes;
    for(auto bad:vector<string>{"004080","414080","104180","104000"}){
        setup(base+"0000000000000001"+bad,false,true);
    }
    setup(base+"2000000000000001"+"104080",false,true);
    snap();check(bytes==before,"invalid configs rejected without reset");
    // Same "long experiment" seeds and all rules, now interpolated diffusion.
    setup("12345678876543211F010000000005DC");snap();
    check(step()==0 && !(bytes[14]&1),"interpolated initial");
    ack('G');ticks(18000000);snap();
    int live=0;
    for(int i=0;i<64;i++)live+=bytes[32+i*16+3]&1;
    check(step()==1500 && !(bytes[14]&1) && live==2 &&
          bytes[6]+256*bytes[7]==86 && bytes[8]+256*bytes[9]==4,
          "interpolated diffusion with predator free-for-all");
    ack('?');
    puts("DEFAULT UART TEST PASS");
    // Separate file keeps the 68 legacy/default regression frames stable.
    capture.close();capture.open("rules_packets.bin",ios::binary);
    for(auto cfg:vector<string>{
        base+"1F020000000000C8"+"104080"+"0100040A", // immune hunters
        base+"1F020000000000C8"+"104080"+"02010805", // stronger hunters, renewable poison
        base+"1F020000000000C8"+"104080"+"03020C0A", // founder defense, permanent poison
        base+"0200000000000006"+"010001"+"00010702", // dead world, poison every 2 steps, no food
        base+"020100000000000A"+"404080"+"00024001", // all 64 slots permanent poison
        base+"1F01000000000032"+"104080"+"00010001"  // zero poison reservation
    }){
        int n=stoi(cfg.substr(32,2),nullptr,16),f=stoi(cfg.substr(34,2),nullptr,16);
        int limit=stoi(cfg.substr(24,8),nullptr,16);
        int opt=stoi(cfg.substr(16,2),nullptr,16),reserved=stoi(cfg.substr(42,2),nullptr,16);
        setup(cfg);snap();check(step()==0 && !(bytes[14]&1),"rules prepared");
        for(int i=0;i<4;i++)check(bytes[1315+i]==stoi(cfg.substr(38+2*i,2),nullptr,16),"rules echo");
        int poisoned=0,all_food=0;
        for(int i=0;i<64;i++){int p=32+i*16+15;all_food+=bytes[p]&1;poisoned+=(bytes[p]&3)==3;}
        check(all_food==f && poisoned==(opt&2?min(f,reserved):0),"new initial poison");
        auto init=bytes;
        ack('G');ticks(5200000);snap();check(step()==limit && !(bytes[14]&1),"rules limit");
        if(reserved==7){int pois=0;for(int i=0;i<64;i++)pois+=(bytes[32+i*16+15]&3)==3;check(pois==3,"renewable cadence");}
        if(reserved==64){int pois=0;for(int i=0;i<64;i++)pois+=(bytes[32+i*16+15]&3)==3;check(pois==64,"permanent poison");}
        ack('R');snap();check(bytes==init,"rules reset deterministic");
    }
    auto prior=bytes;
    for(auto bad:vector<string>{"0400040A","0003040A","0000410A","00000400"})
        setup(base+"0200000000000001"+"104080"+bad,false,true);
    snap();check(bytes==prior,"invalid rule configs rejected");
    puts("UART TEST PASS");dut.final();
}

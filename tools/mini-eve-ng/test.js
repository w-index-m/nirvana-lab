const E=require('./engine.js'); let fail=0;
const ok=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m); if(!c) fail++;};
const run=(t,n,cmds)=>E.runScript(t,n,cmds).out.join('\n');
const pingOK=(t,n,ip)=>{const d=t.devices.find(x=>x.hostname===n);return E.ping(E.compute(t),d.id,E.ip2n(ip)).ok;};
// Lab 1
let L=E.LABS[0], t=L.build();
ok(!pingOK(t,'PC1','192.168.2.10'),'lab1: PC1->PC2 fails before routes');
ok(pingOK(t,'PC1','192.168.1.1'),'lab1: PC1->gateway works');
ok(pingOK(t,'R1','10.0.12.2'),'lab1: R1->R2 link works');
for(const [n,c] of L.answer) E.runScript(t,n,c);
ok(pingOK(t,'PC1','192.168.2.10'),'lab1: PC1->PC2 works after static routes');
let o=run(t,'PC1',['trace 192.168.2.10']); console.log(o);
ok(/192.168.1.1/.test(o)&&/10.0.12.2/.test(o)&&/\*192.168.2.10/.test(o),'lab1: trace hops');
o=run(t,'R1',['show ip route']); console.log(o);
ok(/S        192.168.2.0\/24 \[1\/0\] via 10.0.12.2/.test(o)||/S\s+192.168.2.0\/24 \[1\/0\] via 10.0.12.2/.test(o),'lab1: static in table');
// shut link
let r=E.runScript(t,'R2',['conf t','int g0/0','shut','end']); console.log(r.out.join('\n')); console.log([...r.logs]);
ok(!pingOK(t,'PC1','192.168.2.10'),'lab1: fails after shutdown');
ok(r.logs.has(t.devices.find(d=>d.hostname==='R1').id),'lab1: R1 sees link-down log');
// Lab 2
L=E.LABS[1]; t=L.build();
ok(!pingOK(t,'R1','2.2.2.2'),'lab2: no loopback reach before OSPF');
for(const [n,c] of L.answer) r=E.runScript(t,n,c);
console.log(r.out.join('\n'));
ok(pingOK(t,'R1','2.2.2.2')&&pingOK(t,'R2','3.3.3.3')&&pingOK(t,'R3','1.1.1.1'),'lab2: loopbacks reach');
o=run(t,'R1',['show ip route']); console.log(o);
ok(/O\s+2.2.2.2\/32 \[110\/2\] via 10.0.12.2/.test(o),'lab2: O 2.2.2.2/32 cost 2 via R2');
ok(/O\s+10.0.23.0\/24 \[110\/2\]/.test(o),'lab2: transit net learned');
o=run(t,'R1',['show ip ospf neighbor']); console.log(o);
ok((o.match(/FULL/g)||[]).length===2,'lab2: two FULL neighbors');
r=E.runScript(t,'R1',['conf t','int gi0/0','shutdown','end','show ip route | include 2.2.2.2','traceroute 2.2.2.2']); console.log(r.out.join('\n'));
ok(/via 10.0.13.3/.test(r.out.join('\n'))&&pingOK(t,'R1','2.2.2.2'),'lab2: reroute via R3');
ok([...r.logs.values()].flat().some(x=>/ADJCHG.*FULL to DOWN/.test(x)),'lab2: adjacency down log');
// Lab 3
L=E.LABS[2]; t=L.build();
ok(!pingOK(t,'PC1','192.168.20.10'),'lab3: fails before vlans');
for(const [n,c] of L.answer) r=E.runScript(t,n,c);
console.log(r.out.join('\n'));
ok(pingOK(t,'PC1','192.168.20.10'),'lab3: inter-vlan works');
o=run(t,'SW2',['show vlan brief','show interfaces trunk','show cdp neighbors']); console.log(o);
o=run(t,'SW1',['show ip interface brief','show ip route','show running-config']); console.log(o);
// CLI behavior
t=E.LABS[0].build(); const d=t.devices.find(x=>x.hostname==='R1'); const s=E.newSession();
const x=(l)=>E.exec(t,d,s,l).out.join('\n');
console.log(x('shw ip'));
ok(/Unknown command/.test(x('shw ip')),'cli: unknown in exec');
x('en'); ok(s.mode==='priv','cli: en');
ok(/Invalid input/.test(x('show ip rooute')),'cli: invalid caret');
ok(/Incomplete/.test(x('show ip')),'cli: incomplete');
ok(E.complete(t,d,s,'sh')==='show ','cli: tab show');
ok(E.complete(t,d,s,'conf t')==='conf terminal ','cli: tab terminal');
console.log(E.help(t,d,s,'show ip ').join('\n'));
console.log(E.help(t,d,s,'s').join('\n'));
x('conf t'); ok(s.mode==='config','cli: conf t');
console.log(E.help(t,d,s,'interface ').join('\n'));
ok(E.complete(t,d,s,'int gi')==='int GigabitEthernet','cli: tab iftype');
x('int g0/3'); ok(s.mode==='if'&&s.ifn==='GigabitEthernet0/3','cli: int g0/3');
console.log(x('ip add 10.0.12.5 255.255.255.0'));
ok(/overlaps/.test(x('ip add 10.0.12.5 255.255.255.0')),'cli: overlap check');
ok(/Bad mask/.test(x('ip add 10.9.9.0 255.255.255.0')),'cli: bad mask');
console.log(x('do show ip int br'));
x('int gi0/0.10'); ok(s.mode==='subif','cli: subif');
ok(/802.1Q/.test(x('ip address 10.10.10.1 255.255.255.0')),'cli: subif needs encap');
x('end'); console.log(x('show run | section interface GigabitEthernet0/0'));
// PC parsing
const p=t.devices.find(x=>x.hostname==='PC1'), ps=E.newSession();
console.log(E.exec(t,p,ps,'ip 192.168.1.20 192.168.1.1 24').out.join('\n'));
ok(p.ifs.eth0.ip===E.ip2n('192.168.1.20')&&p.gw===E.ip2n('192.168.1.1'),'pc: ip addr gw len');
console.log(E.exec(t,p,ps,'ping 192.168.2.10').out.join('\n'));
console.log(E.exec(t,p,ps,'ping 192.168.1.99').out.join('\n'));
// router-on-a-stick
t=E.newTopo(); const R=E.addDevice(t,'router',0,0,'R1'),S=E.addDevice(t,'l2sw',0,0,'SW1'),A=E.addDevice(t,'pc',0,0,'PCA'),B=E.addDevice(t,'pc',0,0,'PCB');
E.addLink(t,R.id,'GigabitEthernet0/0',S.id,'GigabitEthernet0/1');E.addLink(t,S.id,'GigabitEthernet0/2',A.id,'eth0');E.addLink(t,S.id,'GigabitEthernet0/3',B.id,'eth0');
E.runScript(t,'R1',['conf t','int g0/0','no shut','int g0/0.10','encap dot1q 10','ip add 10.1.10.1 255.255.255.0','int g0/0.20','encapsulation dot1Q 20','ip add 10.1.20.1 255.255.255.0','end']);
E.runScript(t,'SW1',['conf t','int g0/1','sw mo tr','int g0/2','sw mo acc','sw acc vl 10','int g0/3','switchport access vlan 20','end']);
E.runScript(t,'PCA',['ip 10.1.10.10/24 10.1.10.1']);E.runScript(t,'PCB',['ip 10.1.20.10/24 10.1.20.1']);
ok(pingOK(t,'PCA','10.1.20.10'),'roas: router-on-a-stick works');
console.log(fail?fail+' FAILED':'ALL PASS'); process.exit(fail?1:0);

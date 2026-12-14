/* mini-eve-ng engine: topology, L2/L3 simulation and a Cisco-like CLI. No DOM. */
(function (root) {
'use strict';
// ---------- IP helpers ----------
const ip2n = s => { if (typeof s !== 'string') return null; const p = s.split('.'); if (p.length !== 4) return null; let n = 0; for (const x of p) { if (!/^\d{1,3}$/.test(x)) return null; const v = +x; if (v > 255) return null; n = n * 256 + v; } return n; };
const n2ip = n => [n >>> 24, (n >>> 16) & 255, (n >>> 8) & 255, n & 255].join('.');
const mlen = m => { let l = 0, z = false; for (let i = 31; i >= 0; i--) { if ((m >>> i) & 1) { if (z) return -1; l++; } else z = true; } return l; };
const lmask = l => l <= 0 ? 0 : (0xFFFFFFFF << (32 - l)) >>> 0;
const band = (a, b) => (a & b) >>> 0;
const inv = m => (~m) >>> 0;
const pad = (s, n) => String(s).padEnd(n);

// ---------- device types ----------
const rng = (p, a, b) => { const r = []; for (let i = a; i <= b; i++) r.push(p + i); return r; };
const TYPES = {
  router: { label: 'ルータ', pre: 'R', ports: rng('GigabitEthernet0/', 0, 3), model: 'IOSv', cap: 'R B S I' },
  l3sw: { label: 'L3スイッチ', pre: 'SW', ports: rng('GigabitEthernet1/0/', 1, 8), model: 'C9300', cap: 'R S I' },
  l2sw: { label: 'L2スイッチ', pre: 'SW', ports: rng('GigabitEthernet0/', 1, 8), model: 'C2960', cap: 'S I' },
  pc: { label: 'PC', pre: 'PC', ports: ['eth0'], model: 'VPCS', cap: 'H' }
};
const isSw = d => d.type === 'l2sw' || d.type === 'l3sw';
const canRoute = d => d.type === 'router' || (d.type === 'l3sw' && d.ipRouting);
const isPhys = n => /^(GigabitEthernet[\d/]+|eth0)$/.test(n);
const ab = n => n.replace('GigabitEthernet', 'Gi').replace('Loopback', 'Lo').replace('Vlan', 'Vl');
const T0 = Date.now();

function newIf(d, n) {
  return { shutdown: d.type === 'router' && isPhys(n), ip: null, mask: null, desc: '', mode: 'dynamic', access: 1, allowed: null, sw: isSw(d) && isPhys(n), encap: null, cost: null };
}
function newTopo() { return { devices: [], links: [], seq: 0 }; }
function nextName(t, pre) { let i = 1; while (t.devices.some(d => d.hostname.toUpperCase() === (pre + i).toUpperCase())) i++; return pre + i; }
function addDevice(t, type, x, y, name) {
  const T = TYPES[type];
  const d = { id: 'd' + (++t.seq), type, x: Math.round(x), y: Math.round(y), hostname: name || nextName(t, T.pre), ifs: {}, vlans: isSw({ type }) ? { 1: 'default' } : {}, routes: [], ospf: null, ipRouting: type !== 'l2sw', gw: null };
  for (const p of T.ports) d.ifs[p] = newIf(d, p);
  if (isSw(d)) { d.ifs.Vlan1 = newIf(d, 'Vlan1'); d.ifs.Vlan1.shutdown = true; }
  t.devices.push(d); return d;
}
const byId = (t, id) => t.devices.find(d => d.id === id);
function linkAt(t, id, n) { return t.links.find(l => (l.a === id && l.ai === n) || (l.b === id && l.bi === n)); }
function addLink(t, a, ai, b, bi) {
  if (a === b) return '同じ機器どうしはつなげません';
  if (linkAt(t, a, ai) || linkAt(t, b, bi)) return 'そのポートは使用中です';
  const l = { id: 'l' + (++t.seq), a, ai, b, bi }; t.links.push(l); return l;
}
function removeLink(t, id) { t.links = t.links.filter(l => l.id !== id); }
function removeDevice(t, id) { t.links = t.links.filter(l => l.a !== id && l.b !== id); t.devices = t.devices.filter(d => d.id !== id); }
function ports(t, id) {
  const d = byId(t, id); return TYPES[d.type].ports.map(p => { const l = linkAt(t, id, p); const peer = l ? byId(t, l.a === id ? l.b : l.a) : null; return { name: p, short: ab(p), peer: peer ? peer.hostname : null }; });
}
function ifKey(n) { const m = /^([A-Za-z]+)([\d/.]+)$/.exec(n) || [0, n, '']; const o = { Loopback: 0, GigabitEthernet: 1, eth: 1, Vlan: 2 }[m[1]]; return [o === undefined ? 3 : o, ...m[2].split(/[/.]/).map(Number)]; }
function sortIfs(a) { return a.sort((x, y) => { const A = ifKey(x), B = ifKey(y); for (let i = 0; i < Math.max(A.length, B.length); i++) { const p = A[i] === undefined ? -1 : A[i], q = B[i] === undefined ? -1 : B[i]; if (p !== q) return p - q; } return 0; }); }

// ---------- network state ----------
function compute(t) {
  const dev = new Map(t.devices.map(d => [d.id, d]));
  const LA = new Map();
  for (const l of t.links) { LA.set(l.a + '|' + l.ai, { peer: l.b, pif: l.bi }); LA.set(l.b + '|' + l.bi, { peer: l.a, pif: l.ai }); }
  const gi = (id, n) => { const d = dev.get(id); return d && d.ifs[n]; };
  const phys = (id, n) => { const i = gi(id, n); if (!i || i.shutdown) return false; const L = LA.get(id + '|' + n); if (!L) return false; const p = gi(L.peer, L.pif); return !!p && !p.shutdown; };
  const opMode = (id, n) => { const i = gi(id, n); if (!i.sw) return 'routed'; if (i.mode !== 'dynamic') return i.mode; const L = LA.get(id + '|' + n); if (L) { const p = gi(L.peer, L.pif); if (p && p.sw && p.mode === 'trunk') return 'trunk'; } return 'access'; };
  const par = new Map();
  const f = k => { if (!par.has(k)) par.set(k, k); let r = k; while (par.get(r) !== r) r = par.get(r); let c = k; while (par.get(c) !== r) { const nx = par.get(c); par.set(c, r); c = nx; } return r; };
  const u = (a, b) => { const x = f(a), y = f(b); if (x !== y) par.set(x, y); };
  const vlanUp = new Set(); const tags = new Map();
  const tagAdd = (id, n, v) => { const k = id + '|' + n; if (!tags.has(k)) tags.set(k, new Set()); tags.get(k).add(v); };
  const trunkV = (d, i) => Object.keys(d.vlans).map(Number).filter(v => !i.allowed || i.allowed.includes(v));
  for (const d of t.devices) {
    for (const [n, i] of Object.entries(d.ifs)) {
      if (!isPhys(n) || !phys(d.id, n)) continue;
      const P = 'P|' + d.id + '|' + n + '|';
      if (i.sw) {
        if (opMode(d.id, n) === 'access') { if (d.vlans[i.access] !== undefined) { u(P + 'u', 'V|' + d.id + '|' + i.access); vlanUp.add(d.id + '|' + i.access); } }
        else for (const v of trunkV(d, i)) { if (v === 1) u(P + 'u', 'V|' + d.id + '|1'); else { u(P + 't' + v, 'V|' + d.id + '|' + v); tagAdd(d.id, n, v); } vlanUp.add(d.id + '|' + v); }
      } else u(P + 'u', 'L|' + d.id + '|' + n);
    }
    if (d.type === 'router') for (const [n, i] of Object.entries(d.ifs)) {
      if (!n.includes('.') || i.shutdown || !i.encap) continue; const p = n.split('.')[0];
      if (!phys(d.id, p)) continue; u('P|' + d.id + '|' + p + '|t' + i.encap, 'L|' + d.id + '|' + n); tagAdd(d.id, p, i.encap);
    }
  }
  for (const l of t.links) {
    if (!phys(l.a, l.ai)) continue;
    u('P|' + l.a + '|' + l.ai + '|u', 'P|' + l.b + '|' + l.bi + '|u');
    const A = tags.get(l.a + '|' + l.ai), B = tags.get(l.b + '|' + l.bi);
    if (A && B) for (const v of A) if (B.has(v)) u('P|' + l.a + '|' + l.ai + '|t' + v, 'P|' + l.b + '|' + l.bi + '|t' + v);
  }
  const state = (d, n) => {
    const i = d.ifs[n]; if (!i) return ['down', 'down'];
    if (n.startsWith('Loopback')) return i.shutdown ? ['administratively down', 'down'] : ['up', 'up'];
    if (n.includes('.')) { const ps = state(d, n.split('.')[0]); if (ps[0] !== 'up') return ps; return i.shutdown ? ['administratively down', 'down'] : ps; }
    if (n.startsWith('Vlan')) { if (i.shutdown) return ['administratively down', 'down']; const v = +n.slice(4); return d.vlans[v] !== undefined && vlanUp.has(d.id + '|' + v) ? ['up', 'up'] : ['up', 'down']; }
    if (i.shutdown) return ['administratively down', 'down'];
    return phys(d.id, n) ? ['up', 'up'] : ['down', 'down'];
  };
  for (const d of t.devices) if (isSw(d)) for (const n of Object.keys(d.ifs)) if (n.startsWith('Vlan') && state(d, n)[1] === 'up') u('L|' + d.id + '|' + n, 'V|' + d.id + '|' + n.slice(4));
  const eps = [];
  for (const d of t.devices) for (const [n, i] of Object.entries(d.ifs)) {
    if (i.ip == null || i.sw || state(d, n)[1] !== 'up') continue;
    if (n.includes('.') && !i.encap) continue;
    eps.push({ dev: d.id, ifn: n, ip: i.ip, mask: i.mask, seg: n.startsWith('Loopback') ? 'LO|' + d.id + '|' + n : f('L|' + d.id + '|' + n) });
  }
  const net = { t, dev, eps, phys, opMode, state, rt: new Map(), ospf: null, LA };
  // connected
  for (const d of t.devices) {
    const R = [];
    for (const e of eps.filter(e => e.dev === d.id)) {
      R.push({ c: 'C', net: band(e.ip, e.mask), len: mlen(e.mask), ad: 0, m: 0, oif: e.ifn });
      if (d.type !== 'pc' && mlen(e.mask) < 32) R.push({ c: 'L', net: e.ip, len: 32, ad: 0, m: 0, oif: e.ifn });
    }
    net.rt.set(d.id, R);
  }
  net.ospf = ospf(net);
  for (const d of t.devices) {
    const R = net.rt.get(d.id);
    if (canRoute(d)) {
      for (const r of net.ospf.routes.get(d.id) || []) R.push(r);
      const pend = d.routes.slice();
      for (let pass = 0; pass < 4 && pend.length; pass++) {
        for (let k = pend.length - 1; k >= 0; k--) {
          const s = pend[k]; let ok = false, oif = null;
          if (s.nh != null) { const own = eps.some(e => e.dev === d.id && e.ip === s.nh); const r = lookupIn(R, s.nh); ok = !own && !!r && !(r.c === 'S' && r.net === s.net && r.len === mlen(s.mask)); }
          else { ok = state(d, s.oif)[1] === 'up'; oif = s.oif; }
          if (ok) { R.push({ c: 'S', net: s.net, len: mlen(s.mask), ad: s.ad || 1, m: 0, nh: s.nh, oif }); pend.splice(k, 1); }
        }
      }
    } else {
      const gw = d.type === 'pc' ? d.gw : d.gw;
      if (gw != null && R.some(r => r.c === 'C' && band(gw, lmask(r.len)) === r.net)) R.push({ c: 'S', net: 0, len: 0, ad: 1, m: 0, nh: gw, oif: null });
    }
    // best per prefix
    const best = new Map();
    for (const r of R) { const k = r.net + '/' + r.len; const b = best.get(k); if (!b || r.ad < b.ad || (r.ad === b.ad && r.m < b.m)) best.set(k, r); }
    net.rt.set(d.id, [...best.values()].sort((a, b) => a.net - b.net || a.len - b.len));
  }
  return net;
}
function lookupIn(R, ip) { let b = null; for (const r of R) if (band(ip, lmask(r.len)) === r.net && (!b || r.len > b.len)) b = r; return b; }

function rid(net, d) {
  if (d.ospf && d.ospf.rid != null) return d.ospf.rid;
  const mine = net.eps.filter(e => e.dev === d.id); const lo = mine.filter(e => e.ifn.startsWith('Loopback'));
  const c = (lo.length ? lo : mine).map(e => e.ip); return c.length ? Math.max(...c) : null;
}
function ospf(net) {
  const R = net.t.devices.filter(d => d.ospf && canRoute(d) && rid(net, d) != null);
  const info = new Map(), groups = new Map(), stubs = new Map();
  for (const d of R) {
    const list = [];
    for (const e of net.eps.filter(e => e.dev === d.id)) {
      const s = d.ospf.nets.find(s => band(e.ip, inv(s.wild)) === band(s.net, inv(s.wild)));
      if (!s) continue;
      const lo = e.ifn.startsWith('Loopback');
      list.push({ e, area: s.area, cost: d.ifs[e.ifn].cost || 1, passive: lo || d.ospf.passive.includes(e.ifn), lo });
    }
    info.set(d.id, list);
    stubs.set(d.id, list.map(o => o.lo ? { net: o.e.ip, len: 32, cost: o.cost } : { net: band(o.e.ip, o.e.mask), len: mlen(o.e.mask), cost: o.cost }));
    for (const o of list) if (!o.passive) { const k = o.e.seg + '|' + band(o.e.ip, o.e.mask) + '|' + o.e.mask + '|' + o.area; if (!groups.has(k)) groups.set(k, []); groups.get(k).push({ d, o, rid: rid(net, d) }); }
  }
  const adj = new Map(); const add = (a, b, c, x) => { if (!adj.has(a)) adj.set(a, []); adj.get(a).push({ to: b, c, x }); };
  const nbrs = new Map();
  for (const [k, g] of groups) {
    if (g.length < 2) continue;
    const N = 'N|' + k;
    for (const m of g) { add('R|' + m.d.id, N, m.o.cost, { oif: m.o.e.ifn }); add(N, 'R|' + m.d.id, 0, { ip: m.o.e.ip }); }
    const ord = g.slice().sort((a, b) => b.rid - a.rid); const role = m => m === ord[0] ? 'DR' : m === ord[1] ? 'BDR' : 'DROTHER';
    for (const me of g) for (const nb of g) {
      if (me === nb) continue; const rn = role(nb), rm = role(me);
      const st = rn !== 'DROTHER' ? 'FULL/' + rn : (rm !== 'DROTHER' ? 'FULL/DROTHER' : '2WAY/DROTHER');
      if (!nbrs.has(me.d.id)) nbrs.set(me.d.id, []);
      nbrs.get(me.d.id).push({ rid: nb.rid, ip: nb.o.e.ip, ifn: me.o.e.ifn, st });
    }
  }
  const routes = new Map();
  for (const root of R) {
    const s0 = 'R|' + root.id, dist = new Map([[s0, 0]]), hop = new Map([[s0, null]]), done = new Set();
    for (;;) {
      let u = null; for (const [k, v] of dist) if (!done.has(k) && (u === null || v < dist.get(u))) u = k;
      if (u === null) break; done.add(u);
      for (const e of adj.get(u) || []) {
        const nd = dist.get(u) + e.c; if (dist.has(e.to) && dist.get(e.to) <= nd) continue;
        dist.set(e.to, nd);
        let h; if (u === s0) h = { oif: e.x.oif, nh: null }; else { const hu = hop.get(u); h = hu.nh === null && u.startsWith('N|') ? { oif: hu.oif, nh: e.x.ip } : hu; }
        hop.set(e.to, h);
      }
    }
    const out = new Map();
    for (const [node, dd] of dist) {
      if (!node.startsWith('R|') || node === s0) continue; const h = hop.get(node); if (!h || h.nh == null) continue;
      for (const s of stubs.get(node.slice(2)) || []) { const k = s.net + '/' + s.len, c = dd + s.cost, o = out.get(k); if (!o || c < o.m) out.set(k, { c: 'O', net: s.net, len: s.len, ad: 110, m: c, nh: h.nh, oif: h.oif }); }
    }
    routes.set(root.id, [...out.values()]);
  }
  const rids = new Map(R.map(d => [d.id, rid(net, d)]));
  return { routes, nbrs, rids, info };
}

// ---------- forwarding ----------
function lookup(net, id, ip) { return lookupIn(net.rt.get(id) || [], ip); }
const owns = (net, id, ip) => net.eps.some(e => e.dev === id && e.ip === ip);
const segOf = (net, id, n) => { const e = net.eps.find(e => e.dev === id && e.ifn === n); return e && e.seg; };
function resolve(net, id, r, dst) {
  if (r.c === 'C' || r.c === 'L') return { oif: r.oif, nh: dst };
  if (r.nh == null) return { oif: r.oif, nh: dst, proxy: true };
  if (r.c === 'O') return { oif: r.oif, nh: r.nh };
  let nh = r.nh;
  for (let k = 0; k < 6; k++) {
    const q = lookup(net, id, nh); if (!q || q.c === 'L') return null;
    if (q.c === 'C') return { oif: q.oif, nh };
    if (q.c === 'O') return { oif: q.oif, nh: q.nh };
    if (q.nh == null) return { oif: q.oif, nh, proxy: true };
    nh = q.nh;
  }
  return null;
}
function arp(net, id, res, dst) {
  const seg = segOf(net, id, res.oif); if (!seg) return null;
  const ep = net.eps.find(e => e.seg === seg && e.ip === res.nh && e.dev !== id); if (ep) return ep;
  if (res.proxy) return net.eps.find(e => { if (e.seg !== seg || e.dev === id || !canRoute(net.dev.get(e.dev))) return false; const r = lookup(net, e.dev, dst); return r && r.oif !== e.ifn; }) || null;
  return null;
}
function walk(net, src, dst) {
  const hops = [], arps = []; let cur = src;
  for (let t = 0; t < 32; t++) {
    if (owns(net, cur, dst)) return { ok: true, hops, end: cur, arps };
    if (t > 0 && !canRoute(net.dev.get(cur))) return { ok: false, hops, fail: 'drop', at: cur };
    const r = lookup(net, cur, dst); const res = r && resolve(net, cur, r, dst);
    if (!res) return { ok: false, hops, fail: t === 0 ? 'noroute' : 'unreach', at: cur };
    const ep = arp(net, cur, res, dst);
    if (!ep) return { ok: false, hops, fail: 'arp', at: cur };
    arps.push(cur + '|' + ep.ip); hops.push({ dev: ep.dev, ip: ep.ip }); cur = ep.dev;
  }
  return { ok: false, hops, fail: 'ttl', at: cur };
}
function srcIp(net, id, dst) {
  if (owns(net, id, dst)) return dst;
  const r = lookup(net, id, dst); const res = r && resolve(net, id, r, dst); if (!res) return null;
  const e = net.eps.find(e => e.dev === id && e.ifn === res.oif); return e ? e.ip : null;
}
function ping(net, src, dst) {
  const sip = srcIp(net, src, dst);
  const fw = walk(net, src, dst);
  if (!fw.ok || sip == null) return { ok: false, fw, sip };
  const bk = walk(net, fw.end, sip);
  return { ok: bk.ok && bk.end === src, fw, bk, sip, arps: fw.arps.concat(bk.arps || []) };
}
function canReturn(net, from, fromIp, to) { const w = walk(net, from, to); return w.ok; }

// ---------- logs (link / protocol / OSPF changes) ----------
function snapshot(net) {
  const ifs = new Map(), nb = new Set();
  for (const d of net.t.devices) { if (d.type === 'pc') continue; for (const n of Object.keys(d.ifs)) ifs.set(d.id + '|' + n, net.state(d, n).join('/')); }
  for (const [id, list] of net.ospf.nbrs) for (const x of list) if (x.st.startsWith('FULL')) nb.add(id + '|' + x.ifn + '|' + x.rid);
  return { ifs, nb };
}
function stamp() { const d = new Date(); const M = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ')[d.getMonth()]; const z = (x, n = 2) => String(x).padStart(n, '0'); return `*${M} ${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}:${z(d.getSeconds())}.${z(d.getMilliseconds(), 3)}: `; }
function diffLogs(t, A, B) {
  const out = new Map(); const push = (id, s) => { if (!out.has(id)) out.set(id, []); out.get(id).push(stamp() + s); };
  for (const [k, v] of B.ifs) {
    const old = A.ifs.get(k) || 'down/down'; if (old === v) continue;
    const [id, n] = k.split('|'); const [s0, p0] = old.split('/'), [s1, p1] = v.split('/');
    if (s0 !== s1) push(id, s1 === 'administratively down' ? `%LINK-5-CHANGED: Interface ${n}, changed state to administratively down` : `%LINK-3-UPDOWN: Interface ${n}, changed state to ${s1}`);
    if (p0 !== p1) push(id, `%LINEPROTO-5-UPDOWN: Line protocol on Interface ${n}, changed state to ${p1}`);
  }
  const pid = id => { const d = byId(t, id); return d && d.ospf ? d.ospf.pid : 1; };
  for (const k of B.nb) if (!A.nb.has(k)) { const [id, n, r] = k.split('|'); push(id, `%OSPF-5-ADJCHG: Process ${pid(id)}, Nbr ${n2ip(+r)} on ${n} from LOADING to FULL, Loading Done`); }
  for (const k of A.nb) if (!B.nb.has(k)) { const [id, n, r] = k.split('|'); if (byId(t, id)) push(id, `%OSPF-5-ADJCHG: Process ${pid(id)}, Nbr ${n2ip(+r)} on ${n} from FULL to DOWN, Neighbor Down: Interface down or detached`); }
  return out;
}
function withLogs(t, fn) { const A = snapshot(compute(t)); const r = fn(); const B = snapshot(compute(t)); return { r, logs: diffLogs(t, A, B) }; }

// ---------- CLI ----------
const H = {
  enable: 'Turn on privileged commands', disable: 'Turn off privileged commands', configure: 'Enter configuration mode', terminal: 'Configure from the terminal',
  show: 'Show running system information', ping: 'Send echo messages', traceroute: 'Trace route to destination', exit: 'Exit from the current mode', end: 'Exit from configure mode',
  hostname: "Set system's network name", interface: 'Select an interface to configure', ip: 'Global IP configuration subcommands', route: 'Establish static routes / IP routing table',
  routing: 'Enable IP routing', 'default-gateway': 'Specify default gateway (if not routing IP)', router: 'Enable a routing process', ospf: 'Open Shortest Path First (OSPF)',
  vlan: 'VLAN commands', no: 'Negate a command or set its defaults', do: 'To run exec commands in config mode', address: 'Set the IP address of an interface',
  shutdown: 'Shutdown the selected interface', description: 'Interface specific description', switchport: 'Set switching mode characteristics', mode: 'Set trunking mode of the interface',
  access: 'Set access mode characteristics of the interface', trunk: 'Set trunking characteristics of the interface', allowed: 'Set allowed VLAN characteristics when interface is in trunking mode',
  encapsulation: 'Set encapsulation type for an interface', dot1q: 'IEEE 802.1Q Virtual LAN', cost: 'Interface cost', network: 'Enable routing on an IP network', area: 'Set the OSPF area ID',
  'router-id': 'router-id for this OSPF process', 'passive-interface': 'Suppress routing updates on an interface', name: 'Ascii name of the VLAN',
  'running-config': 'Current operating configuration', brief: 'Brief summary', vlan_s: 'VTP VLAN status', interfaces: 'Interface status and configuration', cdp: 'CDP information',
  neighbors: 'Neighbor entries', neighbor: 'Neighbor list', write: 'Write running configuration to memory', memory: 'Write to NV memory', copy: 'Copy from one file to another',
  'startup-config': 'Copy to startup configuration'
};
const PH = { ip: ['A.B.C.D', 'IP address'], mask: ['A.B.C.D', 'IP subnet mask'], wild: ['A.B.C.D', 'OSPF wild card bits'], num: ['<0-4294967295>', 'Number'], vlan: ['<1-4094>', 'VLAN ID'], word: ['WORD', 'Name'], line: ['LINE', 'Text'], vlist: ['WORD', 'VLAN IDs of the allowed VLANs (e.g. 10,20-30 / all)'], dist: ['<1-255>', 'Distance metric for this route'] };
function ifTypes(d, create) {
  const r = [['GigabitEthernet', 'GigabitEthernet IEEE 802.3z']];
  if (d.type === 'router' || d.type === 'l3sw') r.push(['Loopback', 'Loopback interface']);
  if (isSw(d)) r.push(['Vlan', 'Catalyst Vlans']);
  return r;
}
function parseIf(d, toks, i) {
  let s = toks[i], n = 1; if (!s) return null;
  if (/^[a-z-]+$/i.test(s) && toks[i + 1] && /^\d/.test(toks[i + 1])) { s += toks[i + 1]; n = 2; }
  const m = /^([a-z-]+)([\d/.]+)$/i.exec(s); if (!m) return null;
  const tp = m[1].toLowerCase(), num = m[2];
  const c = ifTypes(d).filter(([k]) => k.toLowerCase().startsWith(tp)); if (c.length !== 1) return null;
  const T = c[0][0];
  if (T === 'GigabitEthernet') { const [base, sub] = num.split('.'); if (!d.ifs['GigabitEthernet' + base] || !isPhys('GigabitEthernet' + base)) return null; if (sub !== undefined) { if (d.type !== 'router' || !/^\d+$/.test(sub) || +sub < 1) return null; return { val: 'GigabitEthernet' + base + '.' + (+sub), n }; } return { val: 'GigabitEthernet' + base, n }; }
  if (!/^\d+$/.test(num)) return null;
  if (T === 'Vlan' && (+num < 1 || +num > 4094)) return null;
  return { val: T + (+num), n };
}
function parseVlist(s) { if (s === 'all') return null; if (s === 'none') return []; if (!/^[\d,-]+$/.test(s)) return undefined; const r = new Set(); for (const p of s.split(',')) { if (!p) continue; const [a, b] = p.split('-').map(Number); if (!(a >= 1 && a <= 4094)) return undefined; const e = b === undefined ? a : b; if (!(e >= a && e <= 4094)) return undefined; for (let v = a; v <= e; v++) r.add(v); } return [...r].sort((x, y) => x - y); }
function vcomp(a) { const o = []; for (let i = 0; i < a.length; i++) { let j = i; while (j + 1 < a.length && a[j + 1] === a[j] + 1) j++; o.push(j > i + 1 ? a[i] + '-' + a[j] : (j === i + 1 ? a[i] + ',' + a[j] : '' + a[i])); i = j; } return o.join(','); }
function matchParam(type, d, toks, i) {
  const t = toks[i];
  switch (type) {
    case 'ip': case 'mask': case 'wild': return ip2n(t) != null ? { val: ip2n(t), n: 1 } : null;
    case 'num': return /^\d+$/.test(t) && +t <= 4294967295 ? { val: +t, n: 1 } : null;
    case 'dist': return /^\d+$/.test(t) && +t >= 1 && +t <= 255 ? { val: +t, n: 1 } : null;
    case 'vlan': return /^\d+$/.test(t) && +t >= 1 && +t <= 4094 ? { val: +t, n: 1 } : null;
    case 'word': return { val: t, n: 1 };
    case 'line': return { val: toks.slice(i).join(' '), n: toks.length - i };
    case 'if': return parseIf(d, toks, i);
    case 'ipif': return ip2n(t) != null ? { val: { ip: ip2n(t) }, n: 1 } : (r => r && { val: { oif: r.val }, n: r.n })(parseIf(d, toks, i));
    case 'vlist': return parseVlist(t.toLowerCase()) !== undefined ? { val: parseVlist(t.toLowerCase()), n: 1 } : null;
  }
  return null;
}
function build(list) {
  const root = { kw: new Map(), ps: [] };
  for (const [pat, fn] of list) {
    let node = root;
    for (const tok of pat.split(' ')) {
      if (tok[0] === '<') { const ty = tok.slice(1, -1); let p = node.ps.find(p => p.ty === ty); if (!p) { p = { ty, node: { kw: new Map(), ps: [] } }; node.ps.push(p); } node = p.node; }
      else { if (!node.kw.has(tok)) node.kw.set(tok, { kw: new Map(), ps: [] }); node = node.kw.get(tok); }
    }
    node.fn = fn;
  }
  return root;
}
function walkTree(root, d, toks) {
  let node = root; const args = []; let i = 0;
  while (i < toks.length) {
    const tl = toks[i].toLowerCase();
    let next = node.kw.get(tl);
    if (!next) { const c = [...node.kw.keys()].filter(k => k.toLowerCase().startsWith(tl)); if (c.length > 1 && !node.ps.some(p => matchParam(p.ty, d, toks, i) && p.ty !== 'word' && p.ty !== 'line')) return { err: 'amb', pos: i }; if (c.length === 1) next = node.kw.get(c[0]); }
    if (next) { node = next; i++; continue; }
    let ok = false;
    for (const p of node.ps) { const r = matchParam(p.ty, d, toks, i); if (r) { args.push(r.val); i += r.n; node = p.node; ok = true; break; } }
    if (!ok) return { err: 'inv', pos: i, node };
  }
  return { node, args };
}

const MODES = { exec: '>', priv: '#', config: '(config)#', if: '(config-if)#', subif: '(config-subif)#', router: '(config-router)#', vlan: '(config-vlan)#' };
function newSession() { return { mode: 'exec', ifn: null, vlan: null }; }
function prompt(d, s) { return d.type === 'pc' ? d.hostname + '> ' : d.hostname + MODES[s.mode]; }

function showCmds(priv, d) {
  const L = [['show ip interface brief', c => showIpIntBr(c)], ['show ip route', c => showIpRoute(c)], ['show cdp neighbors', c => showCdp(c)]];
  if (priv) L.push(['show running-config', c => runningConfig(c.d)]);
  if (d.type !== 'l2sw') L.push(['show ip ospf neighbor', c => showOspfNbr(c)]);
  if (isSw(d)) L.push(['show vlan brief', c => showVlan(c)], ['show interfaces trunk', c => showTrunk(c)]);
  return L;
}
const TREES = new Map();
function tree(d, mode) {
  const key = d.type + '|' + mode + (d.type === 'l3sw' ? '' : '');
  if (TREES.has(key)) return TREES.get(key);
  const L = [];
  const goEnd = c => { c.s.mode = 'priv'; c.log('%SYS-5-CONFIG_I: Configured from console by console'); };
  const doCmd = ['do <line>', (c, [line]) => { const tmp = { mode: 'priv' }; c.out.push(...runIOS(c.t, c.d, tmp, line)); }];
  const route = d.type !== 'l2sw', sw = isSw(d);
  if (mode === 'exec' || mode === 'priv') {
    L.push(['ping <ip>', (c, [ip]) => c.out.push(...iosPing(c, ip))], ['traceroute <ip>', (c, [ip]) => c.out.push(...iosTrace(c, ip))]);
    for (const [p, fn] of showCmds(mode === 'priv', d)) L.push([p, c => c.out.push(...fn(c))]);
    L.push(['exit', c => { c.s.mode = 'exec'; c.out.push('', d.hostname + ' con0 is now available', '', 'Press RETURN to get started.', ''); }]);
    if (mode === 'exec') L.push(['enable', c => { c.s.mode = 'priv'; }]);
    else L.push(['disable', c => { c.s.mode = 'exec'; }], ['configure terminal', c => { c.s.mode = 'config'; c.out.push('Enter configuration commands, one per line.  End with CNTL/Z.'); }],
      ['write memory', c => c.out.push('Building configuration...', '[OK]')], ['copy running-config startup-config', c => c.out.push('Destination filename [startup-config]? ', 'Building configuration...', '[OK]')]);
  } else {
    L.push(['end', goEnd], doCmd);
  }
  if (mode === 'config') {
    L.push(['exit', c => { c.s.mode = 'priv'; }],
      ['hostname <word>', (c, [w]) => { if (!/^[A-Za-z][\w-]{0,62}$/.test(w)) return c.out.push('% Hostname contains one or more illegal characters.'); c.d.hostname = w; }],
      ['interface <if>', (c, [n]) => enterIf(c, n)]);
    if (route) {
      L.push(['ip route <ip> <mask> <ipif>', (c, a) => ipRoute(c, a)], ['ip route <ip> <mask> <ipif> <dist>', (c, a) => ipRoute(c, a)],
        ['no ip route <ip> <mask>', (c, [n, m]) => { c.d.routes = c.d.routes.filter(r => !(r.net === n && r.mask === m)); }],
        ['no ip route <ip> <mask> <ipif>', (c, [n, m, x]) => { c.d.routes = c.d.routes.filter(r => !(r.net === n && r.mask === m && (x.ip != null ? r.nh === x.ip : r.oif === x.oif))); }],
        ['router ospf <num>', (c, [p]) => { if (p < 1 || p > 65535) return c.out.push('% Invalid input: process id is 1-65535'); if (c.d.ospf && c.d.ospf.pid !== p) return c.out.push('% This mini lab supports one OSPF process per device (current: ' + c.d.ospf.pid + ')'); if (!c.d.ospf) c.d.ospf = { pid: p, nets: [], rid: null, passive: [] }; c.s.mode = 'router'; }],
        ['no router ospf <num>', (c, [p]) => { if (c.d.ospf && c.d.ospf.pid === p) c.d.ospf = null; }]);
    }
    if (d.type === 'l3sw') L.push(['ip routing', c => { c.d.ipRouting = true; }], ['no ip routing', c => { c.d.ipRouting = false; }]);
    if (sw) {
      L.push(['ip default-gateway <ip>', (c, [g]) => { c.d.gw = g; }], ['no ip default-gateway', c => { c.d.gw = null; }],
        ['vlan <vlan>', (c, [v]) => { if (v >= 1002 && v <= 1005) return c.out.push('% Default VLAN ' + v + ' may not be modified.'); if (c.d.vlans[v] === undefined) c.d.vlans[v] = 'VLAN' + String(v).padStart(4, '0'); c.s.mode = 'vlan'; c.s.vlan = v; }],
        ['no vlan <vlan>', (c, [v]) => { if (v === 1) return c.out.push('%Default VLAN 1 may not be deleted.'); delete c.d.vlans[v]; }]);
    }
  }
  if (mode === 'if') {
    L.push(['exit', c => { c.s.mode = 'config'; }], ['interface <if>', (c, [n]) => enterIf(c, n)],
      ['shutdown', c => { cur(c).shutdown = true; }], ['no shutdown', c => { cur(c).shutdown = false; }],
      ['description <line>', (c, [t]) => { cur(c).desc = t; }], ['no description', c => { cur(c).desc = ''; }],
      ['ip address <ip> <mask>', (c, [ip, m]) => ipAddr(c, ip, m)], ['no ip address', c => { const i = cur(c); i.ip = i.mask = null; }]);
    if (route) L.push(['ip ospf cost <num>', (c, [v]) => { if (v < 1 || v > 65535) return c.out.push('% Invalid cost (1-65535)'); cur(c).cost = v; }], ['no ip ospf cost', c => { cur(c).cost = null; }]);
    if (d.type === 'router') L.push(['encapsulation dot1q <vlan>', (c, [v]) => { if (!c.s.ifn.includes('.')) return c.out.push('% Configuring encapsulation is only allowed on subinterfaces in this lab (e.g. interface Gi0/0.10)'); cur(c).encap = v; }]);
    if (sw) {
      const swOnly = fn => (c, a) => { const i = cur(c); if (!isPhys(c.s.ifn)) return c.out.push('% Invalid input: not a switch port'); if (!i.sw) return c.out.push('% Command rejected: ' + c.s.ifn + ' is not a switching port.'); fn(c, a, i); };
      L.push(['switchport mode access', swOnly((c, a, i) => { i.mode = 'access'; })], ['switchport mode trunk', swOnly((c, a, i) => { i.mode = 'trunk'; })],
        ['no switchport mode', swOnly((c, a, i) => { i.mode = 'dynamic'; })],
        ['switchport access vlan <vlan>', swOnly((c, [v], i) => { if (c.d.vlans[v] === undefined) { c.d.vlans[v] = 'VLAN' + String(v).padStart(4, '0'); c.out.push('% Access VLAN does not exist. Creating vlan ' + v); } i.access = v; })],
        ['no switchport access vlan', swOnly((c, a, i) => { i.access = 1; })],
        ['switchport trunk allowed vlan <vlist>', swOnly((c, [l], i) => { i.allowed = l; })]);
      if (d.type === 'l3sw') L.push(['no switchport', c => { const i = cur(c); if (!isPhys(c.s.ifn)) return c.out.push('% Invalid input'); i.sw = false; }], ['switchport', c => { const i = cur(c); if (!isPhys(c.s.ifn)) return c.out.push('% Invalid input'); i.sw = true; i.ip = i.mask = null; }]);
    }
  }
  if (mode === 'router') {
    L.push(['exit', c => { c.s.mode = 'config'; }],
      ['network <ip> <wild> area <num>', (c, [n, w, a]) => { const o = c.d.ospf; if (!o.nets.some(s => s.net === n && s.wild === w)) o.nets.push({ net: n, wild: w, area: a }); else o.nets.find(s => s.net === n && s.wild === w).area = a; }],
      ['no network <ip> <wild> area <num>', (c, [n, w]) => { c.d.ospf.nets = c.d.ospf.nets.filter(s => !(s.net === n && s.wild === w)); }],
      ['router-id <ip>', (c, [r]) => { c.d.ospf.rid = r; }], ['no router-id', c => { c.d.ospf.rid = null; }],
      ['passive-interface <if>', (c, [n]) => { if (!c.d.ospf.passive.includes(n)) c.d.ospf.passive.push(n); }],
      ['no passive-interface <if>', (c, [n]) => { c.d.ospf.passive = c.d.ospf.passive.filter(x => x !== n); }]);
  }
  if (mode === 'vlan') {
    L.push(['exit', c => { c.s.mode = 'config'; }], ['name <word>', (c, [w]) => { c.d.vlans[c.s.vlan] = w.slice(0, 32); }], ['vlan <vlan>', (c, [v]) => { if (c.d.vlans[v] === undefined) c.d.vlans[v] = 'VLAN' + String(v).padStart(4, '0'); c.s.vlan = v; }]);
  }
  const tr = build(L); TREES.set(key, tr); return tr;
}
const cur = c => c.d.ifs[c.s.ifn];
function enterIf(c, n) {
  const d = c.d;
  if (!d.ifs[n]) { d.ifs[n] = newIf(d, n); }
  c.s.ifn = n; c.s.mode = n.includes('.') ? 'subif' : 'if';
}
function ipAddr(c, ip, m) {
  const d = c.d, i = cur(c), n = c.s.ifn;
  if (i.sw) return c.out.push('% IP addresses may not be configured on L2 links.');
  if (n.includes('.') && !i.encap) return c.out.push('% Configuring IP routing on a LAN subinterface is only allowed if that', 'subinterface is already configured as part of an IEEE 802.10, IEEE 802.1Q,', 'or ISL vLAN.');
  const l = mlen(m); if (l < 0 || l === 0) return c.out.push('Bad mask 0x' + m.toString(16).toUpperCase() + ' for address ' + n2ip(ip));
  if (l < 31 && (band(ip, inv(m)) === 0 || band(ip, inv(m)) === inv(m))) return c.out.push('Bad mask /' + l + ' for address ' + n2ip(ip));
  for (const [on, o] of Object.entries(d.ifs)) {
    if (on === n || o.ip == null) continue; const sm = Math.min(l, mlen(o.mask)); const mm = lmask(sm);
    if (band(ip, mm) === band(o.ip, mm)) return c.out.push('% ' + n2ip(band(ip, m)) + ' overlaps with ' + on);
  }
  i.ip = ip; i.mask = m;
}
function ipRoute(c, [net, m, x, ad]) {
  const l = mlen(m); if (l < 0) return c.out.push('%Inconsistent address and mask');
  if (band(net, m) !== net) return c.out.push('%Inconsistent address and mask');
  if (x.oif && !c.d.ifs[x.oif]) return c.out.push('% Invalid interface');
  const r = { net, mask: m, nh: x.ip != null ? x.ip : null, oif: x.oif || null, ad: ad || 1 };
  c.d.routes = c.d.routes.filter(q => !(q.net === net && q.mask === m && q.nh === r.nh && q.oif === r.oif));
  c.d.routes.push(r);
}
function tokens(line) { const t = []; line.replace(/\S+/g, (m, o) => { t.push({ t: m, o }); return m; }); return t; }
function treeMode(s) { return s.mode === 'subif' ? 'if' : s.mode; }
function runIOS(t, d, s, line) {
  const out = [];
  let filt = null; const pm = /\s\|\s*(\S+)\s*(.*)$/.exec(line);
  if (pm) { line = line.slice(0, pm.index); filt = [pm[1].toLowerCase(), pm[2]]; }
  const tk = tokens(line); if (!tk.length) return out;
  const toks = tk.map(x => x.t);
  const w = walkTree(tree(d, treeMode(s)), d, toks);
  const pl = prompt(d, s).length;
  if (w.err === 'amb') { out.push('% Ambiguous command:  "' + line.trim() + '"'); return out; }
  if (w.err === 'inv') {
    if (w.pos === 0 && (s.mode === 'exec' || s.mode === 'priv')) { out.push('Translating "' + toks[0] + '"', '% Unknown command or computer name, or unable to find computer address'); return out; }
    out.push(' '.repeat(pl + tk[w.pos].o) + '^', "% Invalid input detected at '^' marker.", ''); return out;
  }
  if (!w.node.fn) { out.push('% Incomplete command.', ''); return out; }
  if (filt && toks[0].toLowerCase()[0] !== 's') { out.push(' '.repeat(pl + pm.index) + '^', "% Invalid input detected at '^' marker."); return out; }
  const c = { t, d, s, out: [], log: m => c.out.push(stamp() + m) };
  w.node.fn(c, w.args);
  let res = c.out;
  if (filt) {
    const [k, re] = filt; let rx; try { rx = new RegExp(re); } catch (e) { rx = { test: x => x.includes(re) }; }
    if ('include'.startsWith(k)) res = res.filter(x => rx.test(x));
    else if ('exclude'.startsWith(k)) res = res.filter(x => !rx.test(x));
    else if ('begin'.startsWith(k)) { const i = res.findIndex(x => rx.test(x)); res = i < 0 ? [] : res.slice(i); }
    else if ('section'.startsWith(k)) { const o = []; let on = false; for (const x of res) { if (/^\S/.test(x)) on = rx.test(x); if (on) o.push(x); } res = o; }
  }
  return out.concat(res);
}
function exec(t, d, s, line) {
  let out;
  const { logs } = withLogs(t, () => { out = d.type === 'pc' ? runPC(t, d, s, line) : runIOS(t, d, s, line); });
  return { out, logs };
}
function help(t, d, s, body) {
  if (d.type === 'pc') return PC_HELP.slice();
  const tk = tokens(body), toks = tk.map(x => x.t), ctx = body === '' || /\s$/.test(body);
  const tr = tree(d, treeMode(s));
  const w = walkTree(tr, d, ctx ? toks : toks.slice(0, -1));
  if (w.err) return w.err === 'amb' ? ['% Ambiguous command:  "' + body.trim() + '"'] : ['% Unrecognized command'];
  const node = w.node;
  if (!ctx) {
    const p = toks[toks.length - 1].toLowerCase(); const r = [...node.kw.keys()].filter(k => k.toLowerCase().startsWith(p));
    if (node.ps.some(x => x.ty === 'if' || x.ty === 'ipif')) for (const [k] of ifTypes(d)) if (k.toLowerCase().startsWith(p)) r.push(k);
    return r.length ? [r.join('  '), ''] : ['% Unrecognized command'];
  }
  const rows = [];
  for (const k of [...node.kw.keys()].sort()) rows.push([k, H[k === 'vlan' && toks[0] && 'show'.startsWith(toks[0].toLowerCase()) ? 'vlan_s' : k] || '']);
  for (const p of node.ps) { if (p.ty === 'if' || p.ty === 'ipif') { if (p.ty === 'ipif') rows.push(['A.B.C.D', "Forwarding router's address"]); for (const x of ifTypes(d)) rows.push(x); } else rows.push(PH[p.ty] || [p.ty, '']); }
  if (node.fn) rows.push(['<cr>', '']);
  const w0 = Math.max(...rows.map(r => r[0].length), 4);
  return rows.map(r => '  ' + pad(r[0], w0) + '  ' + r[1]).concat(['']);
}
function complete(t, d, s, line) {
  if (d.type === 'pc') { const m = /^(\S*)$/.exec(line); if (!m) return null; const c = PC_CMDS.filter(x => x.startsWith(m[1].toLowerCase())); return c.length === 1 ? c[0] + ' ' : null; }
  if (/\s$/.test(line) || !line) return null;
  const tk = tokens(line), toks = tk.map(x => x.t);
  const w = walkTree(tree(d, treeMode(s)), d, toks.slice(0, -1)); if (w.err) return null;
  const p = toks[toks.length - 1].toLowerCase(), last = tk[tk.length - 1];
  let c = [...w.node.kw.keys()].filter(k => k.toLowerCase().startsWith(p));
  if (!c.length && w.node.ps.some(x => x.ty === 'if' || x.ty === 'ipif')) {
    const m = /^([a-z-]+)(.*)$/i.exec(toks[toks.length - 1]);
    if (m) { const ty = ifTypes(d).filter(([k]) => k.toLowerCase().startsWith(m[1].toLowerCase())); if (ty.length === 1) return line.slice(0, last.o) + ty[0][0] + m[2]; }
    return null;
  }
  if (c.length !== 1) return null;
  return line.slice(0, last.o) + c[0] + ' ';
}

// ---------- show commands ----------
function showIpIntBr(c) {
  const net = compute(c.t), d = c.d;
  const o = ['Interface              IP-Address      OK? Method Status                Protocol'];
  for (const n of sortIfs(Object.keys(d.ifs))) { const i = d.ifs[n], [st, pr] = net.state(d, n); o.push(pad(n, 23) + pad(i.ip != null ? n2ip(i.ip) : 'unassigned', 16) + 'YES ' + pad(i.ip != null ? 'manual' : 'unset', 7) + pad(st, 22) + pr); }
  return o;
}
function age() { const s = Math.floor((Date.now() - T0) / 1000) + 61; const z = x => String(x).padStart(2, '0'); return z(Math.floor(s / 3600)) + ':' + z(Math.floor(s / 60) % 60) + ':' + z(s % 60); }
function showIpRoute(c) {
  const net = compute(c.t), d = c.d;
  if (!canRoute(d)) return [d.gw != null ? 'Default gateway is ' + n2ip(d.gw) : 'Default gateway is not set', '', 'Host               Gateway           Last Use    Total Uses  Interface', 'ICMP redirect cache is empty'];
  const o = ['Codes: L - local, C - connected, S - static, R - RIP, M - mobile, B - BGP', '       D - EIGRP, EX - EIGRP external, O - OSPF, IA - OSPF inter area ', '       N1 - OSPF NSSA external type 1, N2 - OSPF NSSA external type 2', '       E1 - OSPF external type 1, E2 - OSPF external type 2', '       i - IS-IS, su - IS-IS summary, L1 - IS-IS level-1, L2 - IS-IS level-2', '       ia - IS-IS inter area, * - candidate default, U - per-user static route', '       o - ODR, P - periodic downloaded static route, H - NHRP, l - LISP', '       + - replicated route, % - next hop override', ''];
  const rs = net.rt.get(d.id) || []; const def = rs.find(r => r.len === 0);
  o.push(def ? 'Gateway of last resort is ' + (def.nh != null ? n2ip(def.nh) : '0.0.0.0') + ' to network 0.0.0.0' : 'Gateway of last resort is not set', '');
  const cf = n => { const a = n >>> 24; return a < 128 ? 8 : a < 192 ? 16 : 24; };
  const line = (r, w) => { const code = r.c + (r.len === 0 ? '*' : ''); const p = pad(code, w) + n2ip(r.net) + '/' + r.len;
    if (r.c === 'C' || r.c === 'L' || (r.c === 'S' && r.nh == null)) return p + ' is directly connected, ' + r.oif;
    if (r.c === 'S') return p + ' [' + r.ad + '/0] via ' + n2ip(r.nh);
    return p + ' [110/' + r.m + '] via ' + n2ip(r.nh) + ', ' + age() + ', ' + r.oif; };
  const groups = new Map();
  for (const r of rs) { const cl = cf(r.net); if (r.len < cl) { groups.set('x' + r.net + '/' + r.len, [r]); continue; } const k = 'g' + band(r.net, lmask(cl)); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(r); }
  const keys = [...groups.keys()].sort((a, b) => groups.get(a)[0].net - groups.get(b)[0].net || groups.get(a)[0].len - groups.get(b)[0].len);
  for (const k of keys) {
    const g = groups.get(k), cl = cf(g[0].net);
    if (k[0] === 'x' || (g.length === 1 && g[0].len === cl)) { o.push(line(g[0], 6)); continue; }
    const ms = [...new Set(g.map(r => r.len))]; const cn = n2ip(band(g[0].net, lmask(cl)));
    o.push('      ' + (ms.length > 1 ? cn + '/' + cl + ' is variably subnetted, ' + g.length + ' subnets, ' + ms.length + ' masks' : cn + '/' + ms[0] + ' is subnetted, ' + g.length + ' subnets'));
    for (const r of g) o.push(line(r, 9));
  }
  return o;
}
function showCdp(c) {
  const net = compute(c.t), d = c.d;
  const o = ['Capability Codes: R - Router, T - Trans Bridge, B - Source Route Bridge', '                  S - Switch, H - Host, I - IGMP, r - Repeater, P - Phone,', '                  D - Remote, C - CVTA, M - Two-port Mac Relay', '', 'Device ID        Local Intrfce     Holdtme    Capability  Platform  Port ID'];
  let k = 0;
  for (const n of sortIfs(Object.keys(d.ifs).filter(isPhys))) {
    const L = net.LA.get(d.id + '|' + n); if (!L || !net.phys(d.id, n)) continue; const p = net.dev.get(L.peer); if (p.type === 'pc') continue;
    const g = x => x.replace('GigabitEthernet', 'Gig ');
    o.push(pad(p.hostname, 17) + pad(g(n), 18) + pad(String(120 + (k * 17) % 50), 11) + pad(TYPES[p.type].cap, 12) + pad(TYPES[p.type].model, 10) + g(L.pif)); k++;
  }
  o.push('', 'Total cdp entries displayed : ' + k); return o;
}
function showOspfNbr(c) {
  const net = compute(c.t), d = c.d; if (!d.ospf) return [];
  const o = ['', 'Neighbor ID     Pri   State           Dead Time   Address         Interface'];
  for (const x of net.ospf.nbrs.get(d.id) || []) o.push(pad(n2ip(x.rid), 16) + pad('1', 6) + pad(x.st, 16) + pad('00:00:3' + (x.rid % 10), 12) + pad(n2ip(x.ip), 16) + x.ifn);
  return o;
}
function showVlan(c) {
  const net = compute(c.t), d = c.d;
  const o = ['', 'VLAN Name                             Status    Ports', '---- -------------------------------- --------- -------------------------------'];
  const acc = n => d.ifs[n].sw && net.opMode(d.id, n) !== 'trunk';
  for (const v of Object.keys(d.vlans).map(Number).sort((a, b) => a - b)) {
    const ps = sortIfs(Object.keys(d.ifs).filter(n => isPhys(n) && acc(n) && d.ifs[n].access === v)).map(ab);
    const rows = []; for (let i = 0; i < ps.length; i += 4) rows.push(ps.slice(i, i + 4).join(', ') + (i + 4 < ps.length ? ',' : ''));
    o.push(pad(v, 5) + pad(d.vlans[v], 33) + pad('active', 10) + (rows[0] || ''));
    for (const r of rows.slice(1)) o.push(' '.repeat(48) + r);
  }
  o.push('1002 fddi-default                     act/unsup ', '1003 token-ring-default               act/unsup ', '1004 fddinet-default                  act/unsup ', '1005 trnet-default                    act/unsup ');
  return o;
}
function showTrunk(c) {
  const net = compute(c.t), d = c.d;
  const tp = sortIfs(Object.keys(d.ifs).filter(n => isPhys(n) && d.ifs[n].sw && net.opMode(d.id, n) === 'trunk' && net.phys(d.id, n)));
  if (!tp.length) return [];
  const all = Object.keys(d.vlans).map(Number).sort((a, b) => a - b);
  const o = ['', 'Port        Mode             Encapsulation  Status        Native vlan'];
  for (const n of tp) o.push(pad(ab(n), 12) + pad(d.ifs[n].mode === 'trunk' ? 'on' : 'auto', 17) + pad('802.1q', 15) + pad('trunking', 14) + '1');
  o.push('', 'Port        Vlans allowed on trunk'); for (const n of tp) o.push(pad(ab(n), 12) + (d.ifs[n].allowed ? vcomp(d.ifs[n].allowed) || 'none' : '1-4094'));
  const act = n => vcomp(all.filter(v => !d.ifs[n].allowed || d.ifs[n].allowed.includes(v))) || 'none';
  o.push('', 'Port        Vlans allowed and active in management domain'); for (const n of tp) o.push(pad(ab(n), 12) + act(n));
  o.push('', 'Port        Vlans in spanning tree forwarding state and not pruned'); for (const n of tp) o.push(pad(ab(n), 12) + act(n));
  return o;
}
function runningConfig(d) {
  const o = ['Building configuration...', '', 'Current configuration : ' + (900 + Object.keys(d.ifs).length * 61) + ' bytes', '!', 'version ' + (d.type === 'router' ? '15.9' : d.type === 'l3sw' ? '17.9' : '15.2'), 'no service password-encryption', '!', 'hostname ' + d.hostname, '!'];
  if (isSw(d)) { o.push('vtp mode transparent', '!'); for (const v of Object.keys(d.vlans).map(Number).sort((a, b) => a - b)) { if (v === 1) continue; o.push('vlan ' + v, ' name ' + d.vlans[v], '!'); } }
  if (d.type === 'l3sw' && !d.ipRouting) o.push('no ip routing', '!'); else if (d.type === 'l3sw') o.push('ip routing', '!');
  for (const n of sortIfs(Object.keys(d.ifs))) {
    const i = d.ifs[n]; o.push('interface ' + n);
    if (i.desc) o.push(' description ' + i.desc);
    if (n.includes('.') && i.encap) o.push(' encapsulation dot1Q ' + i.encap);
    if (i.sw) {
      if (i.access !== 1) o.push(' switchport access vlan ' + i.access);
      if (i.allowed) o.push(' switchport trunk allowed vlan ' + (vcomp(i.allowed) || 'none'));
      if (i.mode !== 'dynamic') o.push(' switchport mode ' + i.mode);
    } else {
      if (d.type === 'l3sw' && isPhys(n)) o.push(' no switchport');
      o.push(i.ip != null ? ' ip address ' + n2ip(i.ip) + ' ' + n2ip(i.mask) : ' no ip address');
      if (i.cost) o.push(' ip ospf cost ' + i.cost);
    }
    if (i.shutdown) o.push(' shutdown');
    o.push('!');
  }
  if (d.ospf) { o.push('router ospf ' + d.ospf.pid); if (d.ospf.rid != null) o.push(' router-id ' + n2ip(d.ospf.rid)); for (const p of d.ospf.passive) o.push(' passive-interface ' + p); for (const s of d.ospf.nets) o.push(' network ' + n2ip(s.net) + ' ' + n2ip(s.wild) + ' area ' + s.area); o.push('!'); }
  if (d.gw != null && isSw(d)) o.push('ip default-gateway ' + n2ip(d.gw));
  for (const r of d.routes) o.push('ip route ' + n2ip(r.net) + ' ' + n2ip(r.mask) + ' ' + (r.nh != null ? n2ip(r.nh) : r.oif) + (r.ad > 1 ? ' ' + r.ad : ''));
  o.push('!', 'line con 0', ' logging synchronous', 'line vty 0 4', ' login', '!', 'end');
  return o;
}
const ms = () => (Math.random() < 0.6 ? 1 : 2);
function iosPing(c, dst) {
  const net = compute(c.t), r = ping(net, c.d.id, dst), C = c.t._arp || (c.t._arp = new Set());
  const o = ['Type escape sequence to abort.', 'Sending 5, 100-byte ICMP Echos to ' + n2ip(dst) + ', timeout is 2 seconds:'];
  if (r.ok) { const miss = r.arps.some(k => !C.has(k)); r.arps.forEach(k => C.add(k)); o.push(miss ? '.!!!!' : '!!!!!', 'Success rate is ' + (miss ? 80 : 100) + ' percent (' + (miss ? 4 : 5) + '/5), round-trip min/avg/max = 1/1/' + (1 + ms()) + ' ms'); }
  else if (r.fw.fail === 'unreach' && r.fw.at !== c.d.id && canReturn(net, r.fw.at, null, r.sip)) o.push('U.U.U', 'Success rate is 0 percent (0/5)');
  else o.push('.....', 'Success rate is 0 percent (0/5)');
  return o;
}
function traceLines(net, src, dst, sip, fmt) {
  const w = walk(net, src, dst), o = [];
  w.hops.forEach((h, k) => {
    const last = w.ok && k === w.hops.length - 1;
    const back = sip != null && canReturn(net, h.dev, h.ip, sip);
    o.push(fmt(k + 1, back ? n2ip(h.ip) : null, last));
  });
  let n = w.hops.length;
  if (!w.ok) {
    if (w.fail === 'unreach' && w.hops.length && sip != null && canReturn(net, w.at, null, sip)) o.push(fmt(++n, n2ip(w.hops[w.hops.length - 1].ip), 'unreach'));
    else for (let k = 0; k < 3; k++) o.push(fmt(++n, null, false));
  }
  return o;
}
function iosTrace(c, dst) {
  const net = compute(c.t); const sip = srcIp(net, c.d.id, dst);
  const o = ['Type escape sequence to abort.', 'Tracing the route to ' + n2ip(dst), 'VRF info: (vrf in name/id, vrf out name/id)'];
  return o.concat(traceLines(net, c.d.id, dst, sip, (k, ip, x) => String(k).padStart(3) + ' ' + (ip ? ip + (x === 'unreach' ? ' !H  !H  !H' : ' ' + ms() + ' msec ' + ms() + ' msec ' + ms() + ' msec') : '*  *  *')));
}

// ---------- PC (VPCS style) ----------
const PC_CMDS = ['ip', 'show', 'ping', 'trace', 'clear', 'set', 'help'];
const PC_HELP = ['', '?                        Print help', 'ip ADDRESS/LEN [GATEWAY]  Configure the IP address (e.g. ip 192.168.1.10/24 192.168.1.1)', 'ip ADDRESS MASK [GATEWAY] Same, with a dotted mask', 'show [ip]                Print the IP settings', 'ping ADDRESS             Ping the host', 'trace ADDRESS            Print the route to the host', 'clear ip                 Clear the IP settings', 'set pcname NAME          Change the PC name', ''];
function runPC(t, d, s, line) {
  const a = line.trim().split(/\s+/).filter(Boolean); if (!a.length) return [];
  const c0 = a[0].toLowerCase(), m = PC_CMDS.filter(x => x.startsWith(c0)), i = d.ifs.eth0;
  const cmd = c0 === '?' ? 'help' : (m.length === 1 ? m[0] : (PC_CMDS.includes(c0) ? c0 : null));
  if (!cmd) return ['Bad command: "' + line.trim() + '". Use ? for help.'];
  if (cmd === 'help') return PC_HELP.slice();
  if (cmd === 'show') return ['', 'NAME        : ' + d.hostname + '[1]', 'IP/MASK     : ' + (i.ip != null ? n2ip(i.ip) + '/' + mlen(i.mask) : '0.0.0.0/0'), 'GATEWAY     : ' + (d.gw != null ? n2ip(d.gw) : '0.0.0.0'), 'DNS         : ', 'MAC         : 00:50:79:66:68:' + d.id.replace(/\D/g, '').padStart(2, '0').slice(-2), 'MTU         : 1500', ''];
  if (cmd === 'clear') { i.ip = i.mask = null; d.gw = null; return ['IPv4 address/mask, gateway, DNS, and DHCP cleared']; }
  if (cmd === 'set') { if ((a[1] || '').toLowerCase().startsWith('pc') && a[2] && /^[A-Za-z][\w-]{0,23}$/.test(a[2])) { d.hostname = a[2]; return []; } return ['Usage: set pcname NAME']; }
  if (cmd === 'ip') {
    let ip, mask, gw = null; const p = a[1] || '';
    if (p.includes('/')) { const [x, l] = p.split('/'); ip = ip2n(x); mask = /^\d+$/.test(l) && +l >= 1 && +l <= 32 ? lmask(+l) : null; gw = a[2] ? ip2n(a[2]) : null; if (a[2] && gw == null) return ['Invalid gateway']; }
    else { ip = ip2n(p); const q = a[2]; if (q && /^\d{1,2}$/.test(q)) mask = lmask(+q); else if (q && ip2n(q) != null && a[3] && /^\d{1,2}$/.test(a[3])) { gw = ip2n(q); mask = lmask(+a[3]); } else if (q && ip2n(q) != null && mlen(ip2n(q)) > 0) { mask = ip2n(q); if (a[3]) { gw = ip2n(a[3]); if (gw == null) return ['Invalid gateway']; } } else if (!q) mask = lmask(24); }
    if (ip == null || mask == null || mlen(mask) < 1) return ['Invalid address'];
    if (gw != null && band(gw, mask) !== band(ip, mask)) return ['Invalid gateway: not in the same subnet'];
    i.ip = ip; i.mask = mask; d.gw = gw;
    return ['Checking for duplicate address...', d.hostname + ' : ' + n2ip(ip) + ' ' + n2ip(mask) + (gw != null ? ' gateway ' + n2ip(gw) : ''), ''];
  }
  const dst = ip2n(a[1] || ''); if (dst == null) return ['Invalid address'];
  const net = compute(t); const ttl0 = id => net.dev.get(id).type === 'pc' ? 64 : 255;
  if (cmd === 'ping') {
    if (i.ip == null) return ['host (' + n2ip(dst) + ') not reachable'];
    const r = ping(net, d.id, dst);
    if (r.ok) { const ttl = ttl0(r.fw.end) - Math.max(0, r.bk.hops.length - 1); const o = []; for (let k = 1; k <= 5; k++) o.push('84 bytes from ' + n2ip(dst) + ' icmp_seq=' + k + ' ttl=' + ttl + ' time=' + (0.4 + Math.random() * 1.8).toFixed(3) + ' ms'); return o.concat(['']); }
    if (r.fw.fail === 'noroute' || (r.fw.fail === 'arp' && r.fw.at === d.id)) return ['host (' + (r.fw.fail === 'arp' && d.gw != null && band(dst, i.mask) !== band(i.ip, i.mask) ? n2ip(d.gw) : n2ip(dst)) + ') not reachable', ''];
    if (r.fw.fail === 'unreach' && r.fw.hops.length && canReturn(net, r.fw.at, null, i.ip)) { const h = n2ip(r.fw.hops[r.fw.hops.length - 1].ip); const o = []; for (let k = 1; k <= 5; k++) o.push('*' + h + ' icmp_seq=' + k + ' ttl=255 time=' + (0.5 + Math.random()).toFixed(3) + ' ms (ICMP type:3, code:1, Destination host unreachable)'); return o.concat(['']); }
    const o = []; for (let k = 1; k <= 5; k++) o.push(n2ip(dst) + ' icmp_seq=' + k + ' timeout'); return o.concat(['']);
  }
  if (cmd === 'trace') {
    const o = ['trace to ' + n2ip(dst) + ', 8 hops max, press Ctrl+C to stop'];
    if (i.ip == null) return o.concat(['host (' + n2ip(dst) + ') not reachable']);
    const t3 = () => (0.3 + Math.random() * 1.5).toFixed(3) + ' ms';
    return o.concat(traceLines(net, d.id, dst, i.ip, (k, ip, x) => ' ' + k + '   ' + (ip ? (x === true ? '*' + ip + '   ' + t3() + ' (ICMP type:3, code:3, Destination port unreachable)' : x === 'unreach' ? '*' + ip + '   ' + t3() + ' (ICMP type:3, code:1, Destination host unreachable)' : ip + '   ' + t3() + '  ' + t3() + '  ' + t3()) : '*  *  *')), ['']);
  }
  return [];
}

// ---------- labs ----------
function cfgIf(d, n, ip, mask) { const i = d.ifs[n] || (d.ifs[n] = newIf(d, n)); i.ip = ip2n(ip); i.mask = ip2n(mask); i.shutdown = false; }
function pcIp(d, ip, len, gw) { d.ifs.eth0.ip = ip2n(ip); d.ifs.eth0.mask = lmask(len); d.gw = gw ? ip2n(gw) : null; }
const LABS = [
  { id: 'static', title: '静的ルートで2つのLANをつなぐ', level: '入門',
    goal: ['PC1 から PC2 へ ping を通す', 'ルータの IP と PC の設定は済んでいます。足りないのは経路だけです', 'R1 で show ip route を見て、192.168.2.0/24 が無いことを確かめてから始めます'],
    build() { const t = newTopo(); const p1 = addDevice(t, 'pc', 110, 330, 'PC1'), r1 = addDevice(t, 'router', 370, 330, 'R1'), r2 = addDevice(t, 'router', 630, 330, 'R2'), p2 = addDevice(t, 'pc', 890, 330, 'PC2');
      addLink(t, p1.id, 'eth0', r1.id, 'GigabitEthernet0/1'); addLink(t, r1.id, 'GigabitEthernet0/0', r2.id, 'GigabitEthernet0/0'); addLink(t, r2.id, 'GigabitEthernet0/1', p2.id, 'eth0');
      cfgIf(r1, 'GigabitEthernet0/1', '192.168.1.1', '255.255.255.0'); cfgIf(r1, 'GigabitEthernet0/0', '10.0.12.1', '255.255.255.252');
      cfgIf(r2, 'GigabitEthernet0/0', '10.0.12.2', '255.255.255.252'); cfgIf(r2, 'GigabitEthernet0/1', '192.168.2.1', '255.255.255.0');
      pcIp(p1, '192.168.1.10', 24, '192.168.1.1'); pcIp(p2, '192.168.2.10', 24, '192.168.2.1'); return t; },
    answer: [['R1', ['configure terminal', 'ip route 192.168.2.0 255.255.255.0 10.0.12.2', 'end']], ['R2', ['configure terminal', 'ip route 192.168.1.0 255.255.255.0 10.0.12.1', 'end']], ['PC1', ['ping 192.168.2.10']]] },
  { id: 'ospf', title: 'OSPF の三角形と迂回', level: '中級',
    goal: ['3台のルータで OSPF（area 0）を動かし、ループバックどうしで ping を通す', 'show ip ospf neighbor で隣接が FULL になるのを確かめる', 'R1 の Gi0/0 を shutdown して、R1 から 2.2.2.2 への経路が R3 経由に変わるのを見る'],
    build() { const t = newTopo(); const r1 = addDevice(t, 'router', 500, 130, 'R1'), r2 = addDevice(t, 'router', 230, 470, 'R2'), r3 = addDevice(t, 'router', 770, 470, 'R3');
      addLink(t, r1.id, 'GigabitEthernet0/0', r2.id, 'GigabitEthernet0/0'); addLink(t, r2.id, 'GigabitEthernet0/1', r3.id, 'GigabitEthernet0/1'); addLink(t, r1.id, 'GigabitEthernet0/2', r3.id, 'GigabitEthernet0/2');
      cfgIf(r1, 'GigabitEthernet0/0', '10.0.12.1', '255.255.255.0'); cfgIf(r1, 'GigabitEthernet0/2', '10.0.13.1', '255.255.255.0'); cfgIf(r1, 'Loopback0', '1.1.1.1', '255.255.255.255');
      cfgIf(r2, 'GigabitEthernet0/0', '10.0.12.2', '255.255.255.0'); cfgIf(r2, 'GigabitEthernet0/1', '10.0.23.2', '255.255.255.0'); cfgIf(r2, 'Loopback0', '2.2.2.2', '255.255.255.255');
      cfgIf(r3, 'GigabitEthernet0/1', '10.0.23.3', '255.255.255.0'); cfgIf(r3, 'GigabitEthernet0/2', '10.0.13.3', '255.255.255.0'); cfgIf(r3, 'Loopback0', '3.3.3.3', '255.255.255.255'); return t; },
    answer: [['R1', ['configure terminal', 'router ospf 1', 'network 10.0.0.0 0.255.255.255 area 0', 'network 1.1.1.1 0.0.0.0 area 0', 'end']], ['R2', ['configure terminal', 'router ospf 1', 'network 10.0.0.0 0.255.255.255 area 0', 'network 2.2.2.2 0.0.0.0 area 0', 'end']], ['R3', ['configure terminal', 'router ospf 1', 'network 10.0.0.0 0.255.255.255 area 0', 'network 3.3.3.3 0.0.0.0 area 0', 'end']], ['R1', ['show ip ospf neighbor', 'ping 2.2.2.2']]] },
  { id: 'vlan', title: 'VLAN と L3 スイッチでのルーティング', level: '中級',
    goal: ['PC1（VLAN10）から PC2（VLAN20）へ ping を通す', 'SW1（L3）は SVI とトランクの設定済み。SW2（L2）は買ってきたままの状態です', 'SW2 で VLAN を作り、PC をつないだポートを割り当て、上りをトランクにします'],
    build() { const t = newTopo(); const s1 = addDevice(t, 'l3sw', 500, 120, 'SW1'), s2 = addDevice(t, 'l2sw', 500, 330, 'SW2'), p1 = addDevice(t, 'pc', 270, 520, 'PC1'), p2 = addDevice(t, 'pc', 730, 520, 'PC2');
      addLink(t, s1.id, 'GigabitEthernet1/0/1', s2.id, 'GigabitEthernet0/1'); addLink(t, s2.id, 'GigabitEthernet0/2', p1.id, 'eth0'); addLink(t, s2.id, 'GigabitEthernet0/3', p2.id, 'eth0');
      s1.vlans[10] = 'SALES'; s1.vlans[20] = 'DEV'; s1.ifs['GigabitEthernet1/0/1'].mode = 'trunk'; s1.ifs['GigabitEthernet1/0/1'].allowed = [1, 10, 20];
      cfgIf(s1, 'Vlan10', '192.168.10.1', '255.255.255.0'); cfgIf(s1, 'Vlan20', '192.168.20.1', '255.255.255.0');
      pcIp(p1, '192.168.10.10', 24, '192.168.10.1'); pcIp(p2, '192.168.20.10', 24, '192.168.20.1'); return t; },
    answer: [['SW2', ['configure terminal', 'vlan 10', 'name SALES', 'vlan 20', 'name DEV', 'exit', 'interface gi0/2', 'switchport mode access', 'switchport access vlan 10', 'interface gi0/3', 'switchport mode access', 'switchport access vlan 20', 'interface gi0/1', 'switchport mode trunk', 'end', 'show vlan brief']], ['PC1', ['ping 192.168.20.10']]] }
];
function runScript(t, name, cmds) {
  const d = t.devices.find(x => x.hostname === name); if (!d) return { out: [], logs: new Map() };
  const s = newSession(); const out = []; const logs = new Map();
  if (d.type !== 'pc') { s.mode = 'priv'; }
  for (const c of cmds) { out.push(prompt(d, s) + c); const r = exec(t, d, s, c); out.push(...r.out); for (const [k, v] of r.logs) { if (!logs.has(k)) logs.set(k, []); logs.get(k).push(...v); } }
  return { out, logs, dev: d, s };
}
function serialize(t) { return JSON.stringify({ v: 1, devices: t.devices, links: t.links, seq: t.seq }); }
function deserialize(s) {
  const o = typeof s === 'string' ? JSON.parse(s) : s;
  if (!o || !Array.isArray(o.devices) || !Array.isArray(o.links)) throw new Error('形式が違います');
  const t = { devices: [], links: [], seq: +o.seq || 0 };
  for (const d of o.devices) { if (!TYPES[d.type] || typeof d.id !== 'string') throw new Error('機器の種類が不明です'); const n = { id: d.id, type: d.type, x: +d.x || 100, y: +d.y || 100, hostname: String(d.hostname || 'X').slice(0, 63), ifs: {}, vlans: {}, routes: Array.isArray(d.routes) ? d.routes : [], ospf: d.ospf || null, ipRouting: d.ipRouting !== false, gw: d.gw == null ? null : +d.gw };
    for (const p of TYPES[d.type].ports) n.ifs[p] = newIf(n, p);
    for (const [k, v] of Object.entries(d.ifs || {})) n.ifs[k] = Object.assign(newIf(n, k), v);
    for (const [k, v] of Object.entries(d.vlans || {})) n.vlans[+k] = String(v);
    if (d.type === 'l2sw') n.ipRouting = false;
    t.devices.push(n); }
  for (const l of o.links) if (byId(t, l.a) && byId(t, l.b) && t.devices.length) t.links.push({ id: String(l.id), a: l.a, ai: l.ai, b: l.b, bi: l.bi });
  for (const x of t.devices.concat(t.links)) { const m = /\d+$/.exec(x.id); if (m) t.seq = Math.max(t.seq, +m[0]); }
  return t;
}
const API = { TYPES, LABS, newTopo, addDevice, addLink, removeLink, removeDevice, ports, byId, compute, newSession, prompt, exec, help, complete, withLogs, runScript, serialize, deserialize, ab, ip2n, n2ip, ping, walk, isSw };
if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.MiniEve = API;
})(typeof window !== 'undefined' ? window : globalThis);

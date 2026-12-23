import { world, system } from '@minecraft/server';
import * as gt from '@minecraft/server-gametest';
const L = (...a) => console.warn('[T]', ...a);
let P;
const dim = () => world.getDimension('overworld');
const sc = (o, h) => { try { const ob = world.scoreboard.getObjective(o); if (!ob) return 'noobj'; const pp = ob.getParticipants().find((x) => x.displayName === h); return pp ? ob.getScore(pp) : 'none'; } catch (e) { return 'err ' + e; } };
system.afterEvents.scriptEventReceive.subscribe((ev) => {
  const a = ev.message.trim().split(/\s+/); const c = ev.id.split(':')[1]; const n = a.map(Number);
  try {
    if (c === 'spawn') { P = gt.spawnSimulatedPlayer({ dimension: dim(), x: n[0], y: n[1], z: n[2] }, 'Tester', 1); L('spawned'); }
    else if (c === 'tp') { P.teleport({ x: n[0], y: n[1], z: n[2] }); L('tp'); }
    else if (c === 'info') {
      L('pos', JSON.stringify(P.location), 'start', sc('start', 'start'), 'gpg', sc('gpg', 'gpg'), 'one', sc('1', '1'));
      L('done', (world.getDynamicProperty('stephen:done') || '').length, 'ta', world.getDynamicProperty('stephen:v4ta'));
      const cnt = {}; for (const e of dim().getEntities()) cnt[e.typeId] = (cnt[e.typeId] || 0) + 1; L('ents', JSON.stringify(cnt));
    }
    else if (c === 'block') { const b = dim().getBlock({ x: n[0], y: n[1], z: n[2] }); L('block', b.typeId, JSON.stringify(b.permutation.getAllStates())); }
    else if (c === 'look') { P.lookAtLocation({ x: n[0], y: n[1], z: n[2] }); system.runTimeout(() => {
      const ds = dim().getEntities({ type: 'stephen:display', location: P.location, maxDistance: 8 });
      L('look', ds.map((e) => `${e.nameTag || '-'}:${e.getProperty('stephen:item')}:${e.getProperty('stephen:look')}@${e.location.x.toFixed(1)},${e.location.y.toFixed(1)},${e.location.z.toFixed(1)}`).join(' | '));
    }, 10); }
    else if (c === 'press') { const ok = P.interactWithBlock({ x: n[0], y: n[1], z: n[2] }, n[3] ?? 1); L('press', ok); }
    else if (c === 'use') { const ds = dim().getEntities({ location: { x: n[0], y: n[1], z: n[2] }, maxDistance: 1.5 }); const e = ds.find((x) => x.typeId !== 'minecraft:player'); L('use', e && e.typeId, e && P.interactWithEntity(e)); }
    else if (c === 'near') { const ds = dim().getEntities({ location: { x: n[0], y: n[1], z: n[2] }, maxDistance: n[3] || 4 }); L('near', ds.map((e) => `${e.typeId}:${e.nameTag}:${[...e.getTags()].join('/')}@${e.location.x.toFixed(2)},${e.location.y.toFixed(2)},${e.location.z.toFixed(2)} r${e.getRotation().y.toFixed(0)}`).join(' | ')); }
    else if (c === 'hex') { const t = a[0].match(/../g).map((h) => String.fromCharCode(parseInt(h, 16))).join(''); const s = decodeURIComponent(escape(t)); const r = dim().runCommand(s); L('hex', s.slice(0, 80), r.successCount); }
    else if (c === 'ent') { for (const e of dim().getEntities({ type: 'stephen:' + a[0] })) { let fr = 'x'; try { fr = world.scoreboard.getObjective('frot').getScore(e); } catch {} L('ent', e.nameTag, JSON.stringify(e.location), 'frot', fr, 'rot', e.getProperty('stephen:rot')); } }
    else if (c === 'probe') { const d = dim(); L('probe', typeof d.getLightLevel, typeof d.getSkyLightLevel, P && typeof P.inputPermissions, P && P.inputPermissions && typeof P.inputPermissions.setPermissionCategory); try { L('light', d.getLightLevel({x:n[0],y:n[1],z:n[2]}), d.getSkyLightLevel({x:n[0],y:n[1],z:n[2]})); } catch (e) { L('lerr', String(e)); } }
    else if (c === 'cmd') { const r = dim().runCommand(ev.message); L('cmd', r.successCount); }
  } catch (e) { L('ERR', c, String(e)); }
});
L('test pack loaded');

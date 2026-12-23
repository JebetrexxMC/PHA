// Stephen's Case - Bedrock port v4 additions
// - keeps the command-block machinery loaded while the player is teleported away (Java spawn chunks)
// - stephen:remove: Java `kill` of map entities without the Bedrock death smoke
// - places converted Java decor blocks, invisible-sign text and door latches
// - thin orange outline on the item display the crosshair points at
import { world, system, BlockPermutation, CommandPermissionLevel, CustomCommandParamType, CustomCommandStatus } from '@minecraft/server';
import { V4 } from './v4data.js';

const P = (n) => `stephen:${n}`;
const safe = (fn) => { try { return fn(); } catch (e) { console.warn('[stephen v4]', String(e)); } };

// ------------------------------------------------------------------ custom command + block component
system.beforeEvents.startup.subscribe((ev) => {
  const r = ev.customCommandRegistry;
  r.registerCommand({ name: P('remove'), description: 'Java /kill for map entities (no death smoke)',
    permissionLevel: CommandPermissionLevel.GameDirectors,
    mandatoryParameters: [{ type: CustomCommandParamType.EntitySelector, name: 'targets' }] },
  (o, targets) => {
    const list = (targets || []).filter((e) => e && e.typeId !== 'minecraft:player');
    const players = (targets || []).filter((e) => e && e.typeId === 'minecraft:player');
    if (!list.length && !players.length) return { status: CustomCommandStatus.Failure, message: 'No targets matched selector' };
    system.run(() => {
      for (const e of list) safe(() => { if (!e.isValid) return; if (e.typeId.startsWith('stephen:')) e.remove(); else e.kill(); });
      for (const p of players) safe(() => p.kill());
    });
    return { status: CustomCommandStatus.Success, message: `Removed ${list.length + players.length}` };
  });
  ev.blockComponentRegistry.registerCustomComponent(P('toggle'), {
    onPlayerInteract(e) {
      const b = e.block; const map = V4.toggles[b.typeId]; if (!map) return;
      const v = b.permutation.getState(P('v')); const nv = map[v];
      if (nv === undefined) return;
      b.setPermutation(b.permutation.withState(P('v'), nv));
      const gate = b.typeId.includes('gate');
      const open = V4.openv[b.typeId] && V4.openv[b.typeId].includes(nv);
      safe(() => b.dimension.playSound(gate ? (open ? 'open.fence_gate' : 'close.fence_gate') : (open ? 'open.wooden_trapdoor' : 'close.wooden_trapdoor'), b.center()));
    },
  });
});

// ------------------------------------------------------------------ ticking areas (Java keeps the spawn chunks with the command blocks loaded)
function ensureTickingAreas() {
  if (world.getDynamicProperty(P('v4ta'))) return;
  const dim = world.getDimension('overworld');
  let ok = true;
  for (const [name, a] of V4.tickingAreas) {
    safe(() => dim.runCommand(`tickingarea remove ${name}`));
    const r = safe(() => dim.runCommand(`tickingarea add ${a.join(' ')} ${name} true`));
    if (!r || !r.successCount) ok = false;
  }
  if (ok) world.setDynamicProperty(P('v4ta'), true);
}

// ------------------------------------------------------------------ lazy placement tasks
export function addTasks(TASKS) {
  V4.decor.forEach((d, i) => TASKS.push({ id: 'd' + i, pos: [d[0] + 0.5, d[1], d[2] + 0.5], run: (dim) => {
    const b = dim.getBlock({ x: d[0], y: d[1], z: d[2] });
    if (!b) throw new Error('unloaded');
    const t = b.typeId;
    if (!/button|pressure_plate|trapdoor|fence_gate/.test(t) || t.startsWith('stephen:')) return; // changed by the map
    b.setPermutation(BlockPermutation.resolve(V4.dtypes[d[3]], { [P('v')]: d[4] }));
  } }));
  V4.signs.forEach((s, i) => TASKS.push({ id: 'g' + i, pos: [s.pos[0] + 0.5, s.pos[1], s.pos[2] + 0.5], run: (dim) => {
    const b = dim.getBlock({ x: s.pos[0], y: s.pos[1], z: s.pos[2] });
    if (!b) throw new Error('unloaded');
    if (!b.typeId.includes('sign')) return;
    b.setPermutation(BlockPermutation.resolve(P('sign_hitbox'), { [P('f')]: s.f }));
    if (s.tex > 0) {
      const e = dim.spawnEntity(P('signtext'), { x: s.loc[0], y: s.loc[1], z: s.loc[2] });
      e.setRotation({ x: 0, y: s.yaw });
      e.setProperty(P('sign'), s.tex);
      e.setProperty(P('glow'), !!s.glow);
    }
  } }));
  V4.latches.forEach((l, i) => TASKS.push({ id: 'l' + i, pos: [l[0] + 0.5, l[1], l[2] + 0.5], run: (dim) => {
    const b = dim.getBlock({ x: l[0], y: l[1], z: l[2] });
    if (!b) throw new Error('unloaded');
    if (b.typeId !== 'minecraft:lever') return;
    const e = dim.spawnEntity(P('furniture'), { x: l[0] + 0.5, y: l[1], z: l[2] + 0.5 });
    e.setProperty(P('model'), l[3]); e.addTag('stephen_latch');
  } }));
}

// ------------------------------------------------------------------ look-at outline
const looked = new Map();
function dot(a, b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
function tickLook() {
  for (const p of world.getAllPlayers()) {
    let best = null;
    safe(() => {
      const h = p.getHeadLocation(); const d = p.getViewDirection();
      const ents = p.dimension.getEntities({ type: P('display'), location: h, maxDistance: 6 });
      let bt = 99;
      for (const e of ents) {
        if (!(e.getProperty(P('item')) > 0)) continue;
        const l = e.location; const v = { x: l.x - h.x, y: l.y + 0.1 - h.y, z: l.z - h.z };
        const t = dot(v, d); if (t <= 0.2 || t > 5.5) continue;
        const px = v.x - d.x * t, py = v.y - d.y * t, pz = v.z - d.z * t;
        if (px * px + py * py + pz * pz > 0.16) continue;
        if (t < bt) { bt = t; best = e; }
      }
      if (best) {
        const hit = p.getBlockFromViewDirection({ maxDistance: bt + 1, includePassableBlocks: false, includeLiquidBlocks: false });
        if (hit && hit.block) {
          const c = hit.block.location; const fl = hit.faceLocation || { x: 0.5, y: 0.5, z: 0.5 };
          const w = { x: c.x + fl.x - h.x, y: c.y + fl.y - h.y, z: c.z + fl.z - h.z };
          const bd = Math.sqrt(dot(w, w));
          const bl = best.location; const bb = p.dimension.getBlock({ x: Math.floor(bl.x), y: Math.floor(bl.y), z: Math.floor(bl.z) });
          const same = bb && hit.block.x === bb.x && hit.block.y === bb.y && hit.block.z === bb.z;
          if (bd < bt - 0.45 && !same) best = null;
        }
      }
    });
    const prev = looked.get(p.id);
    if (prev && (!best || prev.id !== best.id)) safe(() => { if (prev.isValid) prev.setProperty(P('look'), false); });
    if (best && (!prev || prev.id !== best.id || !best.getProperty(P('look')))) safe(() => best.setProperty(P('look'), true));
    looked.set(p.id, best);
  }
}

// ------------------------------------------------------------------ door latch follows its lever (commands set the lever to air when a door opens)
function tickLatches() {
  const dim = world.getDimension('overworld');
  for (const e of dim.getEntities({ type: P('furniture'), tags: ['stephen_latch'] })) {
    safe(() => {
      const l = e.location; const b = dim.getBlock({ x: Math.floor(l.x), y: Math.floor(l.y), z: Math.floor(l.z) });
      if (b && b.typeId !== 'minecraft:lever') e.remove();
    });
  }
}

world.afterEvents.playerSpawn.subscribe(() => ensureTickingAreas());
system.run(() => ensureTickingAreas());
system.runInterval(() => {
  tickLook();
  if (system.currentTick % 20 === 10) tickLatches();
}, 2);

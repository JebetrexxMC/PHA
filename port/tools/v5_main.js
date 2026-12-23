// Stephen's Case - Bedrock port v5 additions
// - Java-style entity lighting: stands/furniture whose origin is inside a solid block are lit from
//   the light at their eye height (Java samples the eye position; Bedrock samples the feet -> black)
// - doors: right-click the door (any block within a small radius of the hidden lever) to use it
// - slowness: Java "freeze" effects (amplifier 100/200) keep the player still with half the FOV zoom
import { world, system, InputPermissionCategory } from '@minecraft/server';
import { V4 } from './v4data.js';

const P = (n) => `stephen:${n}`;
const safe = (fn) => { try { return fn(); } catch (e) { return undefined; } };
const dim = () => world.getDimension('overworld');

// ------------------------------------------------------------------ lighting
function lightAt(d, x, y, z) {
  const l = { x: Math.floor(x), y: Math.floor(y), z: Math.floor(z) };
  const b = safe(() => d.getLightLevel(l)) ?? 0;
  const s = safe(() => d.getSkyLightLevel(l)) ?? 0;
  return Math.max(b, s);
}
function tickLight() {
  const d = dim();
  const seen = new Set();
  for (const p of world.getAllPlayers()) {
    for (const type of [P('stand'), P('furniture')]) {
      const ents = safe(() => d.getEntities({ type, location: p.location, maxDistance: 64 })) || [];
      for (const e of ents) {
        if (seen.has(e.id)) continue; seen.add(e.id);
        safe(() => {
          const l = e.location;
          let lit = 0;
          if (lightAt(d, l.x, l.y + 0.05, l.z) === 0) {
            let eye = 1.7875;
            if (type === P('stand')) { const f = e.getProperty(P('flags')) || 0; if (Math.floor(f / 2) % 2 === 1) eye = 0.8875; }
            else eye = 1.0;
            let le = lightAt(d, l.x, l.y + eye, l.z);
            if (le === 0) le = lightAt(d, l.x, l.y + 1.0, l.z);
            if (le > 0) lit = le + 1;
          }
          if (e.getProperty(P('lit')) !== lit) e.setProperty(P('lit'), lit);
        });
      }
    }
  }
}

// ------------------------------------------------------------------ doors: right-click near the hidden lever
const LEVERS = V4.latches.map((l) => ({ x: l[0], y: l[1], z: l[2] }));
function nearLever(loc) {
  for (const l of LEVERS) {
    const dx = loc.x + 0.5 - (l.x + 0.5), dz = loc.z + 0.5 - (l.z + 0.5), dy = loc.y - l.y;
    if (Math.abs(dx) <= 1.6 && Math.abs(dz) <= 1.6 && dy >= -2 && dy <= 2) return l;
  }
  return null;
}
function pullLever(l) {
  const b = safe(() => dim().getBlock(l));
  if (!b || b.typeId !== 'minecraft:lever') return;
  if (b.permutation.getState('open_bit')) return;
  safe(() => b.setPermutation(b.permutation.withState('open_bit', true)));
  safe(() => dim().playSound('random.click', b.center(), { volume: 0.6, pitch: 0.6 }));
}
const lastUse = new Map();
function useDoor(player, loc) {
  const l = nearLever(loc); if (!l) return;
  const t = system.currentTick; const k = player.id;
  if (lastUse.has(k) && t - lastUse.get(k) < 8) return;
  lastUse.set(k, t);
  system.run(() => pullLever(l));
}
world.beforeEvents.playerInteractWithBlock.subscribe((ev) => {
  if (!ev.isFirstEvent) return;
  const b = ev.block;
  if (b.typeId === 'minecraft:lever') return; // vanilla lever toggle
  useDoor(ev.player, b.location);
});
world.beforeEvents.playerInteractWithEntity.subscribe((ev) => {
  const e = ev.target;
  if (!e || (e.typeId !== P('stand') && e.typeId !== P('furniture'))) return;
  const l = e.location;
  useDoor(ev.player, { x: Math.floor(l.x), y: Math.floor(l.y), z: Math.floor(l.z) });
});

// ------------------------------------------------------------------ slowness: Java freeze without the extreme FOV zoom
const FROZEN = P('frozen');
function setMove(p, on) {
  safe(() => p.inputPermissions.setPermissionCategory(InputPermissionCategory.LateralMovement, on));
  p.setDynamicProperty(FROZEN, on ? undefined : true);
}
function tickSlowness() {
  for (const p of world.getAllPlayers()) {
    safe(() => {
      const eff = p.getEffect('slowness');
      if (eff && eff.amplifier >= 3) {
        const freeze = eff.amplifier >= 6;
        const dur = Math.max(1, Math.min(eff.duration, 20000000));
        p.removeEffect('slowness');
        p.addEffect('slowness', dur, { amplifier: freeze ? 2 : 1, showParticles: false });
        if (freeze && !p.getDynamicProperty(FROZEN)) setMove(p, false);
        if (!freeze && p.getDynamicProperty(FROZEN)) setMove(p, true);
      } else if (p.getDynamicProperty(FROZEN) && (!eff || eff.amplifier < 2)) {
        setMove(p, true);
      }
    });
  }
}
world.afterEvents.playerSpawn.subscribe((ev) => safe(() => { if (!ev.player.getEffect('slowness')) setMove(ev.player, true); }));

system.runInterval(() => {
  tickSlowness();
  if (system.currentTick % 20 === 5) tickLight();
}, 1);

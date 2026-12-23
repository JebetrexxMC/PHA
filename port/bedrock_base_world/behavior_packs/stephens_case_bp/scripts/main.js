// Stephen's Case - Bedrock port runtime
// Recreates Java-only mechanics (NBT presets, clickable chat, advancements, item frames,
// armor stand poses, scoreboard criteria, vignette) for the converted command blocks.
import {
  world, system, ItemStack, EquipmentSlot, MolangVariableMap,
  CommandPermissionLevel, CustomCommandParamType, CustomCommandStatus,
} from '@minecraft/server';
import { ActionFormData } from '@minecraft/server-ui';
import { DATA } from './data.js';

const NS = 'stephen';
const P = (n) => `${NS}:${n}`;
const log = (...a) => console.warn('[stephen]', ...a);
const safe = (fn) => { try { return fn(); } catch (e) { log(String(e)); } };

// ------------------------------------------------------------------ constants
const ENTITY_MAP = {
  'minecraft:armor_stand': P('stand'), 'armor_stand': P('stand'),
  'minecraft:item_frame': P('display'), 'item_frame': P('display'), 'minecraft:glow_item_frame': P('display'),
  'minecraft:area_effect_cloud': P('marker'), 'area_effect_cloud': P('marker'),
  'minecraft:zombie': 'minecraft:zombie', 'zombie': 'minecraft:zombie',
  'minecraft:wither_skeleton': 'minecraft:wither_skeleton', 'wither_skeleton': 'minecraft:wither_skeleton',
  'minecraft:enderman': 'minecraft:enderman', 'enderman': 'minecraft:enderman',
};
const PARTICLES = {
  cloud: P('cloud'), smoke: P('smoke'), large_smoke: P('large_smoke'), flash: P('flash'),
  lava: 'minecraft:lava_particle', falling_lava: 'minecraft:lava_drip_particle', end_rod: 'minecraft:endrod',
  signal_smoke: 'minecraft:campfire_tall_smoke_particle', composter: 'minecraft:crop_growth_emitter',
};
const EFFECTS = ['slowness', 'jump_boost', 'night_vision', 'nausea', 'blindness', 'wither', 'invisibility',
  'speed', 'resistance', 'regeneration', 'instant_health', 'instant_damage', 'weakness', 'darkness', 'levitation', 'poison', 'absorption'];
const POSE_SHORT = { Head: 'h', Body: 'b', LeftArm: 'la', RightArm: 'ra', LeftLeg: 'll', RightLeg: 'rl' };
const ARMOR_PROPS = ['feet', 'legs', 'chest', 'helm'];
// Java advancement data (adventure_datapack)
const ADV = {
  root: { icon: 0, frame: 'challenge', title: '§c§l§oHorror Map', desc: '§6§oThe fun Begins...' },
  adv1: { icon: 1, frame: 'goal', title: '§cFirst-Aid Kit -> Right Click to Heal', desc: '§aPress Right Click for a slow Healing while holding a First-Aid Kit' },
  adv2: { icon: 2, frame: 'goal', title: '§cPoison Jar -> Right Click to scare the ghost', desc: '§aYou can sacre the ghost by Right clicking the Poison Jar' },
  adv3: { icon: 3, frame: 'goal', title: '§cCamera -> Right Click to use flash', desc: '§aYou can use the Camera Flash by Right Clicking it' },
  adv4: { icon: 4, frame: 'goal', title: '§cThe ghost is afraid of light', desc: "§aThe ghost won't come close to any light source" },
};
const PLAIN = (s) => (s || '').replace(/§./g, '');

// ------------------------------------------------------------------ scoreboard helpers
function obj(name) {
  let o = world.scoreboard.getObjective(name);
  if (!o) o = safe(() => world.scoreboard.addObjective(name, name));
  return o;
}
function setScore(name, who, v) { const o = obj(name); if (o) safe(() => o.setScore(who, v)); }
function addScore(name, who, v) { const o = obj(name); if (o) safe(() => o.addScore(who, v)); }

// ------------------------------------------------------------------ preset application (Java NBT -> Bedrock)
function modelIndex(ref, kind) {
  if (!ref) return 0;
  const m = DATA.models[ref];
  return m ? (m[kind] || 0) : 0;
}
function applyArmorList(e, list) {
  // Java ArmorItems order: feet, legs, chest, head
  list.forEach((it, i) => {
    if (it === undefined) return;
    const ref = it && it._ref;
    if (i === 3) {
      const a = ref && DATA.armor[ref];
      if (a) { e.setProperty(P('helm'), a[1]); e.setProperty(P('head'), 0); }
      else { e.setProperty(P('helm'), 0); e.setProperty(P('head'), ref ? modelIndex(ref, 'head') : 0); }
    } else {
      const a = ref && DATA.armor[ref];
      e.setProperty(P(ARMOR_PROPS[i]), a ? a[1] : 0);
    }
  });
}
function setFlag(e, bit, on) {
  const f = e.getProperty(P('flags')) || 0;
  e.setProperty(P('flags'), on ? (f | bit) : (f & ~bit));
}
function applyName(e, nbt) {
  if (nbt._name === undefined) return;
  const vis = nbt.CustomNameVisible;
  e.nameTag = nbt._name;
  if (vis !== undefined && e.typeId === P('stand')) {
    if (vis) { e.nameTag = nbt._fname || nbt._name; e.triggerEvent(P('show_name')); }
    else e.triggerEvent(P('hide_name'));
  }
}
function frameFacing(e, facing) {
  // Java Facing: 0 down, 1 up, 2 north, 3 south, 4 west, 5 east
  const yaw = { 2: 180, 3: 0, 4: 90, 5: 270 }[facing];
  e.setProperty(P('pitch'), facing === 0 ? 90 : facing === 1 ? -90 : 0);
  e.setProperty(P('yaw'), yaw === undefined ? 0 : yaw);
}
function applyStand(e, n) {
  applyName(e, n);
  if (n.Invisible !== undefined) setFlag(e, 1, !!n.Invisible);
  if (n.Small !== undefined) setFlag(e, 2, !!n.Small);
  if (n.ShowArms !== undefined) setFlag(e, 4, !!n.ShowArms);
  if (n.NoBasePlate !== undefined) setFlag(e, 8, !!n.NoBasePlate);
  if (n.Glowing !== undefined) setFlag(e, 16, !!n.Glowing);
  if (n.Pose) for (const [part, v] of Object.entries(n.Pose)) {
    const s = POSE_SHORT[part]; if (!s) continue;
    ['x', 'y', 'z'].forEach((ax, i) => { if (v[i] !== undefined) e.setProperty(P(s + ax), Math.max(-360, Math.min(360, v[i]))); });
  }
  if (n.ArmorItems) applyArmorList(e, n.ArmorItems);
  if (n.HandItems) e.setProperty(P('hand'), modelIndex(n.HandItems[0] && n.HandItems[0]._ref, 'hand'));
}
function applyDisplay(e, n) {
  applyName(e, n);
  if (n.Item) e.setProperty(P('item'), modelIndex(n.Item._ref, 'frame'));
  if (n.Item && n.Item._ref === null) e.setProperty(P('item'), 0);
  if (n.ItemRotation !== undefined) { e.setProperty(P('rot'), n.ItemRotation % 8); setScore('frot', e, n.ItemRotation % 8); }
  if (n.Facing !== undefined) frameFacing(e, n.Facing);
  if (n.Glowing !== undefined) e.setProperty(P('glow'), !!n.Glowing);
}
function applyMob(e, n, isSummon) {
  applyName(e, n);
  if (n.NoAI) e.triggerEvent(P('noai'));
  if (n.NoAI === 0) e.triggerEvent(P('ai'));
  if (n.Invulnerable) e.triggerEvent(P('invulnerable'));
  if (n.PersistenceRequired) e.triggerEvent(P('persist'));
  if (n.IsBaby) safe(() => e.triggerEvent('minecraft:as_baby'));
  for (const a of n.Attributes || []) {
    if (a.Name.endsWith('follow_range') && a.Base >= 40) e.triggerEvent(P('far'));
    if (a.Name.endsWith('attack_damage')) e.triggerEvent(P('dmg3'));
    if (a.Name.endsWith('movement_speed')) safe(() => e.triggerEvent(P('speed_' + Math.round(a.Base * 100))));
  }
  if (n.HandItems) {
    const eq = e.getComponent('minecraft:equippable');
    const ref = n.HandItems[0] && n.HandItems[0]._ref;
    if (eq) safe(() => eq.setEquipment(EquipmentSlot.Mainhand, ref ? new ItemStack(ref.split('|')[0]) : undefined));
  }
  if (n.ArmorItems) {
    const head = n.ArmorItems[3];
    const ref = head && head._ref;
    const idx = modelIndex(ref, 'head');
    setFollowerHead(e, ref && !DATA.armor[ref] ? idx : 0, !!n.IsBaby);
  }
}
function applyPreset(e, key, isSummon) {
  const p = DATA.presets[key]; if (!p || !e || !e.isValid) return;
  const n = p.nbt;
  safe(() => {
    if (n.Rotation && n.Rotation.length) e.setRotation({ x: n.Rotation[1] || 0, y: n.Rotation[0] });
    if (e.typeId === P('stand')) applyStand(e, n);
    else if (e.typeId === P('display')) applyDisplay(e, n);
    else if (e.typeId === P('marker')) applyName(e, n);
    else applyMob(e, n, isSummon);
    if (n.Glowing !== undefined && e.typeId !== P('stand') && e.typeId !== P('display')) {
      if (n.Glowing) e.addTag('glowing'); else e.removeTag('glowing');
    }
  });
}

// ------------------------------------------------------------------ custom-head followers (mobs wearing models)
function setFollowerHead(mob, headIdx, small) {
  const id = mob.getDynamicProperty(P('follower'));
  let st = id ? world.getEntity(id) : undefined;
  if (!headIdx) { if (st) st.remove(); mob.setDynamicProperty(P('follower'), undefined); return; }
  if (!st || !st.isValid) {
    st = mob.dimension.spawnEntity(P('stand'), mob.location);
    st.addTag('stephen_follower');
    st.setDynamicProperty(P('owner'), mob.id);
    mob.setDynamicProperty(P('follower'), st.id);
  }
  st.setProperty(P('flags'), 1 | 8 | (small ? 2 : 0));
  st.setProperty(P('head'), headIdx);
}
function tickFollowers() {
  for (const dim of [world.getDimension('overworld')]) {
    for (const st of dim.getEntities({ type: P('stand'), tags: ['stephen_follower'] })) {
      const owner = world.getEntity(st.getDynamicProperty(P('owner')) || '');
      if (!owner || !owner.isValid) { st.remove(); continue; }
      const r = owner.getRotation();
      st.teleport(owner.location, { rotation: { x: 0, y: owner.getHeadLocation ? r.y : r.y } });
      st.setProperty(P('hy'), 0); st.setProperty(P('hx'), r.x);
    }
  }
}

// ------------------------------------------------------------------ items
function makeItem(key, count) {
  const it = DATA.items[key];
  const s = new ItemStack(P(key), count);
  if (it && it.lore && it.lore.length) safe(() => s.setLore(it.lore.slice(0, 20).map((l) => l.slice(0, 50))));
  return s;
}
function giveItem(player, key, count) {
  const it = DATA.items[key]; if (!it) return;
  const max = makeItem(key, 1).maxAmount;
  const inv = player.getComponent('minecraft:inventory');
  let left = count;
  while (left > 0) {
    const n = Math.min(left, max); left -= n;
    const rest = inv && inv.container ? inv.container.addItem(makeItem(key, n)) : makeItem(key, n);
    if (rest) player.dimension.spawnItem(rest, player.location);
  }
}
function readBook(player, key, page = 0) {
  const it = DATA.items[key]; if (!it || !it.pages) return;
  const pages = it.pages; page = Math.max(0, Math.min(pages.length - 1, page));
  const f = new ActionFormData().title(`§l${it.title || ''}§r §7by ${it.author || '?'}`)
    .body(`${pages[page]}\n\n§8Page ${page + 1} of ${pages.length}`);
  const btn = [];
  if (page > 0) { f.button('< Previous'); btn.push(page - 1); }
  if (page < pages.length - 1) { f.button('Next >'); btn.push(page + 1); }
  f.button('Done'); btn.push(-1);
  f.show(player).then((r) => {
    if (r.canceled || r.selection === undefined) return;
    const to = btn[r.selection]; if (to >= 0) readBook(player, key, to);
  });
}

// ------------------------------------------------------------------ clickable chat -> forms
const pendingChoices = new Map(); // playerId -> {keys:[], token}
function queueChoice(player, key) {
  let p = pendingChoices.get(player.id);
  if (!p || p.shown) { p = { keys: [], token: Math.random(), shown: false }; pendingChoices.set(player.id, p); }
  if (!p.keys.includes(key)) p.keys.push(key);
  if (!p.scheduled) { p.scheduled = true; system.runTimeout(() => showChoices(player, p), 2); }
}
function showChoices(player, p) {
  if (!player.isValid || pendingChoices.get(player.id) !== p) return;
  p.shown = true;
  const f = new ActionFormData().title('§8§lStephens Case').body('§7Choose an option:');
  for (const k of p.keys) f.button(DATA.choices[k].text.replace(/^§r/, ''));
  f.show(player).then((r) => {
    if (pendingChoices.get(player.id) !== p) return;
    if (r.canceled) {
      // Java chat links stay clickable; reopen unless a newer prompt replaced this one
      system.runTimeout(() => showChoices(player, p), r.cancelationReason === 'UserBusy' ? 20 : 60);
      return;
    }
    const key = p.keys[r.selection]; pendingChoices.delete(player.id);
    const c = DATA.choices[key];
    if (!c.cmds.length) { player.sendMessage('§7(This link opens a website in the Java edition.)'); return; }
    for (const cmd of c.cmds) safe(() => player.runCommand(cmd.replace(/^\//, '')));
  });
}

// ------------------------------------------------------------------ advancements (Java toast + chat)
const toastQueue = new Map(); // playerId -> [adv]
function advSet(player) { return new Set(JSON.parse(player.getDynamicProperty(P('adv')) || '[]')); }
function grantAdv(player, key) {
  const have = advSet(player);
  if (have.has(key)) return;
  have.add(key); player.setDynamicProperty(P('adv'), JSON.stringify([...have]));
  const a = ADV[key];
  const challenge = a.frame === 'challenge';
  const br = challenge ? '§5' : '§a';
  world.sendMessage(`${player.name} has ${challenge ? 'completed the challenge' : 'reached the goal'} ${br}[${PLAIN(a.title)}]`);
  world.sendMessage(`§8  ${a.desc}`);
  let q = toastQueue.get(player.id);
  if (!q) { q = []; toastQueue.set(player.id, q); }
  q.push(key);
  if (q.length === 1) showToast(player);
}
function showToast(player) {
  const q = toastQueue.get(player.id); if (!q || !q.length || !player.isValid) return;
  const a = ADV[q[0]];
  const challenge = a.frame === 'challenge';
  const header = challenge ? '§l§4§nStephens Case' : '§e§nTIP:';
  safe(() => player.onScreenDisplay.setTitle(`stephen_adv${a.icon}:${header}\n§f${PLAIN(a.title)}`, { fadeInDuration: 0, stayDuration: 100, fadeOutDuration: 0 }));
  safe(() => player.playSound(challenge ? 'stephen.challenge_complete' : 'random.orb', { volume: 1, pitch: challenge ? 1 : 0.8 }));
  system.runTimeout(() => {
    q.shift();
    if (!player.isValid) return;
    if (q.length) showToast(player);
    else safe(() => player.onScreenDisplay.setTitle('stephen_hide', { fadeInDuration: 0, stayDuration: 1, fadeOutDuration: 0 }));
  }, 100);
}
function revokeAdv(player, key) {
  const have = advSet(player); have.delete(key);
  player.setDynamicProperty(P('adv'), JSON.stringify([...have]));
}

// ------------------------------------------------------------------ particles
function gauss() { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
function particle(dim, key, loc, d, speed, count) {
  const id = PARTICLES[key]; if (!id) return;
  const mv = new MolangVariableMap(); mv.setFloat('variable.speed', speed);
  const n = Math.max(1, Math.min(count, 200));
  for (let i = 0; i < n; i++) {
    const p = count ? { x: loc.x + gauss() * d.x, y: loc.y + gauss() * d.y, z: loc.z + gauss() * d.z } : loc;
    safe(() => dim.spawnParticle(id, p, mv));
  }
}

// ------------------------------------------------------------------ custom commands
system.beforeEvents.startup.subscribe((ev) => {
  const r = ev.customCommandRegistry;
  r.registerEnum(P('preset'), Object.keys(DATA.presets));
  r.registerEnum(P('item'), Object.keys(DATA.items));
  r.registerEnum(P('choice'), Object.keys(DATA.choices));
  r.registerEnum(P('advaction'), ['grant', 'revoke']);
  r.registerEnum(P('adv'), [...Object.keys(ADV), 'everything']);
  r.registerEnum(P('particle'), Object.keys(PARTICLES));
  r.registerEnum(P('xpaction'), ['set', 'add']);
  r.registerEnum(P('xpunit'), ['points', 'levels']);
  r.registerEnum(P('effect'), EFFECTS);
  const lvl = CommandPermissionLevel.GameDirectors;
  const T = CustomCommandParamType;
  const ok = { status: CustomCommandStatus.Success };
  const dimOf = (o) => (o.sourceEntity || o.sourceBlock || o.initiator)?.dimension || world.getDimension('overworld');

  r.registerCommand({ name: P('summon'), description: 'Summon a Java NBT preset', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.Enum, name: P('preset') }, { type: T.Location, name: 'pos' }] },
  (o, key, pos) => {
    const dim = dimOf(o);
    system.run(() => safe(() => {
      const p = DATA.presets[key];
      const type = ENTITY_MAP[p.type] || p.type;
      const e = dim.spawnEntity(type, pos);
      applyPreset(e, key, true);
    }));
    return ok;
  });
  r.registerCommand({ name: P('data'), description: 'Apply a Java NBT merge preset', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.EntitySelector, name: 'targets' }, { type: T.Enum, name: P('preset') }] },
  (o, targets, key) => { system.run(() => { for (const e of targets || []) applyPreset(e, key, false); }); return ok; });
  r.registerCommand({ name: P('give'), description: 'Give a custom map item', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.EntitySelector, name: 'targets' }, { type: T.Enum, name: P('item') }],
    optionalParameters: [{ type: T.Integer, name: 'count' }] },
  (o, targets, key, count) => { system.run(() => { for (const p of targets || []) if (p.typeId === 'minecraft:player') giveItem(p, key, count || 1); }); return ok; });
  r.registerCommand({ name: P('choice'), description: 'Show a clickable chat option', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.EntitySelector, name: 'targets' }, { type: T.Enum, name: P('choice') }] },
  (o, targets, key) => { system.run(() => { for (const p of targets || []) if (p.typeId === 'minecraft:player') queueChoice(p, key); }); return ok; });
  r.registerCommand({ name: P('advancement'), description: 'Java advancement grant/revoke', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.Enum, name: P('advaction') }, { type: T.EntitySelector, name: 'targets' }, { type: T.Enum, name: P('adv') }] },
  (o, action, targets, key) => {
    system.run(() => {
      const keys = key === 'everything' ? Object.keys(ADV) : [key];
      for (const p of targets || []) if (p.typeId === 'minecraft:player') for (const k of keys) action === 'grant' ? grantAdv(p, k) : revokeAdv(p, k);
    });
    return ok;
  });
  r.registerCommand({ name: P('particle'), description: 'Java-style particle burst', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.Enum, name: P('particle') }, { type: T.Location, name: 'pos' }],
    optionalParameters: [{ type: T.Float, name: 'dx' }, { type: T.Float, name: 'dy' }, { type: T.Float, name: 'dz' }, { type: T.Float, name: 'speed' }, { type: T.Integer, name: 'count' }] },
  (o, key, pos, dx, dy, dz, speed, count) => {
    const dim = dimOf(o);
    system.run(() => particle(dim, key, pos, { x: dx || 0, y: dy || 0, z: dz || 0 }, speed || 0, count === undefined ? 1 : count));
    return ok;
  });
  r.registerCommand({ name: P('xp'), description: 'Java /experience', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.Enum, name: P('xpaction') }, { type: T.EntitySelector, name: 'targets' }, { type: T.Integer, name: 'amount' }],
    optionalParameters: [{ type: T.Enum, name: P('xpunit') }] },
  (o, action, targets, amount, unit) => {
    system.run(() => {
      for (const p of targets || []) {
        if (p.typeId !== 'minecraft:player') continue;
        safe(() => {
          if (unit === 'levels') p.addLevels(action === 'set' ? amount - p.level : amount);
          else if (action === 'set') p.addExperience(amount - p.xpEarnedAtCurrentLevel);
          else if (amount < 0) p.addExperience(Math.max(amount, -p.xpEarnedAtCurrentLevel));
          else p.addExperience(amount);
        });
      }
    });
    return ok;
  });
  r.registerCommand({ name: P('effectclear'), description: 'Clear one effect', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.EntitySelector, name: 'targets' }, { type: T.Enum, name: P('effect') }] },
  (o, targets, eff) => { system.run(() => { for (const e of targets || []) safe(() => e.removeEffect(eff)); }); return ok; });
  r.registerCommand({ name: P('glow'), description: 'Java glowing effect substitute', permissionLevel: lvl,
    mandatoryParameters: [{ type: T.EntitySelector, name: 'targets' }], optionalParameters: [{ type: T.Integer, name: 'seconds' }] },
  (o, targets, secs) => {
    system.run(() => {
      const until = system.currentTick + (secs || 30) * 20;
      for (const e of targets || []) { e.addTag('glowing'); e.setDynamicProperty(P('glow_until'), until); }
    });
    return ok;
  });

  ev.itemComponentRegistry.registerCustomComponent(P('usable'), {
    onUse(e) {
      const p = e.source, it = e.itemStack; if (!p || !it) return;
      const key = it.typeId.split(':')[1];
      const d = DATA.items[key];
      if (d && d.pages) { system.run(() => readBook(p, key)); return; }
      // Java: minecraft.used:minecraft.carrot_on_a_stick criteria
      system.run(() => { addScore('rightclick', p, 1); addScore('poison', p, 1); });
    },
  });
});

// ------------------------------------------------------------------ world init + lazy spawning of Java entities
function getDone() { return new Set(JSON.parse(world.getDynamicProperty(P('done')) || '[]')); }
function saveDone(s) { world.setDynamicProperty(P('done'), JSON.stringify([...s])); }
function initWorld() {
  if (world.getDynamicProperty(P('init'))) return;
  world.setDynamicProperty(P('init'), true);
  for (const [name] of DATA.objectives) obj(name);
  obj('frot');
  for (const [who, o, v] of DATA.scores) setScore(o, who, v);
  log('scoreboard initialised');
}
const TASKS = [];
DATA.stands.forEach((s, i) => TASKS.push({ id: 's' + i, pos: s.pos, run: (dim) => spawnStand(dim, s) }));
DATA.frames.forEach((f, i) => TASKS.push({ id: 'f' + i, pos: f.pos, run: (dim) => spawnFrame(dim, f) }));
DATA.furniture.forEach((f, i) => TASKS.push({ id: 'u' + i, pos: [f[0] + 0.5, f[1], f[2] + 0.5], run: (dim) => {
  const e = dim.spawnEntity(P('furniture'), { x: f[0] + 0.5, y: f[1], z: f[2] + 0.5 }); e.setProperty(P('model'), f[3]);
} }));
DATA.paintTags.forEach((p, i) => TASKS.push({ id: 'p' + i, pos: p.pos, run: (dim) => {
  const loc = { x: p.pos[0], y: p.pos[1], z: p.pos[2] };
  const e = dim.getEntities({ type: 'minecraft:painting', location: loc, maxDistance: 1.5, closest: 1 })[0];
  if (!e) throw new Error('painting not loaded');
  e.addTag(p.tag);
} }));
function spawnStand(dim, s) {
  const e = dim.spawnEntity(P('stand'), { x: s.pos[0], y: s.pos[1], z: s.pos[2] });
  e.setRotation({ x: 0, y: s.rot });
  if (s.name) { e.nameTag = s.name; if (s.cnv) e.triggerEvent(P('show_name')); }
  for (const t of s.tags) e.addTag(t);
  e.setProperty(P('flags'), s.flags);
  for (const [part, v] of Object.entries(s.pose)) {
    const k = POSE_SHORT[part]; if (!k) continue;
    ['x', 'y', 'z'].forEach((ax, i) => e.setProperty(P(k + ax), Math.max(-360, Math.min(360, v[i]))));
  }
  applyArmorList(e, s.armor.map((r) => (r ? { _ref: r } : null)));
  if (s.hand && s.hand[0]) e.setProperty(P('hand'), modelIndex(s.hand[0], 'hand'));
}
function spawnFrame(dim, f) {
  const b = { x: Math.floor(f.pos[0]), y: Math.floor(f.pos[1]), z: Math.floor(f.pos[2]) };
  const blk = dim.getBlock(b);
  if (blk && blk.typeId.includes('frame') && f.invisible) blk.setType('minecraft:air');
  const e = dim.spawnEntity(P('display'), { x: f.pos[0], y: f.pos[1], z: f.pos[2] });
  e.setRotation({ x: f.rot[1], y: f.rot[0] });
  if (f.name) e.nameTag = f.name;
  for (const t of f.tags) e.addTag(t);
  frameFacing(e, f.facing);
  e.setProperty(P('item'), modelIndex(f.item, 'frame'));
  e.setProperty(P('rot'), f.itemrot % 8);
  setScore('frot', e, f.itemrot % 8);
  if (blk && blk.typeId.includes('frame')) e.setDynamicProperty(P('frameblock'), JSON.stringify(b));
}
let doneCache;
function runTasks() {
  if (!doneCache) doneCache = getDone();
  if (doneCache.size >= TASKS.length) return;
  const dim = world.getDimension('overworld');
  let changed = false;
  for (const t of TASKS) {
    if (doneCache.has(t.id)) continue;
    const loc = { x: t.pos[0], y: t.pos[1], z: t.pos[2] };
    let loaded = false; try { loaded = dim.isChunkLoaded(loc) && !!dim.getBlock(loc); } catch { loaded = false; }
    if (!loaded) continue;
    try { t.run(dim); doneCache.add(t.id); changed = true; } catch (e) { /* retry later */ }
  }
  if (changed) saveDone(doneCache);
}

// ------------------------------------------------------------------ events
world.beforeEvents.playerInteractWithEntity.subscribe((ev) => {
  const t = ev.target;
  if (t.typeId !== P('display')) return;
  ev.cancel = true;
  system.run(() => {
    if (!t.isValid || !(t.getProperty(P('item')) > 0)) return;
    const r = ((t.getProperty(P('rot')) || 0) + 1) % 8;
    t.setProperty(P('rot'), r); setScore('frot', t, r);
    safe(() => t.dimension.playSound('block.itemframe.rotate_item', t.location));
  });
});
world.beforeEvents.entityRemove.subscribe((ev) => {
  const e = ev.removedEntity;
  if (e.typeId !== P('display')) return;
  const fb = e.getDynamicProperty(P('frameblock')); if (!fb) return;
  const dim = e.dimension; const b = JSON.parse(fb);
  system.run(() => safe(() => { const blk = dim.getBlock(b); if (blk && blk.typeId.includes('frame')) blk.setType('minecraft:air'); }));
});
const SIGNS = new Map(DATA.signs.map((s) => [`${s.x},${s.y},${s.z}`, s.cmds]));
world.beforeEvents.playerInteractWithBlock.subscribe((ev) => {
  const b = ev.block; const cmds = SIGNS.get(`${b.x},${b.y},${b.z}`);
  if (!cmds) return;
  ev.cancel = true;
  if (!ev.isFirstEvent) return;
  const p = ev.player;
  system.run(() => { for (const c of cmds) safe(() => p.runCommand(c.replace(/^\//, ''))); });
});
world.afterEvents.entitySpawn.subscribe((ev) => {
  const e = ev.entity;
  if (!e.isValid || e.typeId !== 'minecraft:item') return;
  safe(() => { const s = e.getComponent('minecraft:item').itemStack; e.addTag('item_' + s.typeId.split(':')[1]); });
});
world.afterEvents.entityHurt.subscribe((ev) => {
  const e = ev.hurtEntity;
  if (e.typeId !== 'minecraft:player') return;
  e.addTag('stephen_hurt');
  e.setDynamicProperty(P('hurt_until'), system.currentTick + 10);
});
world.afterEvents.playerSpawn.subscribe((ev) => {
  initWorld();
  const p = ev.player;
  if (ev.initialSpawn) safe(() => p.runCommand('fog @s remove stephen_vig'));
  p.setDynamicProperty(P('vig'), 0);
});

// ------------------------------------------------------------------ tick loop
function vignetteBand(h) { return h <= 4 ? 4 : h <= 8 ? 3 : h <= 12 ? 2 : h <= 18 ? 1 : 0; }
system.runInterval(() => {
  const now = system.currentTick;
  for (const p of world.getAllPlayers()) {
    const hc = p.getComponent('minecraft:health');
    if (hc) {
      const h = Math.ceil(hc.currentValue);
      setScore('Health', p, h);
      const band = hc.currentValue <= 0 ? 0 : vignetteBand(h);
      if ((p.getDynamicProperty(P('vig')) || 0) !== band) {
        p.setDynamicProperty(P('vig'), band);
        safe(() => p.runCommand('fog @s remove stephen_vig'));
        if (band) safe(() => p.runCommand(`fog @s push stephen:vignette_${band} stephen_vig`));
      }
    }
    const hu = p.getDynamicProperty(P('hurt_until'));
    if (hu !== undefined && now >= hu) { p.removeTag('stephen_hurt'); p.setDynamicProperty(P('hurt_until'), undefined); }
  }
  tickFollowers();
  if (now % 20 === 0) {
    runTasks();
    const dim = world.getDimension('overworld');
    for (const e of dim.getEntities({ tags: ['glowing'] })) {
      const until = e.getDynamicProperty(P('glow_until'));
      if (until !== undefined && now >= until) { e.removeTag('glowing'); e.setDynamicProperty(P('glow_until'), undefined); continue; }
      if (e.typeId !== P('display') && e.typeId !== P('stand')) {
        const l = e.location;
        safe(() => dim.spawnParticle('minecraft:endrod', { x: l.x, y: l.y + 1, z: l.z }));
      }
    }
  }
}, 1);

system.run(() => { if (world.getAllPlayers().length) initWorld(); });

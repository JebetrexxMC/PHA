"""Patch command blocks in the v4 world LevelDB."""
import re, sys, os, io, leveldb
sys.path.insert(0, os.path.dirname(__file__))
import bnbt

def sel_end(s, i):
    # s[i] == '['  -> index after matching ']'
    depth = 0
    for j in range(i, len(s)):
        if s[j] in '[{': depth += 1
        elif s[j] in ']}':
            depth -= 1
            if depth == 0: return j + 1
    return len(s)

def fix_kill(cmd):
    out = []; i = 0; n = 0
    pat = re.compile(r'(?:^|(?<=run ))kill @e')
    while True:
        m = pat.search(cmd, i)
        if not m: out.append(cmd[i:]); break
        out.append(cmd[i:m.start()])
        j = m.end()
        if j < len(cmd) and cmd[j] == '[': j = sel_end(cmd, j)
        out.append('stephen:remove ' + cmd[m.start() + 5:j]); i = j; n += 1
    return ''.join(out), n

def fix(cmd, pos):
    c, n = fix_kill(cmd)
    c = re.sub(r'stephen:(summon|give|particle|xp)\b', r'stephen:j\1', c)
    c = re.sub(r'\bscore 1 1 matches', 'score "1" "1" matches', c)
    c = c.replace('scoreboard players add 1 1 1', 'scoreboard players add "1" "1" 1')
    if pos == (-78, 7, 143):
        c = c.replace('hasitem={item=stephen:hiddenitem},hasitem={item=stephen:hiddenitem2},hasitem={item=stephen:hiddenitem3}',
                      'hasitem=[{item=stephen:hiddenitem},{item=stephen:hiddenitem2},{item=stephen:hiddenitem3}]')
    return c, n

def run(dbpath):
    db = leveldb.LevelDB(dbpath)
    puts = []; kills = 0; changed = 0
    for k, v in db.iterate():
        if len(k) not in (9, 13) or k[-1] != 49: continue
        items = bnbt.read_all(v); mod = False
        for name, t in items:
            d = t.v
            if d.get('id') and d['id'].v == 'CommandBlock':
                pos = (d['x'].v, d['y'].v, d['z'].v)
                nc, n = fix(d['Command'].v, pos)
                if nc != d['Command'].v:
                    d['Command'].v = nc; mod = True; kills += n; changed += 1
        if mod: puts.append((k, bnbt.write_all(items)))
    for k, v in puts: db.put(k, v)
    db.close()
    print(f'command blocks changed: {changed}, kill->stephen:remove: {kills}')

if __name__ == '__main__':
    run(sys.argv[1])

"""hazle fork: quest starters MapUtils' Forever data lacks, taken from QuestieDB (GPLv3, see
https://github.com/Questie/QuestieDB/blob/main/LICENSE.md):

- quests started by an object in the world (a Corrupted Songflower, a Half-Buried Bottle) and by an
  item lying in one (Message in a Bottle, Cortello's Riddle): one pin per spawn of the object;
- quests started by an item a mob drops (The Unsent Letter): rough areas, one pin per group of the
  mobs' spawn points, drawn with the item's icon. Items dropping in more than MAX_DROP_ZONES zones
  are world drops and left out.

  python tools/hazle/gen_questobjects.py <folder with QuestieDB's data/Forever/*.lua> <areaIdToUiMapId.lua>

writes data/forever/hazle_questobjects.lua. Rerun after a rebase onto a new MapUtils, or when
QuestieDB's Forever data changes.
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from luatable import P

MAX_DROP_ZONES = 4   # an item dropping in more zones than this is a world drop: not marked
DROP_CELL = 80       # spawn points within this (per mille of the map) of each other form one area
MAX_DROP_AREAS = 6   # per item and map, the areas with the most spawns

TAB = '\t'


def load(path, marker):
    t = open(path, encoding='utf-8').read()
    p = P(t)
    p.i = t.index('{', t.index(marker))
    return p.table()


def vals(d):
    return list((d or {}).values())


def coord(x, y):
    return int(round(x * 10)) * 1000 + int(round(y * 10))


def areas(points):
    """Groups points (x, y in per mille) into areas: grid cells of DROP_CELL, neighbours merged.
    Returns the centres of the largest MAX_DROP_AREAS areas."""
    cells = {}
    for x, y in points:
        cells.setdefault((x // DROP_CELL, y // DROP_CELL), []).append((x, y))
    seen, found = set(), []
    for start in cells:
        if start in seen:
            continue
        seen.add(start)
        stack, members = [start], []
        while stack:
            c = stack.pop()
            members += cells[c]
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    n = (c[0] + dx, c[1] + dy)
                    if n in cells and n not in seen:
                        seen.add(n)
                        stack.append(n)
        found.append(members)
    found.sort(key=len, reverse=True)
    return [(round(sum(p[0] for p in m) / len(m)), round(sum(p[1] for p in m) / len(m))) for m in found[:MAX_DROP_AREAS]]


def lua_string(v):
    return '"' + v.replace(chr(92), chr(92) * 2).replace('"', chr(92) + '"') + '"'


def main(qdb, zonefile, out):
    Q = load(os.path.join(qdb, 'foreverQuestDB.lua'), 'questData = [[return')
    O = load(os.path.join(qdb, 'foreverObjectDB.lua'), 'objectData = [[return')
    I = load(os.path.join(qdb, 'foreverItemDB.lua'), 'itemData = [[return')
    N = load(os.path.join(qdb, 'foreverNpcDB.lua'), 'npcData = [[return')
    Z = load(zonefile, 'ZoneDB.private.areaIdToUiMapId = [[return')
    mu = open(os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'forever', 'questgivers.lua'), encoding='utf-8').read()
    giv = mu[mu.index('MapUtils.QUESTGIVERS'):mu.index('MapUtils.QUESTINFO')]
    given = {int(x) for blk in re.findall(r'\{"[^"]*", \{[^}]*\}, \{([^}]*)\}', giv) for x in re.findall(r'\d+', blk)}
    info = {int(x) for x in re.findall(r'^' + TAB + r'\[(\d+)\] = \{', mu[mu.index('MapUtils.QUESTINFO'):], re.M)}

    HORDE, ALLIANCE = 2 | 16 | 32 | 128, 1 | 4 | 8 | 64
    givers = {}  # (mapID, name) -> {coords, quests}
    drops = {}   # (mapID, itemID) -> {coords, quests, mobs, name}
    infos = {}

    def add_object(objID, name, qid):
        for zone, pts in ((O.get(objID) or {}).get(4) or {}).items():
            m = Z.get(zone)
            if not m:
                continue
            g = givers.setdefault((m, name), {'coords': set(), 'quests': set()})
            g['quests'].add(qid)
            for pt in vals(pts):
                x, y = pt.get(1), pt.get(2)
                if x is None or y is None or x < 0 or y < 0:
                    continue
                g['coords'].add(coord(x, y))

    def add_drop(itemID, qid):
        bymap = {}
        for n in vals((I.get(itemID) or {}).get(2)):
            npc = N.get(n) or {}
            for zone, pts in (npc.get(7) or {}).items():
                m = Z.get(zone)
                if not m:
                    continue
                e = bymap.setdefault(m, {'points': [], 'mobs': []})
                name = npc.get(1)
                if name and name not in e['mobs']:
                    e['mobs'].append(name)
                for pt in vals(pts):
                    x, y = pt.get(1), pt.get(2)
                    if x is None or y is None or x < 0 or y < 0:
                        continue
                    e['points'].append((int(round(x * 10)), int(round(y * 10))))
        bymap = {m: e for m, e in bymap.items() if e['points']}
        if not bymap or len(bymap) > MAX_DROP_ZONES:
            return
        for m, e in bymap.items():
            d = drops.setdefault((m, itemID), {'coords': set(), 'quests': set(), 'mobs': e['mobs'],
                                               'name': (I.get(itemID) or {}).get(1) or 'Quest item'})
            d['quests'].add(qid)
            for x, y in areas(e['points']):
                d['coords'].add(x * 1000 + y)

    for qid, q in sorted(Q.items()):
        if qid in given:
            continue
        sb = q.get(2) or {}
        for o in vals(sb.get(2)):
            add_object(o, (O.get(o) or {}).get(1) or 'Quest object', qid)
        for it in vals(sb.get(3)):
            for o in vals((I.get(it) or {}).get(3)):
                add_object(o, (O.get(o) or {}).get(1) or 'Quest item', qid)
            add_drop(it, qid)
        if qid not in info and any(qid in g['quests'] for g in list(givers.values()) + list(drops.values())):
            races = q.get(6) or 0
            side = 1 if races and not races & HORDE else 2 if races and not races & ALLIANCE else None
            infos[qid] = (q.get(5) or q.get(4) or 1, q.get(4) or 1, q.get(1) or str(qid), side)

    rows = {}
    for (m, name), g in givers.items():
        if g['coords']:
            rows.setdefault(m, []).append((name, '{%s, {%s}, {%s}}' % (
                lua_string(name), ', '.join(map(str, sorted(g['coords']))), ', '.join(map(str, sorted(g['quests']))))))
    for (m, itemID), d in drops.items():
        if not d['coords']:
            continue
        mobs = [lua_string(n) for n in d['mobs'][:4]]
        if len(d['mobs']) > 4:
            mobs.append(lua_string('+%d' % (len(d['mobs']) - 4)))
        # a mob drop: no side, no turn-ins, then {itemID, {mob names}}
        rows.setdefault(m, []).append((d['name'], '{%s, {%s}, {%s}, nil, nil, {%d, {%s}}}' % (
            lua_string(d['name']), ', '.join(map(str, sorted(d['coords']))), ', '.join(map(str, sorted(d['quests']))),
            itemID, ', '.join(mobs))))

    lines = ['-- hazle fork: generated by tools/hazle/gen_questobjects.py from QuestieDB (GPLv3). Do not edit.',
             'local _, MapUtils = ...',
             'if MapUtils.QUESTGIVERS == nil or MapUtils.QUESTINFO == nil then return end',
             'local GIVERS = {']
    for m in sorted(rows):
        lines.append(TAB + '[%d] = {' % m)
        for _, row in sorted(rows[m]):
            lines.append(TAB * 2 + row + ',')
        lines.append(TAB + '},')
    lines.append('}')
    lines.append('local INFO = {')
    for qid, (lvl, minl, name, side) in sorted(infos.items()):
        lines.append(TAB + '[%d] = {%d, %d, %s%s},' % (qid, lvl, minl, lua_string(name), ', %d' % side if side else ''))
    lines += ['}',
              'for mapID, list in pairs(GIVERS) do',
              TAB + 'MapUtils.QUESTGIVERS[mapID] = MapUtils.QUESTGIVERS[mapID] or {}',
              TAB + 'for _, giver in ipairs(list) do tinsert(MapUtils.QUESTGIVERS[mapID], giver) end',
              'end',
              'for questID, quest in pairs(INFO) do',
              TAB + 'if MapUtils.QUESTINFO[questID] == nil then MapUtils.QUESTINFO[questID] = quest end',
              'end', '']
    open(out, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines))
    objq = {q for g in givers.values() if g['coords'] for q in g['quests']}
    dropq = {q for d in drops.values() if d['coords'] for q in d['quests']}
    print('%d pins on %d maps: %d quests from objects, %d from mob drops (%d new to QUESTINFO) -> %s' % (
        sum(len(v) for v in rows.values()), len(rows), len(objq), len(dropq), len(infos), out))


if __name__ == '__main__':
    root = os.path.join(os.path.dirname(__file__), '..', '..')
    main(sys.argv[1], sys.argv[2], os.path.join(root, 'data', 'forever', 'hazle_questobjects.lua'))

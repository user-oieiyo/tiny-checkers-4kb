# Tiny checkers engine (MIT): alpha-beta + PVS + transposition table +
# killer/history move ordering, capture-extension quiescence, compact eval,
# and 40-ply no-capture draw awareness. English draughts (OpenSpiel dialect)
# as the make.fun tiny-checkers-01 bounty plays it.
# Board: 4 bitboard ints (up men/kings, down men/kings); squares 0..31,
# r=s//4, f=2*(s%4)+(r&1). UP (black) moves to higher rows.
import json, os, sys, urllib.request

BUDGET = 12000  # fixed nodes per move: deterministic, replay-safe
INF = 10 ** 9

def _sq(r, f):
    return r * 4 + f // 2 if 0 <= r < 8 and 0 <= f < 8 and (r + f) % 2 == 0 else -1

STEP = []; JUMP = []
for s in range(32):
    r, f = s // 4, 2 * (s % 4) + (s // 4 & 1)
    st = []; jp = []
    for dr, df in ((1, -1), (1, 1), (-1, -1), (-1, 1)):
        m = _sq(r + dr, f + df); l = _sq(r + 2 * dr, f + 2 * df)
        st.append(m); jp.append((m, l) if m >= 0 and l >= 0 else None)
    STEP.append(tuple(st)); JUMP.append(tuple(jp))

EDGE = sum(1 << s for s in range(32) if 2 * (s % 4) + (s // 4 & 1) in (0, 7))
ADV = (0, 2, 5, 9, 14, 20, 27)

def _mkB(t, mm, mk, fm, fk):
    return (mm, mk, fm, fk) if t > 0 else (fm, fk, mm, mk)

def _apply(B, t, s, q):
    um, uk, dm, dk = B
    mm, mk, fm, fk = (um, uk, dm, dk) if t > 0 else (dm, dk, um, uk)
    if (mk >> s) & 1:
        mk = mk & ~(1 << s) | (1 << q)
    else:
        mm = mm & ~(1 << s) | (1 << q)
        if q // 4 == (7 if t > 0 else 0):
            mm &= ~(1 << q); mk |= 1 << q
    return _mkB(t, mm, mk, fm, fk)

def _jump(t, s, king, mm, mk, fm, fk, path, acc):
    foe = fm | fk; occ = mm | mk | foe
    dirs = range(4) if king else ((0, 1) if t > 0 else (2, 3))
    grew = False
    for d in dirs:
        j = JUMP[s][d]
        if not j: continue
        mid, land = j
        if (foe >> mid) & 1 and not (occ >> land) & 1:
            grew = True
            nmm, nmk, nfm, nfk = mm, mk, fm, fk
            if king: nmk = nmk & ~(1 << s) | (1 << land)
            else: nmm = nmm & ~(1 << s) | (1 << land)
            if (nfm >> mid) & 1: nfm &= ~(1 << mid)
            else: nfk &= ~(1 << mid)
            if not king and land // 4 == (7 if t > 0 else 0):
                nmk |= 1 << land; nmm &= ~(1 << land)
                acc.append((path + (land,), _mkB(t, nmm, nmk, nfm, nfk)))
            else:
                _jump(t, land, king, nmm, nmk, nfm, nfk, path + (land,), acc)
    if not grew and len(path) > 1:
        acc.append((path, _mkB(t, mm, mk, fm, fk)))

def gen(B, t):
    um, uk, dm, dk = B
    mm, mk, fm, fk = (um, uk, dm, dk) if t > 0 else (dm, dk, um, uk)
    caps = []
    x = mm | mk
    while x:
        l = x & -x; s = l.bit_length() - 1; x ^= l
        _jump(t, s, bool((mk >> s) & 1), mm, mk, fm, fk, (s,), caps)
    if caps: return caps, True
    occ = mm | mk | fm | fk
    out = []
    x = mm | mk
    while x:
        l = x & -x; s = l.bit_length() - 1; x ^= l
        dirs = range(4) if (mk >> s) & 1 else ((0, 1) if t > 0 else (2, 3))
        for d in dirs:
            q = STEP[s][d]
            if q >= 0 and not (occ >> q) & 1:
                out.append(((s, q), _apply(B, t, s, q)))
    return out, False

def _mob(B, t):
    um, uk, dm, dk = B
    mm, mk, fm, fk = (um, uk, dm, dk) if t > 0 else (dm, dk, um, uk)
    occ = mm | mk | fm | fk; foe = fm | fk; n = 0
    x = mm | mk
    while x:
        l = x & -x; s = l.bit_length() - 1; x ^= l
        dirs = range(4) if (mk >> s) & 1 else ((0, 1) if t > 0 else (2, 3))
        for d in dirs:
            q = STEP[s][d]
            if q >= 0 and not (occ >> q) & 1: n += 1
            j = JUMP[s][d]
            if j and (foe >> j[0]) & 1 and not (occ >> j[1]) & 1: n += 1
    return n

def ev(B):
    um, uk, dm, dk = B
    s = 100 * (um.bit_count() - dm.bit_count()) + 300 * (uk.bit_count() - dk.bit_count())
    x = um
    while x:
        l = x & -x; s += ADV[(l.bit_length() - 1) // 4]; x ^= l
    x = dm
    while x:
        l = x & -x; s -= ADV[7 - (l.bit_length() - 1) // 4]; x ^= l
    s += 6 * ((um & 0xF).bit_count() - (dm >> 28).bit_count())
    s += 3 * (((um | uk) & EDGE).bit_count() - ((dm | dk) & EDGE).bit_count())
    x = um
    while x:
        l = x & -x; r = (l.bit_length() - 1) // 4; x ^= l
        if not (dm | dk) & (~0 << (r * 4 + 4)) & 0xFFFFFFFF: s += 20 + 4 * r
    x = dm
    while x:
        l = x & -x; r = (l.bit_length() - 1) // 4; x ^= l
        if not (um | uk) & ((1 << (r * 4)) - 1): s -= 20 + 4 * (7 - r)
    s += 2 * (_mob(B, 1) - _mob(B, -1))
    return s

TT = {}
KILL = {}
HIST = {}
N = [0]
LIM = [10 ** 18]

class Abort(Exception): pass

def neg(B, t, d, a, b, c=0, ply=0):
    # c = plies since last capture on this line; 40 quiet plies draws the game.
    N[0] += 1
    if N[0] & 1023 == 0 and N[0] > LIM[0]: raise Abort
    # TT key carries c only where the draw can bite inside the horizon (c>=28);
    # below that no searched line reaches 40 quiet plies, so values are c-free.
    ent = TT.get((B, t, c if c >= 28 else 0)) if d > 0 else None
    if ent and ent[0] >= d:
        _, val, fl, _ = ent
        if fl == 0: return val
        if fl == 1: a = max(a, val)
        else: b = min(b, val)
        if a >= b: return val
    moves, caps = gen(B, t)
    if not moves: return -100000 - d
    if d <= 0 and not caps: return ev(B) * t
    ttpath = ent[3] if ent else None
    kills = KILL.get(ply, ())
    def okey(item):
        path, nb = item
        if path == ttpath: return (4, 0)
        um, uk, dm, dk = nb
        foe_left = (dm | dk) if t > 0 else (um | uk)
        if caps: return (3, -foe_left.bit_count())
        if path in kills: return (2, 0)
        return (1, HIST.get((t, path[0], path[-1]), 0))
    moves.sort(key=okey, reverse=True)
    best = -INF; bp = None; a0 = a
    nd = d - 1 if not caps else d
    if d <= 0: nd = 0
    for i, (path, nb) in enumerate(moves):
        nc = 0 if caps else c + 1
        if nc >= 40:
            v = 0  # the move completes 40 quiet plies: drawn at once
        elif i == 0:
            v = -neg(nb, -t, nd, -b, -a, nc, ply + 1)
        else:
            v = -neg(nb, -t, nd, -a - 1, -a, nc, ply + 1)  # PVS null window
            if a < v < b:
                v = -neg(nb, -t, nd, -b, -a, nc, ply + 1)
        if v > best: best = v; bp = path
        if v > a: a = v
        if a >= b:
            if not caps:
                kl = KILL.setdefault(ply, [])
                if path not in kl:
                    kl.insert(0, path); del kl[2:]
                k = (t, path[0], path[-1])
                HIST[k] = HIST.get(k, 0) + d * d
            break
    if d > 0:
        fl = 2 if best <= a0 else (1 if best >= b else 0)
        TT[(B, t, c if c >= 28 else 0)] = (d, best, fl, bp)
    return best

def choose(B, t, budget=BUDGET, c0=0):
    N[0] = 0
    moves, _ = gen(B, t)
    if len(moves) == 1: return moves[0][0], 0, 0
    best = moves[0][0]; done = 0
    LIM[0] = budget
    try:
        for d in range(1, 25):
            a = -INF; bv = -INF; bp = best
            for path, nb in gen(B, t)[0]:
                v = -neg(nb, -t, d - 1, -INF, -a, 0 if _iscap(nb, B) else c0 + 1, 1)
                if v > bv: bv = v; bp = path
                if v > a: a = v
            best = bp; done = d
            if N[0] > budget: break
    except Abort:
        pass
    finally:
        LIM[0] = 10 ** 18
    return best, N[0], done

def _iscap(nb, B):
    # a root move is a capture iff the total piece count fell
    return (B[0] | B[1] | B[2] | B[3]).bit_count() != (nb[0] | nb[1] | nb[2] | nb[3]).bit_count()

# ---- env I/O glue ----
FILES = "abcdefgh"

def post(env_url, path, body):
    req = urllib.request.Request(env_url + path, data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    with urllib.request.urlopen(req) as res:
        return json.load(res)

def parse_pos(position):
    parts = position.split()
    um = uk = dm = dk = 0
    for i, ch in enumerate(parts[0]):
        if ch == 'b': um |= 1 << i
        elif ch == 'B': uk |= 1 << i
        elif ch == 'w': dm |= 1 << i
        elif ch == 'W': dk |= 1 << i
    return (um, uk, dm, dk), (1 if parts[1] == 'b' else -1), int(parts[2])

def sqname(s):
    return FILES[2 * (s % 4) + (s // 4 & 1)] + str(s // 4 + 1)

def sqidx(name):
    return (int(name[1]) - 1) * 4 + (ord(name[0]) - 97) // 2

def path_of(move):
    return tuple(sqidx(move[i:i + 2]) for i in range(0, len(move), 2))

def bud_for(B):
    # Fixed node budget per move, sized by material (deterministic: a
    # function of the position only, never of a clock). Midgame depth 5
    # costs ~4.3k nodes and depth 6 ~17k, so 8k buys depth 5 there; in
    # thin positions nodes are ~3x cheaper, so the budget grows and the
    # search goes deeper exactly where conversion is decided.
    p = (B[0] | B[1] | B[2] | B[3]).bit_count()
    return 8000 if p > 12 else (12000 if p > 8 else 20000)

def choose_move(position, legal):
    B, t, c0 = parse_pos(position)
    genmap = {p: nb for p, nb in gen(B, t)[0]}
    cands = [(p, genmap[p]) for p in (path_of(m) for m in legal) if p in genmap]
    if not cands:
        return legal[0]  # movegen disagrees entirely: play the first legal move
    if len(cands) == 1:
        return legal[[path_of(m) for m in legal].index(cands[0][0])]
    best = None; bv = -INF
    N[0] = 0
    bud = bud_for(B)
    LIM[0] = bud
    try:
        for d in range(1, 25):
            a = -INF; bv = -INF; bp = best
            for path, nb in cands:
                nc = 0 if _iscap(nb, B) else c0 + 1
                if nc >= 40:
                    v = 0
                else:
                    v = -neg(nb, -t, d - 1, -INF, -a, nc, 1)
                if v > bv: bv = v; bp = path
                if v > a: a = v
            best = bp
            if N[0] > bud: break
    except Abort:
        pass
    finally:
        LIM[0] = 10 ** 18
    if best is None: best = cands[0][0]
    return ''.join(sqname(s) for s in best)

def main():
    env_url = os.environ.get("MAKEFUN_ENV_URL") or sys.exit("MAKEFUN_ENV_URL is not set")
    while True:
        g = post(env_url, "/game", {})
        if g["status"] == "done":
            break
        while g["status"] == "your_move":
            mv = choose_move(g["position"], g["legal_moves"])
            g = post(env_url, "/move", {"game": g["game"], "move": mv})
        print(f"game {g['game']}: {g['outcome']} by {g['reason']}", file=sys.stderr)
    print(f"done: {g.get('wins')} won, {g.get('draws')} drawn, {g.get('losses')} lost",
          file=sys.stderr)

if __name__ == "__main__":
    main()

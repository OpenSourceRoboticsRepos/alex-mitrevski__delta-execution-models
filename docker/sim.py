# -*- coding: utf-8 -*-
"""Headless stand-in for the MT_UseCases Unreal Engine "table" use case.

The original data comes from an Unreal Engine 4 physics simulation (Windows,
not redistributable).  This script reproduces the *interface* of that
simulation for the rule_learner scripts:

  * random mode       -> data/<obj>_<inst>.log      (Scenario::GetDeltaData format,
                                                     24 numbers per object + success label)
  * rotation_optimised-> data/<obj>_<inst>_gsm.log  (poses: random position, rotation
                                                     from solve_delta_without_gsm.py)
  * optimised (eval)  -> calls solve_delta.py through initial_guess.log /
                         optimised_guess.log / keys.txt exactly as
                         Scenario::GenerateOptimisedPoses does, and evaluates the
                         returned poses; compares with uniformly random poses.

Physics is replaced by a simple geometric drop model (documented in the log):
the manipulated cylinder is released above the table at the requested pose and
falls vertically; if its footprint overlaps a static object it knocks it over
(failure); if it lands closer than NEAR_GAP cm to a static object it brushes it
and displaces it with probability P_BRUSH (failure); otherwise it may tip over
with a height-dependent probability.  Success uses the same test as
TableScenario::IsSuccessful (on table, between the two statics, yaw straight,
statics not moved, 5 cm / 10 deg tolerances).

Units: Unreal centimetres / degrees.  Python 2.7 (as the rule_learner).
"""
import os
import sys
import subprocess
import numpy as np

TABLE_Z = 75.0
TRANS_TOL = 5.0
ROT_TOL = 10.0
NEAR_GAP = 1.0
P_BRUSH = 0.4

# footprint (dx, dy) and height of the assumed object models [cm]
SIZES = {
    'cylinder': (7.7, 7.7, 23.0),   # manipulated pringles can
    'bottle1': (8.5, 8.5, 24.0),
    'bottle2': (8.0, 8.0, 24.5),
    'book': (15.0, 21.0, 3.0),
    'cup': (8.0, 8.0, 9.5),
    'glass': (7.0, 7.0, 11.0),
}

# static objects of MT_UseCases/Content/scenario_descriptions/table/*.xml (x, y)
SCENES = {
    'A': [('bottle1', -65.0, -20.5), ('bottle2', -40.0, -19.5)],
    'B': [('book', -70.0, -20.0), ('bottle1', -35.0, -20.0)],
    'C': [('cup', -90.0, -15.0), ('book', -55.0, -20.0), ('book', -20.0, -20.0)],
    'F': [('glass', -90.0, -10.0), ('glass', -70.0, -7.0), ('glass', -10.0, -35.0),
          ('cup', -60.0, -10.0), ('cup', -40.0, -10.0), ('cup', -30.0, -10.0),
          ('bottle1', -80.0, -30.0), ('bottle2', -10.0, -20.0),
          ('book', -60.0, -30.0), ('book', -25.0, -35.0)],
}
# sampling limits of the manipulated object (x, y from the XML; z = release
# height of the object's bottom above the table, see the log)
LIMITS = {'x': (-75.0, -20.0), 'y': (-25.0, -15.0), 'z': (TABLE_Z + 1.0, TABLE_Z + 10.0)}


class Obj(object):
    def __init__(self, kind, x, y, z, yaw=0.0):
        self.kind = kind
        self.x, self.y, self.z = x, y, z
        self.roll = self.pitch = 0.0
        self.yaw = yaw

    def box(self):
        dx, dy, h = SIZES[self.kind]
        return [self.x - dx / 2., self.y - dy / 2., self.z, self.x + dx / 2., self.y + dy / 2., self.z + h]

    def pose(self):
        return [self.x, self.y, self.z, self.roll, self.pitch, self.yaw]

    def copy(self):
        o = Obj(self.kind, self.x, self.y, self.z, self.yaw)
        o.roll, o.pitch = self.roll, self.pitch
        return o


def statics_of(scene):
    return [Obj(k, x, y, TABLE_Z) for (k, x, y) in SCENES[scene]]


def xy_gap(b1, b2):
    gx = max(b2[0] - b1[3], b1[0] - b2[3])
    gy = max(b2[1] - b1[4], b1[1] - b2[4])
    if gx < 0 and gy < 0:
        return max(gx, gy)          # negative: penetration
    return max(gx, gy)


def drop(manip, statics, rng):
    """Returns final manip and statics after the (stand-in) physics."""
    m = manip.copy()
    finals = [s.copy() for s in statics]
    mb = manip.box()
    tipped = False
    for s in finals:
        g = xy_gap(mb, s.box())
        if g < 0.0:                       # lands on the object: knocks it over
            s.x += 8.0 * np.sign(s.x - m.x + 1e-9)
            s.roll = 90.0
            tipped = True
        elif g < NEAR_GAP and rng.uniform() < P_BRUSH:
            s.x += 6.0 * np.sign(s.x - m.x + 1e-9)
    h = manip.z - TABLE_Z
    if not tipped and rng.uniform() < 0.02 + 0.08 * h / 10.0:
        tipped = True
    m.z = TABLE_Z
    m.x += rng.normal(0.0, 0.3)
    m.y += rng.normal(0.0, 0.3)
    if tipped:
        m.roll = 90.0
        m.yaw = rng.uniform(30.0, 150.0)
        m.x += rng.uniform(-6.0, 6.0)
    return m, finals


def is_between(b1, b2, b3):
    left, right = (b2, b3) if b2[3] < b3[3] else (b3, b2)
    return b1[0] > left[3] - TRANS_TOL and b1[3] < right[0] + TRANS_TOL


def is_success_pair(m_final, s_init, s_final, i, j):
    mb = m_final.box()
    if m_final.roll != 0.0:
        mb[5] = mb[2] + SIZES['cylinder'][0]
    on_table = abs(mb[2] - s_final[j].box()[2]) < TRANS_TOL and m_final.roll == 0.0
    between = is_between(mb, s_final[i].box(), s_final[j].box())
    straight = abs(m_final.yaw) < ROT_TOL or abs(m_final.yaw - 360.0) < ROT_TOL
    same = all(np.linalg.norm(np.array(s_init[k].pose()[:3]) - np.array(s_final[k].pose()[:3])) < TRANS_TOL
               and abs(s_final[k].roll) < ROT_TOL for k in (i, j))
    return on_table and between and straight and same


def is_success(m_final, s_init, s_final):
    """TableScenario::UpdateTrials: success w.r.t. any pair of statics."""
    n = len(s_init)
    for i in range(n):
        for j in range(i + 1, n):
            if is_success_pair(m_final, s_init, s_final, i, j):
                return True
    return False


def fmt(v):
    return ' '.join('%f' % x for x in v)


def delta_row(m0, m1, s0, s1, label):
    vals = []
    for a, b in [(m0, m1)] + list(zip(s0, s1)):
        bb = b.box()
        if b.roll != 0.0:
            bb[5] = bb[2] + SIZES[b.kind][0]
        vals += a.pose() + b.pose() + a.box() + bb
    return fmt(vals) + ' ' + ('1' if label else '0')


def random_manip(rng, yaw=0.0):
    return Obj('cylinder', rng.uniform(*LIMITS['x']), rng.uniform(*LIMITS['y']), rng.uniform(*LIMITS['z']), yaw)


def write_initial_guess(path, manip, statics):
    vals = []
    for o in [manip] + statics:
        vals += o.pose() + o.box()
    with open(os.path.join(path, 'initial_guess.log'), 'w') as f:
        f.write('\n'.join('%f' % x for x in vals) + '\n')


def call_script(path, script, keys):
    with open(os.path.join(path, 'keys.txt'), 'w') as f:
        f.write(keys)
    open(os.path.join(path, 'optimised_guess.log'), 'w').close()
    with open(os.devnull, 'w') as dn:
        rc = subprocess.call(['python', script], cwd=path, stdout=dn, stderr=subprocess.STDOUT)
    poses = []
    if rc == 0:
        d = np.genfromtxt(os.path.join(path, 'optimised_guess.log'))
        if d.size:
            poses = list(np.atleast_2d(d))
    return rc, poses


def mode_random(path, out, n, rng):
    lines = []
    for _ in range(n):
        s0 = statics_of('A')
        m0 = random_manip(rng)
        m1, s1 = drop(m0, s0, rng)
        lines.append(delta_row(m0, m1, s0, s1, is_success(m1, s0, s1)))
    with open(out, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    labels = [int(l[-1]) for l in lines]
    print('[sim] random mode: %d trials, %d successes (%.1f%%) -> %s' % (n, sum(labels), 100. * sum(labels) / n, out))


def mode_gsm(path, out, n, rng, keys):
    """rotation_optimised: random position, rotation from solve_delta_without_gsm.py (pose cache)."""
    lines, cache, calls, fails = [], [], 0, 0
    for _ in range(n):
        s0 = statics_of('A')
        m0 = random_manip(rng)
        if not cache:
            write_initial_guess(path, m0, s0)
            rc, cache = call_script(path, 'solve_delta_without_gsm.py', keys)
            calls += 1
            if rc != 0:
                fails += 1
        if cache:
            p = cache.pop(0)
            m0.roll, m0.pitch, m0.yaw = 0.0, 0.0, float(p[5]) % 360.0
            if m0.yaw > 180.0:
                m0.yaw -= 360.0
        m1, s1 = drop(m0, s0, rng)
        if abs(m0.yaw) >= ROT_TOL:
            m1.yaw = m0.yaw
        lines.append(delta_row(m0, m1, s0, s1, is_success(m1, s0, s1)))
    with open(out, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    labels = [int(l[-1]) for l in lines]
    print('[sim] rotation_optimised mode: %d trials, %d successes (%.1f%%), %d optimiser calls (%d errors) -> %s'
          % (n, sum(labels), 100. * sum(labels) / n, calls, fails, out))


def mode_eval(path, scene, n, attempts, rng, keys):
    """optimised: poses from solve_delta.py vs uniformly random poses."""
    res = {'learned_first': 0, 'learned_trial': 0, 'random_first': 0, 'random_trial': 0,
           'calls': 0, 'errors': 0, 'empty': 0}
    cache = []
    for _ in range(n):
        ok_l, ok_r = False, False
        for a in range(attempts):
            s0 = statics_of(scene)
            m_start = random_manip(rng)
            if not cache:
                write_initial_guess(path, m_start, s0)
                rc, cache = call_script(path, 'solve_delta.py', keys)
                res['calls'] += 1
                if rc != 0:
                    res['errors'] += 1
                elif not cache:
                    res['empty'] += 1
            if cache:
                p = cache.pop(0)
                m0 = Obj('cylinder', float(p[0]), float(p[1]), max(float(p[2]), TABLE_Z + 0.5), 0.0)
                m1, s1 = drop(m0, s0, rng)
                succ = is_success(m1, s0, s1)
            else:
                succ = False
            if a == 0 and succ:
                res['learned_first'] += 1
            ok_l = ok_l or succ
            # random baseline (same limits as the random data-collection mode)
            mr = random_manip(rng)
            m1, s1 = drop(mr, statics_of(scene), rng)
            succ_r = is_success(m1, statics_of(scene), s1)
            if a == 0 and succ_r:
                res['random_first'] += 1
            ok_r = ok_r or succ_r
        res['learned_trial'] += int(ok_l)
        res['random_trial'] += int(ok_r)
    print('[eval] scene %s: trials=%d attempts/trial=%d | learned: first-attempt %.0f%%, trial %.0f%% | '
          'random: first-attempt %.0f%%, trial %.0f%% | solve_delta calls=%d errors=%d empty=%d'
          % (scene, n, attempts, 100. * res['learned_first'] / n, 100. * res['learned_trial'] / n,
             100. * res['random_first'] / n, 100. * res['random_trial'] / n,
             res['calls'], res['errors'], res['empty']))
    return res


if __name__ == '__main__':
    mode = sys.argv[1]
    path = sys.argv[2]
    rng = np.random.RandomState(int(os.environ.get('SEED', '0')))
    np.random.seed(int(os.environ.get('SEED', '0')) + 1)
    if mode == 'random':
        mode_random(path, sys.argv[3], int(sys.argv[4]), rng)
    elif mode == 'gsm':
        mode_gsm(path, sys.argv[3], int(sys.argv[4]), rng, 'pringles\ntable\n3')
    elif mode == 'eval':
        mode_eval(path, sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), rng, 'pringles\ntable\n3')

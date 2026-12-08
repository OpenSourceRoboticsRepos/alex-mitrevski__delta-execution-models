# Parses the [eval] lines written by sim.py and prints the final [demo] RESULT line.
# PASS = every scene ran without solve_delta.py errors and the learned model's
# first-attempt success rate is higher than the random-pose baseline in every scene.
import re
import sys
ok, rows = True, 0
for line in open(sys.argv[1]):
    m = re.search(r'scene (\w+).*learned: first-attempt (\d+)%, trial (\d+)%.*'
                  r'random: first-attempt (\d+)%, trial (\d+)%.*errors=(\d+)', line)
    if not m:
        continue
    rows += 1
    s = m.group(1)
    lf, lt, rf, rt, err = [int(g) for g in m.groups()[1:]]
    better = lf > rf
    print('[demo] scene %s: learned %d%% vs random %d%% (first attempt) -> %s%s'
          % (s, lf, rf, 'better' if better else 'NOT better', '' if err == 0 else ', %d script errors' % err))
    ok = ok and better and err == 0
print('[demo] RESULT: %s' % ('PASS' if ok and rows > 0 else 'FAIL'))

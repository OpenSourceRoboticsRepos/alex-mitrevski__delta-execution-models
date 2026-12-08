#!/bin/bash
# Headless demo of rule_learner (delta execution models, ICRA 2017) on synthetic
# table-scenario data produced by docker/sim.py (stand-in for the UE4 simulation).
set -u
N_SAMPLES=${N_SAMPLES:-300}
N_GSM=${N_GSM:-150}
N_EVAL=${N_EVAL:-50}
ATTEMPTS=${ATTEMPTS:-5}
SCENES=${SCENES:-"A B C"}
export SEED=${SEED:-0}
W=/work/rule_learner

# 1. CouchDB 1.6 (needed by knowledge_base.py / delta_memory)
mkdir -p /var/run/couchdb /tmp/couch && chown couchdb /var/run/couchdb /tmp/couch
su couchdb -s /bin/sh -c 'cd /tmp/couch && couchdb -b -o /tmp/couch/out -e /tmp/couch/err' >/dev/null
for i in $(seq 1 30); do curl -sf localhost:5984/ >/dev/null && break; sleep 1; done
curl -sf localhost:5984/ >/dev/null || { echo "[demo] CouchDB did not start"; echo "[demo] RESULT: FAIL"; exit 1; }
echo "[demo] CouchDB up: $(curl -s localhost:5984/ | head -c 60)"

# 2. writable copy of rule_learner; set the 'path' variable as the README asks
rm -rf $W; mkdir -p /work; cp -r /opt/delta/rule_learner_src $W
mkdir -p $W/data/learned_mappings
sed -i "s|^path = 'path to rule_learner'|path = '$W/'|" $W/solve_delta.py $W/solve_delta_without_gsm.py
cd $W
t0=$(date +%s)

# 3. random data collection (UE 'random' mode stand-in)
python /opt/delta/docker/sim.py random $W data/pringles_table.log $N_SAMPLES || { echo "[demo] RESULT: FAIL"; exit 1; }

# 4. learn symbolic + geometric model
printf 'pringles\ntable\n' > keys.txt
echo "[demo] running problem_learner.py ..."
python problem_learner.py > /work/problem_learner.out 2>&1 || { tail -20 /work/problem_learner.out; echo "[demo] RESULT: FAIL"; exit 1; }
python /opt/delta/docker/inspect_model.py

# 5. GSM data collection (UE 'rotation_optimised' mode stand-in, calls solve_delta_without_gsm.py)
python /opt/delta/docker/sim.py gsm $W data/pringles_table_gsm.log $N_GSM || { echo "[demo] RESULT: FAIL"; exit 1; }

# 6. learn the geometric sampling model (GSM)
printf 'pringles\ntable\n2.0\n' > keys.txt
echo "[demo] running gsm_learner.py ..."
python gsm_learner.py > /work/gsm_learner.out 2>&1 || { tail -20 /work/gsm_learner.out; echo "[demo] RESULT: FAIL"; exit 1; }
echo "[demo] GSM stored in delta_memory"

# 7. evaluation (UE 'optimised' mode stand-in, calls solve_delta.py)
python /opt/delta/docker/sim.py eval $W A 1 1 >/dev/null 2>&1  # warm-up
: > /work/eval.out
for s in $SCENES; do
  python /opt/delta/docker/sim.py eval $W $s $N_EVAL $ATTEMPTS | tee -a /work/eval.out
done
echo "[demo] total time $(( $(date +%s) - t0 )) s"
python /opt/delta/docker/summarise.py /work/eval.out

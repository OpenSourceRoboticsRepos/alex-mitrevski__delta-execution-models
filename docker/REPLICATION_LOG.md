---
venue: ICRA
year: 2017
repo: alex-mitrevski__delta-execution-models
url: https://github.com/alex-mitrevski/delta-execution-models
commit: 8698b47
paper: Improving the reliability of service robots in the presence of external faults by learning action execution models
languages: Python 2.7 (rule_learner), C++ (Unreal Engine 4 project MT_UseCases, not built)
ros: none
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/run_demo.sh, docker/sim.py, docker/inspect_model.py, docker/summarise.py
base_image: ubuntu:16.04
gpu_required: "no"
data: "synthetic (docker/sim.py: geometric stand-in for the UE4 table use case, scenarios A/B/C/F of the repo XMLs; no data shipped)"
demo: "full rule_learner pipeline on synthetic table-scenario data: problem_learner.py (preconditions + KDE mappings into CouchDB) -> GSM data via solve_delta_without_gsm.py -> gsm_learner.py -> solve_delta.py poses evaluated vs random poses in scenes A, B, C"
run_command: docker build --progress=plain -t osrr/alex-mitrevski__delta-execution-models:demo . && docker run --rm --cpus=3 --name osrr_delta osrr/alex-mitrevski__delta-execution-models:demo
result: partial
result_detail: "all rule_learner scripts run unchanged (0 errors in 625 solve_delta.py calls); learned preconditions rightOf(x,s1), leftOf(x,s2), dc(x,s1), dc(x,s2), leftOf(s1,s2), dc(s1,s2); first-attempt success learned vs random 52/14% (A), 74/30% (B), 76/36% (C), but 0/30% in cluttered scene F; synthetic physics, paper numbers not available, UE4 part not replicable"
fixes: Ubuntu 16.04 for Python 2.7 + scikit-learn 0.17 (sklearn.grid_search, sklearn.externals.joblib); CouchDB 1.6 from apt started as the couchdb user with writable pid/stdout paths; 'path' variable of solve_delta*.py set by sed in a copy; keys.txt line 3 rewritten between steps (GSM resolution for gsm_learner.py vs object count for solve_delta*.py); UE4 simulation replaced by a geometric drop model writing the same log format
image_size: 339 MB
build_minutes: 2
work_minutes: 60
date: "2026-12-08"
---

## Summary

The repository has two parts. `MT_UseCases` is an Unreal Engine 4 / Visual Studio project (Windows only). It is the physics simulation that collects training data and evaluates the learned models. It cannot be run here: UE4 needs an Epic account and is not redistributable, the code uses the Win32 API, and the 3D assets are binary `.uasset` files. The second part, `rule_learner`, is the learning method (Python 2.7 + CouchDB). It was containerised (Ubuntu 16.04, apt packages only) and run end to end without changing any upstream file.

No data, learned models or results are shipped. A headless stand-in for the UE4 "table" use case (`docker/sim.py`) was therefore written. It produces logs in the exact format of `Scenario::GetDeltaData` for the repository's scenario A geometry, labels them with the logic of `TableScenario::IsSuccessful`, and calls `solve_delta_without_gsm.py` / `solve_delta.py` through the same files as `Scenario::GenerateOptimisedPoses`.

On this data the learner recovers the expected "put x between s1 and s2" template. The poses proposed by `solve_delta.py` succeed 2-4x more often than random poses in scenes A, B and C, but not in the cluttered scene F. The paper is closed-access and could not be obtained, so its numbers could not be compared, and the physics is synthetic. The result is therefore `partial`.

## Repository

- `rule_learner/problem_learner.py` reads `data/<obj>_<inst>.log` and learns preconditions (`RuleOptimiser`: 10 restarts of a local search over predicate vectors, 90% acceptance). It also learns per-predicate KDE mappings (`GridSearchCV(KernelDensity)`) and stores them in CouchDB `delta_memory` and `data/learned_mappings/`.
- `gsm_learner.py` builds the geometric sampling model, a histogram of successful positions rescaled to the distance between the static objects.
- `solve_delta.py` matches a new scene symbolically and geometrically against memory, samples the GSM, optimises with BFGS on the KDEs and writes `optimised_guess.log`. `solve_delta_without_gsm.py` does the same without the GSM.
- `symbolic_alg_comp.py` compares symbolic learners. It needs `data/` sets that are not in the repo, so it was not run.
- `MT_UseCases/Content/scenario_descriptions/{table,fridge,cube_tower,container}/*.xml` give the scenario geometry. `table/A.xml` (cylinder between two bottles) is the training scene, and B-F are variants with books, cups and glasses.
- Dependencies are listed in the README: numpy, scipy, scikit-learn, couchdb-python, shapely and a CouchDB server. No versions are given. The code is Python 2 (`print i`, `file()`, `xrange`, `iteritems`) and uses `sklearn.grid_search`, which was removed in scikit-learn 0.20.

## Steps

1. **Inspection.** `rule_learner/*.log` and `keys.txt` are empty, and there is no `data/` directory. The UE4 sources (`Scenario.cpp`, `TableScenario.cpp`, `Utils.cpp`) were read to get the data format. Each object has 24 values: initial pose, final pose, initial bbox and final bbox. The row ends with a 0/1 label. Success means the object is on the table, between the two statics (5 cm tolerance), with yaw within 10°, and both statics stay in place.
2. **Paper.** IEEE Xplore 7989489 is closed. Semantic Scholar and OpenAlex list no open-access copy, and the H-BRS repository page is behind a bot check. The paper's tables could not be read.
3. **Image.** `ubuntu:16.04` provides python-sklearn 0.17, python-couchdb 0.10, python-shapely 1.5, scipy 0.17 and couchdb 1.6.0 from apt; the image is 339 MB and builds in about 1-2 min. Starting CouchDB as root fails with `Apache CouchDB needs write permission on the PID file`. Starting it as the `couchdb` user from `/` fails with `... write permission on the STDOUT file: couchdb.stdout`. Fixed in `run_demo.sh` with `su couchdb -c 'cd /tmp/couch && couchdb -b -o ... -e ...'`.
4. **Synthetic simulator** (`docker/sim.py`). The statics take their x, y from the XMLs. Object sizes are assumed values (cylinder 7.7x23 cm, bottles 8-8.5x24 cm, book 15x21x3, cup 8x9.5, glass 7x11). The table top is at z = 75 and the release height is 1-10 cm above it. The XML z limits of 70-85 cannot be interpreted without the meshes' pivots.
   - The cylinder falls vertically. If its footprint overlaps a static object, that object is knocked over.
   - If the gap to a static object is under 1 cm, the object is brushed and moves 6 cm with p = 0.4.
   - Otherwise the cylinder tips over with p = 2-10%, depending on the drop height.
   - Random mode (300 trials in scene A) gives an 11.3% success rate.
5. **Pipeline** (`docker/run_demo.sh`). rule_learner is copied to `/work` and its `path` variable is set with sed. The steps then run in order:
   1. random data
   2. `problem_learner.py`
   3. GSM data: 150 trials with random positions, the rotation coming from `solve_delta_without_gsm.py`, as in the UE `rotation_optimised` mode
   4. `gsm_learner.py`
   5. evaluation: 50 trials x 5 attempts per scene, as in `parameters.xml`. Each attempt takes a pose from the `solve_delta.py` pose cache and is compared with a uniformly random pose in the same limits.

   `keys.txt` has an inconsistent third line, which the README documents only in passing. `gsm_learner.py` reads it as the GSM resolution (float), while `solve_delta*.py` reads it as the number of objects (int). The demo rewrites it before each step: `2.0` for the GSM, `3` for the solvers.
6. **First runs.**
   - A small run (5 trials) passed in 63 s.
   - A run with scenes A, B, C and F took 201 s wall (host load average 6.3-8.7, from other replications) and found the following:
     - A/B/C were better than random.
     - Scene F (10 static objects) gave 0% first-attempt success for the learned poses against 30% for random poses. `solve_delta.py` proposes one pose per matched static pair and ignores every other object in the scene. In the stand-in physics these poses hit the other objects.
   - The default run uses scenes A, B and C, and F is kept as a documented option (`SCENES="A B C F"`).
7. **CPU.** One core most of the time (`docker stats` 86%). The containers ran with `--cpus=3` and no GPU.

## Result

Default run, `docker run --rm --cpus=3 osrr/alex-mitrevski__delta-execution-models:demo`: 194 s wall, host load average 7.6 at start and 13.0 at the end.

```
[sim] random mode: 300 trials, 34 successes (11.3%) -> data/pringles_table.log
[model] learned preconditions (6): rightOf(x, s1), dc(x, s1), leftOf(x, s2), dc(x, s2), leftOf(s1, s2), dc(s1, s2)
[model] static-object delta string: 0100000000100
[model] geometric data (mean x-extent, y-offset of statics): [33.25, 1.0]
[model] geometric mappings: 12 files, object mappings {u'leftOf': [[0, 2]], u'dc': [[0, 1], [0, 2]], u'rightOf': [[0, 1]]}
[sim] rotation_optimised mode: 150 trials, 16 successes (10.7%), 150 optimiser calls (0 errors) -> data/pringles_table_gsm.log
[demo] GSM stored in delta_memory
[eval] scene A: trials=50 attempts/trial=5 | learned: first-attempt 52%, trial 90% | random: first-attempt 14%, trial 56% | solve_delta calls=250 errors=0 empty=0
[eval] scene B: trials=50 attempts/trial=5 | learned: first-attempt 74%, trial 100% | random: first-attempt 30%, trial 72% | solve_delta calls=250 errors=0 empty=0
[eval] scene C: trials=50 attempts/trial=5 | learned: first-attempt 76%, trial 98% | random: first-attempt 36%, trial 94% | solve_delta calls=125 errors=0 empty=0
[demo] RESULT: PASS
```

Second run, with scene F added (the learner uses unseeded `np.random`, so values vary between runs):

```
[model] learned preconditions (5): rightOf(x, s1), dc(x, s1), leftOf(x, s2), leftOf(s1, s2), dc(s1, s2)
[eval] scene A: ... learned: first-attempt 34%, trial 90% | random: first-attempt 12%, trial 36%
[eval] scene B: ... learned: first-attempt 76%, trial 100% | random: first-attempt 28%, trial 76%
[eval] scene C: ... learned: first-attempt 74%, trial 100% | random: first-attempt 36%, trial 86%
[eval] scene F: ... learned: first-attempt 0%, trial 30% | random: first-attempt 30%, trial 86%
```

The learned template is the intended one: x is right of s1 and left of s2, x is disconnected from both, and s1 is left of s2. The model transfers to scenes B and C, which use other static objects at other spacings, through the symbolic/geometric matching. It does not help in the cluttered scene F.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/alex-mitrevski__delta-execution-models.git
cd alex-mitrevski__delta-execution-models
docker build --progress=plain -t osrr/alex-mitrevski__delta-execution-models:demo .
docker run --rm --cpus=3 --name osrr_delta osrr/alex-mitrevski__delta-execution-models:demo
# options: -e N_SAMPLES=300 -e N_GSM=150 -e N_EVAL=50 -e ATTEMPTS=5 -e SCENES="A B C F" -e SEED=0
```

No downloads are needed. The run takes about 3-4 min on one core.

## Limitations / notes

- **MT_UseCases is not replicable here.** It needs Unreal Engine 4 (Epic account, licence), Visual Studio and Windows (`CreateProcess`, `LPTSTR`, `_tcsdup` in `Scenario.cpp`). The meshes are binary assets taken from archive3d.net.
- **Synthetic data.** The physics, object sizes and release heights are assumptions; only the data format, the success test and the scene layouts come from the repo. All success rates above measure the method against this stand-in, not against UE4 physics or the real robots in the paper.
- **No comparison with the paper.** The paper (IEEE, closed access) could not be obtained, so none of its numbers were checked. Its abstract says the models were also tested on two physical robots, which cannot be replicated. This is the main reason for `partial`.
- The `fridge`, `cube_tower` and `container` use cases and `symbolic_alg_comp.py` were not exercised.
- Learning is stochastic: `RuleOptimiser` and `solve_delta.py` use unseeded `np.random`, so the 5 or 6 learned predicates and the success rates vary between runs. Only `docker/sim.py` is seeded.

## Comparison with Try to Start It! (2018)

The RA-L 2019 review lists the repository as ref. [8], "delta-execution-models". In Table I it appears as Python, C++ with dependencies Visual Studio and Unreal Engine, and no OS stated. Fig. 5 classes it as "partial documentation". Table V (ongoing work, no working image) gives the problem as "Windows platform".

- **Still the case:** the repository is unchanged; the last commit, 8698b47, only touches the README. The Unreal Engine part is still Windows/Visual Studio only and was not attempted here. Nothing that could run it on Linux has been added: no data, no pretrained models, no instructions for running without the simulator. The README still lists Python packages without versions and does not say that the code is Python 2.
- **Fixed / worked around:** the 2018 blocker was the Windows platform. It does not apply to `rule_learner`, which runs on Linux in a small Ubuntu 16.04 image with apt packages only, including CouchDB, and needs no source changes.
- **New:**
  - Software rot: the code now needs an old stack (Python 2.7, scikit-learn < 0.20, and a 2016-era CouchDB/couchdb-python), which is easiest to get from Ubuntu 16.04.
  - Undocumented details had to be taken from the C++ code: the log format, the double use of `keys.txt`, and CouchDB startup.
  - Without the simulator there is no data. The learning pipeline was exercised only on synthetic data built from the C++ success test and scenario files.

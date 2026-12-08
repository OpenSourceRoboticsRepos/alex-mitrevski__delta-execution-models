# CLAUDE.md

## What this is

Code for Mitrevski, Kuestenmacher, Thoduka, Plöger, "Improving the reliability of service robots in the presence of external faults by learning action execution models", ICRA 2017. The paper learns "delta models" of a manipulation action (e.g. put an object between two others on a table): a symbolic precondition template (qualitative spatial predicates between the manipulated object `x` and static objects `s1`, `s2`), geometric kernel-density mappings for the predicates, and a geometric sampling model (GSM, a histogram of successful positions). A new scene is matched against the stored model and an execution pose is optimised (BFGS on the KDE mappings) and sampled from the GSM.

Two parts:

- `MT_UseCases/` - Unreal Engine 4 C++ project + Visual Studio solution (Windows only; uses `CreateProcess`, `LPTSTR`). It is the physics simulation that collects data (`random`, `rotation_optimised` modes) and evaluates learned models (`optimised` mode). Scenario XMLs are in `Content/scenario_descriptions/<use case>/<A-F>.xml`. 3D models (`Content/objects`) are binary `.uasset`. Needs UE4 + an Epic account: not reproducible on Linux/Docker.
- `rule_learner/` - Python 2.7 scripts:
  - `problem_learner.py` - reads `data/<obj>_<inst>.log` (one row per trial, 24 numbers per object: initial pose, final pose, initial bbox, final bbox; last column = success), learns preconditions (`symbolic_learner.RuleOptimiser`, local search in `symblearn/`), geometric KDE mappings (`geometric_learner.py`, sklearn `GridSearchCV(KernelDensity)`), stores everything in CouchDB (`delta_memory/memory.py`, `knowledge_base.py`) and `data/learned_mappings/`.
  - `gsm_learner.py` - reads `data/<obj>_<inst>_gsm.log`, builds the GSM; `keys.txt` line 3 = GSM resolution.
  - `solve_delta.py` / `solve_delta_without_gsm.py` - called by the simulation; read `keys.txt` (line 3 = number of objects), `initial_guess.log`, `bad_guesses.log`, write `optimised_guess.log` (one `x y z roll pitch yaw` per matched static pair). The `path` variable must be edited to the rule_learner directory.
  - `symbolic_alg_comp.py` - comparison of symbolic learners (needs `data/` sets not in the repo).

No data, learned models or results are shipped.

## Dependencies

Python 2.7, numpy, scipy, scikit-learn < 0.20 (`sklearn.grid_search`, `sklearn.externals.joblib`), couchdb-python, shapely, and a running CouchDB server on `localhost:5984` (admin party).

## Docker (replication)

`Dockerfile` (ubuntu:16.04: python-sklearn 0.17, couchdb 1.6 from apt) + `docker/`:

- `docker/sim.py` - headless stand-in for the UE4 "table" use case: geometric drop model of a cylinder among the static objects of scenarios A, B, C, F; writes the same log format as `Scenario::GetDeltaData`, success test as `TableScenario::IsSuccessful`, and drives `solve_delta*.py` through the same files as `Scenario::GenerateOptimisedPoses`.
- `docker/run_demo.sh` - starts CouchDB, copies rule_learner to `/work` (sets `path`), random data -> `problem_learner.py` -> GSM data via `solve_delta_without_gsm.py` -> `gsm_learner.py` -> evaluation via `solve_delta.py` vs random poses; prints `[demo] RESULT: PASS|FAIL`.
- `docker/inspect_model.py` (prints learned preconditions from CouchDB), `docker/summarise.py` (result line).

```
docker build -t osrr/alex-mitrevski__delta-execution-models:demo .
docker run --rm --cpus=3 osrr/alex-mitrevski__delta-execution-models:demo
# env: N_SAMPLES=300 N_GSM=150 N_EVAL=50 ATTEMPTS=5 SCENES="A B C" SEED=0
```

The learner itself uses unseeded `np.random`, so numbers vary a little between runs.

# Replication image for delta-execution-models (ICRA 2017, Mitrevski et al.)
# Only the rule_learner part (Python 2) is containerised; MT_UseCases needs
# Unreal Engine 4 + Visual Studio on Windows and is not included.
#
# Build:
#   docker build -t osrr/alex-mitrevski__delta-execution-models:demo .
# Run the headless demo (synthetic table-scenario data -> problem_learner.py ->
# gsm_learner.py -> solve_delta.py -> geometric evaluation of proposed poses):
#   docker run --rm --cpus=3 --name osrr_delta osrr/alex-mitrevski__delta-execution-models:demo
# Options (env): N_SAMPLES (default 300), N_EVAL (default 100), SEED (default 0)
# Interactive shell:
#   docker run --rm -it osrr/alex-mitrevski__delta-execution-models:demo bash
FROM ubuntu:16.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        python python-numpy python-scipy python-sklearn python-couchdb \
        python-shapely couchdb curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY rule_learner /opt/delta/rule_learner_src
COPY docker /opt/delta/docker
RUN chmod +x /opt/delta/docker/*.sh

ENV OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=3
WORKDIR /opt/delta
CMD ["/opt/delta/docker/run_demo.sh"]

# Python Multiprocessing for Digital Twins

Learn Python's process APIs by building a refrigerated-container digital twin. The twin assimilates one temperature reading per simulated minute, then forecasts what happens under normal cooling, degraded cooling, cooling failure, and a hot loading bay. It computes the same forecasts in serial and in a reusable process pool.

## Quick start

Use **Python 3.10 or later**. Everything runs with the Python standard library. Run the commands from this repository's root in a terminal. On Windows, use `py -3` if `python` is unavailable.

```bash
python -m twin.run
python -m unittest discover -s tests -v
```

The default run generates 30 minutes of synthetic telemetry. It forecasts 20 minutes ahead at minutes 15 and 30 and checks every parallel result against its serial counterpart. Here is the first forecast batch.

```text
Minute 15: measured 4.35 °C, estimated 4.67 °C
  normal cooling     peak  4.67 °C  below 8 °C throughout forecast
  degraded cooling   peak  9.52 °C  reaches 8 °C in 11 min
  cooling failure    peak 18.39 °C  reaches 8 °C in 4 min
  hot loading bay    peak  9.87 °C  reaches 8 °C in 10 min
```

The 8 °C threshold is an illustrative setting for this synthetic example. Each forecast assumes fixed ambient temperature and cooling over its horizon.

## Work through the lessons

| Lesson | Run from the repository root | What to inspect |
| --- | --- | --- |
| [1. Start a child process](docs/tutorial.md#1-start-a-child-process) | `python -m lessons.process` | `Process`, `start()`, `join()`, exit codes, and separate memory |
| [2. Return a result with a queue](docs/tutorial.md#2-return-a-result-with-a-queue) | `python -m lessons.message_queue` | Serialization, result transfer, and shutdown order |
| [3. Reuse a worker pool](docs/tutorial.md#3-reuse-a-worker-pool) | `python -m lessons.pool` | Task granularity, result order, and worker reuse |
| [4. Protect shared state with a lock](docs/tutorial.md#4-protect-shared-state-with-a-lock) | `python -m lessons.shared_counter` | `Value`, critical sections, and read-modify-write races |
| [5. Build the refrigerated-container twin](docs/tutorial.md#5-build-the-refrigerated-container-twin) | `python -m twin.run --mode compare` | Ordered state assimilation and independent scenario rollouts |
| [6. Measure when multiprocessing pays](docs/tutorial.md#6-measure-when-multiprocessing-pays) | `python -m twin.benchmark` | Startup, steady-state throughput, and chunk size |

Each lesson has an experiment and an expected observation. The [full tutorial](docs/tutorial.md) derives the model and explains how to map the same design to a fleet or a gait twin.

## Repository layout

| Path | Contents |
| --- | --- |
| [lessons/](lessons/) | Four small programs focused on one process concept each |
| [twin/model.py](twin/model.py) | Synthetic telemetry, scalar Kalman update, and scenario simulation |
| [twin/run.py](twin/run.py) | Serial, parallel, and comparison modes |
| [twin/benchmark.py](twin/benchmark.py) | Timing harness for the same forecast function |
| [tests/](tests/) | State update, timestamp, threshold, and serial/parallel equivalence checks |
| [docs/tutorial.md](docs/tutorial.md) | Guided walkthrough, experiments, and troubleshooting |

## References

- [CodeRivers multiprocessing guide](https://coderivers.org/blog/python-multiprocessing-example/) inspired the progression through process primitives.
- [Python multiprocessing documentation](https://docs.python.org/3/library/multiprocessing.html) covers start methods, queues, shared state, and pools.
- [Python concurrent.futures documentation](https://docs.python.org/3/library/concurrent.futures.html#processpoolexecutor) covers the executor used by the twin.

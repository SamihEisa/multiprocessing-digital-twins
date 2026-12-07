# Step-by-step tutorial

[Back to the README](../README.md)

A process has its own address space. Python can run independent CPU-bound tasks in separate processes at the same time if the machine has CPU capacity. A process also takes time to start, and moving Python objects between processes costs CPU time and memory. This tutorial starts with those mechanics before using them to forecast multiple futures for a single physical asset.

## 1. Start a child process

```bash
python -m lessons.process
```

Read [process.py](../lessons/process.py) in this order.

1. `mp.get_context("spawn")` selects a fresh Python interpreter for each child. The examples select the same startup method on Linux, macOS, and Windows.
2. `ctx.Process(target=adjust, args=(state,))` describes the child work. `start()` launches it and `join()` waits for it to finish.
3. The `if __name__ == "__main__":` guard protects process creation when the child imports the entry module. Module-level worker functions can be located by the child. Their task inputs and results must be picklable.
4. The child prints a different PID and a temperature of 5. The parent's dictionary still holds 4. The child changed its own copy.

**Try it.** Start a second child with the same input, start both children before joining either, then check their exit codes. Predict what each child and the parent will see. The children each print 5 and their print order can vary. The parent still prints 4.

## 2. Return a result with a queue

```bash
python -m lessons.message_queue
```

In [message_queue.py](../lessons/message_queue.py), the child sends a small tuple through a `multiprocessing.Queue`. The parent waits for the tuple with `get(timeout=10)`, then joins the child. Look for `container-01: peak 4.3 °C`.

Queue objects serialize what you put into them. Draining the queue before joining its producer matters because the child may be waiting for its buffered output to be flushed through a pipe. The timeout bounds the parent's wait for a result. The example treats a timeout as a failure and discards that queue.

**Try it.** Add a second container by starting a second producer and receiving two results before joining both. Keep the asset ID in the message. A completion may arrive before another one that was started earlier, so associate results with IDs.

## 3. Reuse a worker pool

```bash
python -m lessons.pool
```

[pool.py](../lessons/pool.py) gives a pool two batches of independent thermal-load calculations. `pool.map()` blocks until a batch completes and returns results in input order. The calls use the same pool, so it can reuse worker processes. Expect loads of 1.20, 0.84, 1.44, and 1.08 °C/min in that order. The PID printed next to an item can change across runs. For these tiny tasks, one worker may finish several jobs before the other starts doing work.

**Try it.** Use one worker and inspect the PIDs across both batches. Then try more jobs and vary `chunksize` in `pool.map(thermal_load, batch, chunksize=...)`. A chunk groups tasks for dispatch. Larger chunks reduce messaging overhead but can leave workers idle when there are too few chunks or when one contains slow jobs.

## 4. Protect shared state with a lock

```bash
python -m lessons.shared_counter
```

In [shared_counter.py](../lessons/shared_counter.py), two processes increment a shared `Value` 10,000 times each. An increment reads, adds, and writes. The lock must cover the whole operation, even though `Value` can synchronize individual reads and writes. With the lock, the expected final count is 20,000.

**Try it.** Temporarily remove the outer lock around the increment. Increase the iteration count and repeat. A low result shows a lost update. A correct count on one run can occur even when the code has a race. Restore the lock before continuing.

The twin uses a different pattern for its model state. The coordinator owns it, and workers receive immutable snapshots. That makes update order and ownership visible in one place.

## 5. Build the refrigerated-container twin

### Step A. Replay telemetry and update state in order

Open [model.py](../twin/model.py) and follow `synthetic_observations()` and `update()`. A seeded generator produces time-stamped ambient temperatures, cooling levels, and noisy temperature measurements. The coordinator holds the estimated temperature and its error variance. Each observation updates the prior estimate from the previous minute, so processing two consecutive observations for the same asset in arbitrary order would change the computation.

For a one-minute interval, the model uses temperatures in °C and a cooling input in equivalent °C/min.

```text
predicted temperature = current temperature + α × (ambient − current temperature) − cooling
predicted variance    = (1 − α)² × current variance + Q
gain                  = predicted variance / (predicted variance + R)
updated temperature   = predicted temperature + gain × (measurement − predicted temperature)
updated variance      = (1 − gain) × predicted variance
```

Here α is 0.06 per one-minute step, Q is the assumed process-noise variance (0.03 °C²), and R is the assumed sensor-noise variance (0.25 °C²). For example, 4 °C cargo at 24 °C ambient gains 1.20 °C through heat transfer per step. A cooling input of 1.20 cancels that gain. With a prior variance of 1.0 °C² and a measurement of 5.0 °C, the update moves the estimate from 4.0 to about 4.79 °C. These parameters are illustrative. The replay has a fixed one-minute cadence, and the model rejects duplicate, out-of-order, or missing minutes.

### Step B. Forecast from a common snapshot in serial

```bash
python -m twin.run --mode serial
```

At a forecast minute, `run.py` combines a state snapshot with each scenario, horizon, and threshold. `rollout()` advances the same temperature equation repeatedly with scenario-specific ambient and cooling inputs and no incoming sensor measurements. The output contains the final temperature, peak temperature, and first absolute minute at or above the threshold. It includes the starting estimate in peak and threshold checks. The rollout returns point forecasts. The filter variance is not used to compute a probability of crossing.

### Step C. Send independent rollouts to a reusable pool

```bash
python -m twin.run --mode parallel --workers 2
python -m twin.run --mode compare --workers 2
```

`ProcessPoolExecutor` (from `concurrent.futures`) runs the same module-level `rollout()` function. One executor serves all forecast batches within a run. At each forecast minute the coordinator constructs small, picklable job tuples, then waits for their forecasts with `executor.map()`. Results come back in the same order as the scenarios. Comparison mode also evaluates the same job list in serial and checks equality before reporting the results.

```mermaid
flowchart TD
    A["Ordered telemetry"] --> B["Coordinator updates asset state"]
    B --> C["State snapshot and scenarios"]
    C --> D["Worker runs scenario A"]
    C --> E["Worker runs scenario B"]
    D --> F["Coordinator collects forecasts"]
    E --> F
```

A worker never writes to the estimator or changes a refrigeration setting. Forecasts are tagged with their scenario name, and the coordinator knows which snapshot produced the batch. Waiting for each batch makes this a blocking replay. In a live twin, forecast results can arrive after newer telemetry has changed the state. Associate each batch with the asset ID and snapshot timestamp or version so you can check freshness before using a result.

**Try it.** Run the comparison with a different horizon and cadence.

```bash
python -m twin.run --mode compare --workers 4 --observations 20 --forecast-every 5 --horizon 8
```

There should be four forecast batches, with serial/parallel equality in each. With a short enough horizon, some scenarios that cross 8 °C in the default run should stay below it for the duration of a forecast. Then change one scenario's cooling value in `SCENARIOS` and predict which way its peak temperature will move.

## 6. Measure when multiprocessing pays

The default demo uses four short forecasts so you can read the results. Use the benchmark to compare execution times on your machine. It uses the same forecast function and verifies exact equality for every timing batch.

```bash
python -m twin.benchmark --jobs 4 --horizon 20 --workers 2 --chunksize 1
python -m twin.benchmark --jobs 512 --horizon 2000 --workers 2 --chunksize 16
python -m twin.benchmark --jobs 512 --horizon 2000 --workers 4 --chunksize 16
```

| Measurement | Included in the timed interval |
| --- | --- |
| Serial median | Rollouts on the main process and result collection |
| First batch | Pool creation, process startup, task transfer, rollouts, and result collection |
| Warm median | The same dispatch, rollout, and result collection with workers already started |
| Warm speedup | Serial median divided by warm parallel median. Above 1 means the warm pool was faster. |

Input construction, equality checks, display, and worker shutdown sit outside the timed intervals. The benchmark times batches of forecasts only. It reports workload timing rather than end-to-end twin latency. Results depend on available CPU cores, OS scheduling, and chunk size.

**Try it.** Hold the job count and horizon fixed. Compare one, two, and four workers, and try chunk sizes of 1, 16, and 64. Record the first-batch latency and warm median. If you have four jobs and a chunk size of 16, they form one chunk, so workers cannot share that batch. The short case also shows why parallelizing a per-minute state update is unlikely to help.

## Apply the design to another twin

| Use case | Keep ordered | Run independently in workers |
| --- | --- | --- |
| Refrigerated fleet | Reading updates for each individual container | Different containers or what-if cooling scenarios from a snapshot |
| Gait-Twin research prototype | State estimator updates over successive readings for one participant | Retrospective replays for different participants or independent simulation scenarios from a fixed state |
| Model calibration | Population or parameter updates that depend on the previous iteration | Objective evaluations for different candidate parameters within one iteration |

For Gait-Twin, keep the uncertainty and credibility checks beside the state owner. A worker can report candidate forecast or replay metrics with its snapshot version. The coordinator can check that evidence before applying changes. A lightweight example like the container twin isolates the process mechanics before you add IMU processing or a biomechanical model.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Recursive launches or a bootstrap `RuntimeError` | Keep process creation under the main guard and run the given module command in a terminal. |
| A pickling or worker import error | Use a module-level function and picklable arguments. Lambdas, nested functions, and functions defined only in an interactive session can fail with `spawn`. |
| A queue producer hangs at shutdown | Receive expected results before joining the producer. |
| Serial and parallel runs differ after introducing randomness | Assign deterministic seeds by scenario or task ID instead of by worker PID or completion order. |
| More workers make a large experiment slower | Check CPU availability, serialization size, task granularity, and whether a numerical library is also creating threads per process. |

For a reference on process start methods and queue lifecycle, see [Python's multiprocessing documentation](https://docs.python.org/3/library/multiprocessing.html).

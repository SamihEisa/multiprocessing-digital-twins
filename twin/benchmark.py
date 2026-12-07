"""Measure serial execution, first process batch and repeated pool reuse."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
from statistics import median
from time import perf_counter

from twin.model import Scenario, State, rollout
from twin.run import positive_int


def time_batch(apply, jobs):
    start = perf_counter()
    results = list(apply(rollout, jobs))
    return perf_counter() - start, results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=positive_int, default=512)
    parser.add_argument("--horizon", type=positive_int, default=2_000)
    parser.add_argument("--workers", type=positive_int, default=2)
    parser.add_argument("--chunksize", type=positive_int, default=16)
    parser.add_argument("--repeats", type=positive_int, default=3)
    args = parser.parse_args()

    state = State(0, 4.0, 0.2)
    jobs = [
        (state, Scenario(f"scenario-{i}", 22.0 + 8.0 * i / args.jobs, 0.85), args.horizon, 8.0)
        for i in range(args.jobs)
    ]
    workers = min(args.workers, args.jobs, 61)  # ProcessPoolExecutor limit on Windows.
    serial_times = []
    warm_times = []

    cold_start = perf_counter()
    with ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn")) as pool:
        cold_results = list(pool.map(rollout, jobs, chunksize=args.chunksize))
        cold_time = perf_counter() - cold_start

        def parallel_map(function, items):
            return pool.map(function, items, chunksize=args.chunksize)

        for _ in range(args.repeats):
            serial_time, serial_results = time_batch(map, jobs)
            warm_time, warm_results = time_batch(parallel_map, jobs)
            if serial_results != warm_results or serial_results != cold_results:
                raise RuntimeError("Serial and parallel forecasts differ")
            serial_times.append(serial_time)
            warm_times.append(warm_time)

    serial = median(serial_times)
    warm = median(warm_times)
    print(f"{args.jobs} scenarios × {args.horizon} steps, "
          f"{workers} workers, chunksize {args.chunksize}")
    print(f"Serial median  {serial:.6f} s")
    print(f"First batch    {cold_time:.6f} s  (includes pool creation and startup)")
    print(f"Warm median    {warm:.6f} s  ({args.repeats} repeated batches)")
    print(f"Warm speedup   {serial / warm:.2f}×")
    print("All forecasts matched.")


if __name__ == "__main__":
    main()

"""Reuse worker processes across independent batches."""

import multiprocessing as mp
import os


def thermal_load(job: tuple[str, float, float]) -> tuple[str, float, int]:
    asset_id, ambient, cargo = job
    return asset_id, round(0.06 * (ambient - cargo), 2), os.getpid()


def main() -> None:
    ctx = mp.get_context("spawn")
    jobs = [
        ("container-01", 24.0, 4.0),
        ("container-02", 19.0, 5.0),
        ("container-03", 29.0, 5.0),
        ("container-04", 22.0, 4.0),
    ]
    with ctx.Pool(processes=2) as pool:
        for batch in (jobs[:2], jobs[2:]):
            for asset_id, load, pid in pool.map(thermal_load, batch):
                print(f"{asset_id}: {load:.2f} °C/min (worker PID {pid})")


if __name__ == "__main__":
    main()

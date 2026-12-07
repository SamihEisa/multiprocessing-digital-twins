"""Update an asset twin and compare serial and parallel what-if forecasts."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
import multiprocessing as mp

from twin.model import Scenario, State, rollout, synthetic_observations, update


SCENARIOS = (
    Scenario("normal cooling", ambient=24.0, cooling=1.20),
    Scenario("degraded cooling", ambient=24.0, cooling=0.75),
    Scenario("cooling failure", ambient=24.0, cooling=0.0),
    Scenario("hot loading bay", ambient=32.0, cooling=1.20),
)


def positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("serial", "parallel", "compare"), default="compare")
    parser.add_argument("--workers", type=positive_int, default=2)
    parser.add_argument("--observations", type=positive_int, default=30)
    parser.add_argument("--forecast-every", type=positive_int, default=15)
    parser.add_argument("--horizon", type=positive_int, default=20, help="rollout length in minutes")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    state = State(minute=0, temperature=4.0, variance=1.0)
    limit = 8.0
    if args.mode == "serial":
        pool_context = nullcontext()
    else:
        pool_context = ProcessPoolExecutor(
            max_workers=min(args.workers, len(SCENARIOS)),
            mp_context=mp.get_context("spawn"),
        )

    with pool_context as pool:
        for observation in synthetic_observations(args.observations, args.seed):
            state = update(state, observation)
            if state.minute % args.forecast_every and state.minute != args.observations:
                continue
            jobs = [(state, scenario, args.horizon, limit) for scenario in SCENARIOS]
            if pool is None:
                forecasts = list(map(rollout, jobs))
            else:
                forecasts = list(pool.map(rollout, jobs))
                if args.mode == "compare" and forecasts != list(map(rollout, jobs)):
                    raise RuntimeError("Serial and parallel forecasts differ")

            print(f"Minute {state.minute}: measured {observation.measured:.2f} °C, "
                  f"estimated {state.temperature:.2f} °C")
            for forecast in forecasts:
                crossing = forecast.first_crossing_minute
                if crossing is None:
                    status = f"below {limit:g} °C throughout forecast"
                elif crossing == state.minute:
                    status = f"already at or above {limit:g} °C"
                else:
                    status = f"reaches {limit:g} °C in {crossing - state.minute} min"
                print(f"  {forecast.name:<18} peak {forecast.peak_temperature:5.2f} °C  {status}")

    if args.mode == "compare":
        print("Serial and parallel forecasts matched at every forecast minute.")


if __name__ == "__main__":
    main()

"""Pure functions for one refrigerated-container twin."""

from dataclasses import dataclass
import math
import random


@dataclass(frozen=True)
class State:
    minute: int
    temperature: float
    variance: float


@dataclass(frozen=True)
class Observation:
    minute: int
    ambient: float
    cooling: float
    measured: float


@dataclass(frozen=True)
class Scenario:
    name: str
    ambient: float
    cooling: float


@dataclass(frozen=True)
class Forecast:
    name: str
    end_temperature: float
    peak_temperature: float
    first_crossing_minute: int | None


# One-minute model, temperature in °C and cooling in equivalent °C/min.
HEAT_TRANSFER = 0.06
PROCESS_VARIANCE = 0.03
SENSOR_VARIANCE = 0.25


def predict_temperature(temperature: float, ambient: float, cooling: float) -> float:
    return temperature + HEAT_TRANSFER * (ambient - temperature) - cooling


def update(state: State, observation: Observation) -> State:
    """Predict and correct once. The caller must supply consecutive observations."""
    if observation.minute != state.minute + 1:
        raise ValueError(f"Expected minute {state.minute + 1}, got {observation.minute}")
    predicted = predict_temperature(state.temperature, observation.ambient, observation.cooling)
    predicted_variance = (1 - HEAT_TRANSFER) ** 2 * state.variance + PROCESS_VARIANCE
    gain = predicted_variance / (predicted_variance + SENSOR_VARIANCE)
    corrected = predicted + gain * (observation.measured - predicted)
    return State(observation.minute, corrected, (1 - gain) * predicted_variance)


def synthetic_observations(count: int, seed: int):
    """Yield observations from a seeded synthetic plant and a noisy sensor."""
    rng = random.Random(seed)
    actual = 4.0
    for minute in range(1, count + 1):
        ambient = 24.0 + 1.5 * math.sin(minute / 7.0)
        cooling = 1.20
        actual = predict_temperature(actual, ambient, cooling) + rng.gauss(0, 0.08)
        measured = actual + rng.gauss(0, math.sqrt(SENSOR_VARIANCE))
        yield Observation(minute, ambient, cooling, measured)


def rollout(task: tuple[State, Scenario, int, float]) -> Forecast:
    """Simulate one independent scenario from an immutable state snapshot."""
    state, scenario, horizon, limit = task
    temperature = peak = state.temperature
    first_crossing = state.minute if temperature >= limit else None
    for minute in range(state.minute + 1, state.minute + horizon + 1):
        temperature = predict_temperature(temperature, scenario.ambient, scenario.cooling)
        peak = max(peak, temperature)
        if first_crossing is None and temperature >= limit:
            first_crossing = minute
    return Forecast(scenario.name, temperature, peak, first_crossing)

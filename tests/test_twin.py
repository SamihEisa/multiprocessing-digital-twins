from concurrent.futures import ProcessPoolExecutor
import multiprocessing as mp
import unittest

from twin.model import Observation, Scenario, State, rollout, update
from twin.run import SCENARIOS


class TwinTests(unittest.TestCase):
    def test_update_moves_prediction_toward_sensor(self):
        state = update(State(0, 4.0, 1.0), Observation(1, 24.0, 1.2, 5.0))
        self.assertEqual(state.minute, 1)
        self.assertGreater(state.temperature, 4.0)
        self.assertLess(state.temperature, 5.0)
        self.assertGreater(state.variance, 0.0)
        self.assertLess(state.variance, 1.0)

    def test_update_rejects_out_of_order_or_missing_minutes(self):
        for minute in (0, 2):
            with self.subTest(minute=minute), self.assertRaises(ValueError):
                update(State(0, 4.0, 1.0), Observation(minute, 24.0, 1.2, 4.0))

    def test_threshold_uses_absolute_minute_and_includes_initial_state(self):
        broken = Scenario("off", 24.0, 0.0)
        result = rollout((State(15, 7.5, 0.1), broken, 2, 8.0))
        self.assertEqual(result.first_crossing_minute, 16)

        cooling = Scenario("on", 20.0, 2.0)
        result = rollout((State(15, 8.0, 0.1), cooling, 2, 8.0))
        self.assertEqual(result.first_crossing_minute, 15)
        self.assertEqual(result.peak_temperature, 8.0)

    def test_parallel_matches_serial_with_spawn(self):
        jobs = [(State(15, 4.0, 0.1), scenario, 20, 8.0) for scenario in SCENARIOS]
        with ProcessPoolExecutor(max_workers=2, mp_context=mp.get_context("spawn")) as pool:
            self.assertEqual(list(pool.map(rollout, jobs)), list(map(rollout, jobs)))

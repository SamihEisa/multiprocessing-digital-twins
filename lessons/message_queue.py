"""Return a small result explicitly across the process boundary."""

import multiprocessing as mp
from queue import Empty


def summarize(asset_id, readings, outgoing):
    outgoing.put((asset_id, max(readings)))


def main() -> None:
    ctx = mp.get_context("spawn")
    outgoing = ctx.Queue()
    child = ctx.Process(target=summarize, args=("container-01", (4.0, 4.1, 4.3), outgoing))
    child.start()
    try:
        # Drain the result before joining the producer.
        asset_id, peak = outgoing.get(timeout=10)
        child.join(timeout=10)
        if child.exitcode != 0:
            raise RuntimeError(f"Child failed to exit cleanly (exit code {child.exitcode})")
        print(f"{asset_id}: peak {peak:.1f} °C")
    except Empty as exc:
        raise RuntimeError("No result arrived within 10 seconds") from exc
    finally:
        if child.is_alive():
            child.terminate()  # Failure path only, with no attempt to reuse the queue.
            child.join()
        child.close()
        outgoing.close()
        outgoing.join_thread()


if __name__ == "__main__":
    main()

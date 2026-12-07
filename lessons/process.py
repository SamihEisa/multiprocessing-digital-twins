"""Start one child and inspect its identity and exit status."""

import multiprocessing as mp
import os


def adjust(local_state: dict[str, int]) -> None:
    local_state["temperature"] += 1
    print(f"Child  PID {os.getpid()}: {local_state}", flush=True)


def main() -> None:
    ctx = mp.get_context("spawn")
    state = {"temperature": 4}
    child = ctx.Process(target=adjust, args=(state,))
    child.start()
    child.join()
    exit_code = child.exitcode
    child.close()
    if exit_code != 0:
        raise RuntimeError(f"Child exited with code {exit_code}")
    print(f"Parent PID {os.getpid()}: {state}")


if __name__ == "__main__":
    main()

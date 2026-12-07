"""Protect a read-modify-write operation on a shared counter."""

import multiprocessing as mp


def count_updates(counter, count: int) -> None:
    for _ in range(count):
        with counter.get_lock():
            counter.value += 1


def main() -> None:
    ctx = mp.get_context("spawn")
    counter = ctx.Value("i", 0)
    children = [ctx.Process(target=count_updates, args=(counter, 10_000)) for _ in range(2)]
    for child in children:
        child.start()
    exit_codes = []
    for child in children:
        child.join()
        exit_codes.append(child.exitcode)
        child.close()
    if any(code != 0 for code in exit_codes):
        raise RuntimeError(f"Child exit codes: {exit_codes}")
    print(f"Completed updates: {counter.value} (expected 20000)")


if __name__ == "__main__":
    main()

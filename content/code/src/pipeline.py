"""Run the whole pipeline, in order, with a log of what happened.

    python -m src.pipeline run
    python -m src.pipeline run --from transform
    python -m src.pipeline run --only quality
    python -m src.pipeline status

Exit code 0 means every step succeeded. Anything else means the run failed and
the step that broke is recorded in meta.pipeline_runs.
"""

import argparse
import json
import sys

from . import db, enrich, ingest, load, quality, transform

# (name, what it does). Order is the dependency order.
STEPS = [
    ("ingest", "Land new export files in the lake", ingest.run),
    ("enrich", "Refresh FX rates", enrich.run),
    ("load", "Load lake files into the raw schema", load.run),
    ("transform", "Build staging models, dimensions, facts and marts", transform.run),
    ("quality", "Run data quality gates", quality.run),
]

RUN_ID = db.utcnow().strftime("%Y%m%dT%H%M%S")


def log_step(run_id: str, step: str, status: str, started, finished, details: dict | None, error: str | None) -> None:
    con = db.connect()
    try:
        con.execute(
            """
            INSERT INTO meta.pipeline_runs (run_id, step, status, started_at, finished_at, details, error)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [run_id, step, status, started, finished, json.dumps(details or {}), error],
        )
    finally:
        con.close()


def select_steps(only: str | None, from_step: str | None) -> list[tuple]:
    names = [name for name, _, _ in STEPS]
    if only:
        if only not in names:
            raise SystemExit(f"unknown step {only!r}. Choose from: {', '.join(names)}")
        return [step for step in STEPS if step[0] == only]
    if from_step:
        if from_step not in names:
            raise SystemExit(f"unknown step {from_step!r}. Choose from: {', '.join(names)}")
        return STEPS[names.index(from_step):]
    return STEPS


def run_steps(run_id: str, steps: list[tuple]) -> int:
    print(f"run {run_id}")
    for name, description, func in steps:
        started = db.utcnow()
        print(f"-> {name}: {description} ... ", end="", flush=True)
        try:
            details = func(run_id) if name == "quality" else func()
        except Exception as exc:  # noqa: BLE001 - we want to log any failure
            finished = db.utcnow()
            log_step(run_id, name, "failed", started, finished, None, f"{type(exc).__name__}: {exc}")
            print("FAILED")
            print(f"\n{name} failed: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        finished = db.utcnow()
        log_step(run_id, name, "succeeded", started, finished, details, None)
        print(f"ok {details}")
    print(f"run {run_id} succeeded")
    return 0


def show_status() -> int:
    con = db.connect(read_only=True)
    try:
        rows = con.execute(
            """
            select run_id, step, status, started_at, finished_at, error
            from meta.pipeline_runs
            order by started_at desc
            limit 20
            """
        ).fetchall()
    finally:
        con.close()
    if not rows:
        print("No runs recorded yet.")
        return 0
    print(f"{'run_id':<18} {'step':<12} {'status':<10} started_at")
    for run_id, step, status, started_at, _finished_at, error in rows:
        print(f"{run_id:<18} {step:<12} {status:<10} {started_at:%Y-%m-%d %H:%M:%S} {error or ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pipeline", description="Bluebird Bikes order pipeline")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="run the pipeline")
    run_parser.add_argument("--only", help="run a single step")
    run_parser.add_argument("--from", dest="from_step", help="start at this step")

    sub.add_parser("status", help="show the most recent runs")

    args = parser.parse_args(argv)

    if args.command == "status":
        return show_status()
    return run_steps(RUN_ID, select_steps(args.only, args.from_step))


if __name__ == "__main__":
    raise SystemExit(main())

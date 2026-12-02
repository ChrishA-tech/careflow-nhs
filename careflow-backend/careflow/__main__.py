"""Command-line interface: ``python -m careflow run --scenario knee``."""
from __future__ import annotations

import argparse
import json
import sys

from .agents import _SCENARIOS
from .graph import run_journey


def _print_journey(result: dict) -> None:
    print(f"Scenario: {result['scenario_id']}")
    print(f"Route:    {result.get('route')}")
    print(f"Slot:     {result.get('slot') or '(none — journey paused)'}")
    print(f"Booked:   {result.get('slot_booked')}")
    print(f"Wait:     {result.get('wait_estimate')}")
    print(f"Confidence (triage): {result.get('triage_confidence')}%")
    print(f"Status:   {result.get('status')}  escalated={result.get('escalated')}")
    print(f"FHIR write: {result.get('fhir_write_status')}")
    print(f"Errors caught: {result.get('errors_caught')}  recovered: {result.get('errors_recovered')}")
    print("Trace:")
    for step in result.get("trace", []):
        print(f"  {step['step']:>2}. [{step['agent']}] {step['title']} — "
              f"{step['status']} (conf {step['confidence']}%)")
        if step.get("detail"):
            print(f"      {step['detail']}")
    for err in result.get("error_log", []):
        print(f"  ! {err['code']}: {err['what']} -> {err['outcome']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="careflow", description="CareFlow NHS backend skeleton")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run one patient journey")
    run.add_argument("--scenario", default="knee",
                     choices=list(_SCENARIOS) + ["custom"],
                     help="Scenario id (default: knee)")
    run.add_argument("--symptoms", default="")
    run.add_argument("--age-group", default="")
    run.add_argument("--channel", default="NHS App")
    run.add_argument("--fail", action="append", default=[],
                     choices=["epr_down", "slot_taken", "low_confidence"],
                     help="Inject a failure (repeatable)")
    run.add_argument("--json", action="store_true", help="Print the full result as JSON")

    sub.add_parser("scenarios", help="List the 5 scenarios")
    sub.add_parser("stats", help="Show the dated NHS stats snapshot headline")

    args = parser.parse_args(argv)
    if args.command == "scenarios":
        for sid, sc in _SCENARIOS.items():
            print(f"{sid:8} {sc['label']:24} conf {sc['conf']}%  {sc['pathway']}")
        return 0
    if args.command == "stats":
        from .adapters.nhs_stats import headline
        print(json.dumps(headline(), indent=2))
        return 0

    failures = {name: True for name in args.fail}
    result = run_journey(args.scenario, symptoms=args.symptoms,
                         age_group=args.age_group, channel=args.channel,
                         failures=failures)
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        _print_journey(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())

import argparse
import csv
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

from .journey import SCENARIOS, run_journey
from .orchestration import PURPOSES, run

DATA = Path(__file__).with_name("data")
GROUP_COUNTS = (35, 30, 30, 30, 25, 25, 20, 25, 20, 25, 25, 40)
FIELDS = (
    "series", "period", "geography", "published", "metric", "value",
    "unit", "standard", "source",
)
UNITS = {"%", "million pathways", "weeks", "waits"}


def read_baseline(path):
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("unexpected waiting-times CSV header")
        rows = list(reader)
    if not rows:
        raise ValueError("waiting-times CSV is empty")

    seen = set()
    for line, row in enumerate(rows, start=2):
        if None in row or any(row[field] is None for field in FIELDS):
            raise ValueError(f"line {line}: wrong number of columns")
        series, period, geography, published, metric, value, unit, standard, url = (
            row[field] for field in FIELDS
        )
        try:
            if not re.fullmatch(r"\d{4}-\d{2}", period):
                raise ValueError("period must be YYYY-MM")
            period_start = date.fromisoformat(f"{period}-01")
            if date.fromisoformat(published).replace(day=1) <= period_start:
                raise ValueError("publication must follow the reporting month")
            source_url = urlsplit(url)
            if source_url.scheme != "https" or source_url.netloc != "www.england.nhs.uk":
                raise ValueError("source must link to NHS England over HTTPS")
            if series not in {"RTT", "AE"} or geography != "England" or not metric.strip():
                raise ValueError("expected an England RTT or A&E metric")
            amount = Decimal(value)
            if unit not in UNITS or not amount.is_finite() or amount < 0:
                raise ValueError("invalid metric value or unit")
            if unit == "%" and amount > 100:
                raise ValueError("percentage exceeds 100")
            if unit == "waits" and amount != amount.to_integral_value():
                raise ValueError("wait counts must be whole numbers")
            if standard:
                target = Decimal(standard)
                if unit != "%" or not target.is_finite() or not 0 <= target <= 100:
                    raise ValueError("invalid percentage standard")
                row["gap_pp"] = str(amount - target)
            key = (series, period, metric)
            if key in seen:
                raise ValueError("duplicate metric")
            seen.add(key)
        except InvalidOperation as exc:
            raise ValueError(f"line {line}: invalid number") from exc
        except ValueError as exc:
            raise ValueError(f"line {line}: {exc}") from exc
    return rows


def read_catalogue():
    groups = json.loads((DATA / "catalogue.json").read_text(encoding="utf-8"))
    if len(groups) != len(GROUP_COUNTS):
        raise ValueError("unexpected number of skill groups")
    for index, (group, count) in enumerate(zip(groups, GROUP_COUNTS), start=1):
        group_id = f"{index:02}"
        skills = group["skills"]
        if group["id"] != group_id or not group["name"].strip() or group["count"] != count:
            raise ValueError(f"invalid group {group_id}")
        expected = [f"CF-{group_id}-{number:03}" for number in range(1, count + 1)]
        if [skill["id"] for skill in skills] != expected or any(
            not skill["name"].strip() for skill in skills
        ):
            raise ValueError(f"invalid skill entries in group {group_id}")
    return groups


def main(argv=None):
    parser = argparse.ArgumentParser(prog="careflow", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("baseline", "check"):
        command = commands.add_parser(name)
        command.add_argument("--input", type=Path, default=DATA / "waiting_times.csv")
    catalogue = commands.add_parser("catalogue")
    catalogue.add_argument("--group", choices=[f"{i:02}" for i in range(1, 13)])
    journey = commands.add_parser("journey", help="run a synthetic patient journey")
    journey.add_argument("scenario", choices=SCENARIOS)
    execute = commands.add_parser("run")
    execute.add_argument("purpose", choices=PURPOSES)
    execute.add_argument("--input", type=Path, default=DATA / "waiting_times.csv")
    execute.add_argument("--model", help="OpenAI model for structured planning")
    try:
        args = parser.parse_args(argv)
        if args.command == "journey":
            result = run_journey(args.scenario)
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "completed" else 3
        if args.command == "run":
            names = {
                skill["id"]: skill["name"]
                for group in read_catalogue() for skill in group["skills"]
            }
            result = run(args.purpose, names, lambda: read_baseline(args.input), args.model)
            print(json.dumps(result, indent=2))
            return {"completed": 0, "blocked": 2, "degraded": 3}[result["status"]]
        if args.command == "catalogue":
            groups = read_catalogue()
            print(json.dumps([g for g in groups if args.group in (None, g["id"])], indent=2))
        elif args.command == "baseline":
            print(json.dumps(read_baseline(args.input), indent=2))
        else:
            baseline = read_baseline(args.input)
            groups = read_catalogue()
            print(f"PASS — {len(baseline)} NHS metrics, {len(groups)} groups, "
                  f"{sum(group['count'] for group in groups)} skills")
    except (OSError, ValueError, csv.Error) as exc:
        parser.exit(1, f"careflow: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

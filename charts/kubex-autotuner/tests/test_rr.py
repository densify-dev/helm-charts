"""Check and test the local Prometheus recording rules."""

from pathlib import Path
import re
import subprocess


def main():
    directory = Path(__file__).resolve().parent
    rules = ("rr.rules.yml", "rr-hourly.rules.yml", "rr-queries.rules.yml")
    for name in rules:
        assert not re.search(r"\[[0-9a-z.]+:[^\]]*\]", (directory / name).read_text()), (
            f"Subquery found in {name}"
        )
    fixtures = sorted(directory.glob("*.test.yml"))
    subprocess.run(["promtool", "check", "rules", *rules], cwd=directory, check=True)
    subprocess.run(
        ["promtool", "test", "rules", *(fixture.name for fixture in fixtures)],
        cwd=directory, check=True,
    )


if __name__ == "__main__":
    main()

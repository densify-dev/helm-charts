"""Check and test the recording rules documented in rr.md."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def main():
    document = (Path(__file__).resolve().parents[1] / "rr.md").read_text()
    rules = document.split("```yaml\n", 1)[1].split("```", 1)[0]
    queries = document.split("```promql\n", 1)[1].split("```", 1)[0]
    assert not re.search(r"\[[0-9a-z.]+:[^\]]*\]", rules + queries), "Subquery found"
    for key, value in {
        "namespace": "ns",
        "kind": "Deployment",
        "name": "app",
        "window": "1d",
    }.items():
        queries = queries.replace("{{" + key + "}}", value)
    history, recent = queries.strip().split("\n\n")
    query_rules = "groups:\n  - name: capacity-query-tests\n    interval: 1m\n    rules:\n"
    for name, query in (("history", history), ("recent", recent)):
        query_rules += f"      - record: test:capacity_{name}\n        expr: |\n"
        query_rules += "".join("          " + line + "\n" for line in query.splitlines())
    # promtool evaluates every group at evaluation_interval, regardless of group intervals.
    # Test hourly cadence separately using five-minute records as inputs.
    hourly_rules = "groups:\n" + "".join(
        group for group in re.split(r"(?=^  - name:)", rules, flags=re.MULTILINE)[1:]
        if "interval: 1h\n" in group
    )
    with tempfile.TemporaryDirectory(prefix="kubex-rr-") as directory:
        target = Path(directory)
        (target / "rr.rules.yml").write_text(rules)
        (target / "rr-hourly.rules.yml").write_text(hourly_rules)
        (target / "rr-queries.rules.yml").write_text(query_rules)
        fixtures = sorted(Path(__file__).parent.glob("*.test.yml"))
        for fixture in fixtures:
            shutil.copyfile(fixture, target / fixture.name)
        subprocess.run(
            ["promtool", "check", "rules", "rr.rules.yml", "rr-hourly.rules.yml", "rr-queries.rules.yml"],
            cwd=target, check=True,
        )
        subprocess.run(
            ["promtool", "test", "rules", *(fixture.name for fixture in fixtures)],
            cwd=target, check=True,
        )


if __name__ == "__main__":
    main()

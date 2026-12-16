"""Defect-detection matrix runner: executes pytest against CLEAN and each D01-D12 defect."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

DEFECT_IDS = [f"D{i:02d}" for i in range(1, 25)]


def _parse_junit_failures(junit_path: Path) -> tuple[int, int, list[str]]:
    tree = ET.parse(junit_path)
    root = tree.getroot()
    suite = root.find("testsuite") if root.tag == "testsuites" else root
    assert suite is not None
    tests = int(suite.attrib.get("tests", 0))
    failed_names: list[str] = []
    for tc in suite.findall(".//testcase"):
        if tc.find("failure") is not None or tc.find("error") is not None:
            classname = tc.attrib.get("classname", "")
            name = tc.attrib.get("name", "")
            failed_names.append(f"{classname}::{name}" if classname else name)
    return tests, len(failed_names), failed_names


def run_matrix(repo_root: Path) -> dict[str, Any]:
    """Run pytest (excluding live marker) for CLEAN and each seeded defect D01-D12."""
    reports_dir = repo_root / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    targets = ["CLEAN"] + DEFECT_IDS

    def _run_one(target: str) -> dict[str, Any]:
        junit_file = reports_dir / f"junit_{target}.xml"
        env = os.environ.copy()
        env["SUT_DEFECTS"] = "" if target == "CLEAN" else target
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "-m",
            "not live",
            f"--junitxml={junit_file}",
            "-q",
            "--tb=no",
        ]
        proc = subprocess.run(cmd, cwd=repo_root, env=env, capture_output=True, text=True)
        total, fail_count, failed_tests = _parse_junit_failures(junit_file)
        return {
            "target": target,
            "exit_code": proc.returncode,
            "total_tests": total,
            "failed_count": fail_count,
            "detected": fail_count > 0 if target != "CLEAN" else fail_count == 0,
            "failed_tests": failed_tests,
        }

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_run_one, targets))

    out_json = reports_dir / "defect_detection_matrix.json"
    out_json.write_text(json.dumps({"results": results}, indent=2), encoding="utf-8")

    # Write docs/defect_detection_matrix.md
    lines = [
        "# Defect-Detection Matrix",
        "",
        "Automated execution of the `apiqa` pytest suite against the **CLEAN** demo SUT and each individually enabled seeded defect (`D01`–`D12`).",
        "",
        "| Target | Detected / Status | Failing Tests Count | Sample Failing Test(s) |",
        "|---|---|---:|---|",
    ]
    for row in results:
        tgt = row["target"]
        if tgt == "CLEAN":
            status = "PASS (100% green)" if row["failed_count"] == 0 else "FAIL"
            sample = "—"
        else:
            status = "Yes" if row["detected"] else "No"
            sample = ", ".join(f"`{t}`" for t in row["failed_tests"][:3]) or "—"
        lines.append(f"| `{tgt}` | {status} | {row['failed_count']} | {sample} |")

    (repo_root / "docs" / "defect_detection_matrix.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return {"results": results}


if __name__ == "__main__":
    summary = run_matrix(Path(__file__).resolve().parents[2])
    print(json.dumps(summary, indent=2))

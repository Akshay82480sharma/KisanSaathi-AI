#!/usr/bin/env python3
"""Standalone E2E Test Suite Runner for KisanSaathi-AI.
Executes Tiers 1-4 tests, reports tier-by-tier breakdowns, and outputs ANSI status summaries.
"""

import argparse
import os
import sys
import time
from pathlib import Path

# Ensure project repository root is always in sys.path
REPO_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

import pytest


def print_banner(target: str, base_url: str):
    print("=" * 80)
    print("        KISANSAATHI-AI END-TO-END TEST SUITE RUNNER")
    print("=" * 80)
    print(f" Execution Target : {target.upper()}")
    if target.lower() == "live":
        print(f" Live Base URL    : {base_url}")
    print(f" Timestamp        : {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}")
    print("=" * 80)


def run_tier(tier_num: int, file_path: str, pytest_args: list[str]) -> tuple[int, str]:
    tier_names = {
        1: "Tier 1: Core Feature Coverage (40 Tests)",
        2: "Tier 2: Boundary & Corner Cases (12 Tests)",
        3: "Tier 3: Cross-Feature Combinations (6 Tests)",
        4: "Tier 4: Real-World Scenarios (4 Tests)",
    }
    header = f"Running {tier_names.get(tier_num, f'Tier {tier_num}')}"
    print(f"\n>>> {header} ({file_path})")
    print("-" * 80)

    cmd_args = [file_path] + pytest_args
    start_time = time.time()
    ret_code = pytest.main(cmd_args)
    duration = time.time() - start_time

    status_str = "PASSED" if ret_code == 0 else f"FAILED (code {ret_code})"
    print(f"Result: {status_str} in {duration:.2f}s")
    return ret_code, status_str


def main():
    parser = argparse.ArgumentParser(description="KisanSaathi-AI E2E Test Runner")
    parser.add_argument(
        "--tier",
        type=int,
        choices=[1, 2, 3, 4],
        default=None,
        help="Run only a specific tier (1, 2, 3, or 4). Default: runs all tiers.",
    )
    parser.add_argument(
        "--target",
        type=str,
        choices=["mock", "app", "live"],
        default=os.getenv("E2E_TARGET", "mock"),
        help="Execution target: mock (default), app (in-process FastAPI), live (external URL).",
    )
    parser.add_argument(
        "--base-url",
        type=str,
        default=os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000"),
        help="Base URL when target=live (default: http://127.0.0.1:8000).",
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Run pytest in verbose mode.",
    )

    args = parser.parse_args()

    os.environ["E2E_TARGET"] = args.target
    os.environ["TEST_BASE_URL"] = args.base_url

    print_banner(args.target, args.base_url)

    pytest_args = ["-q"] if not args.verbose else ["-v"]
    pytest_args.extend(["-W", "ignore::DeprecationWarning"])

    tiers = [
        (1, "tests/e2e/test_tier1_features.py"),
        (2, "tests/e2e/test_tier2_boundaries.py"),
        (3, "tests/e2e/test_tier3_cross_feature.py"),
        (4, "tests/e2e/test_tier4_scenarios.py"),
    ]

    if args.tier is not None:
        tiers = [t for t in tiers if t[0] == args.tier]

    results = []
    overall_start = time.time()

    for tier_num, file_path in tiers:
        full_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), file_path)
        if not os.path.exists(full_path):
            full_path = file_path
        ret_code, status_str = run_tier(tier_num, full_path, pytest_args)
        results.append((tier_num, status_str, ret_code))

    total_duration = time.time() - overall_start

    print("\n" + "=" * 80)
    print("                     E2E TEST EXECUTION SUMMARY")
    print("=" * 80)
    all_passed = True
    for tier_num, status_str, ret_code in results:
        status_label = "[ PASS ]" if ret_code == 0 else "[ FAIL ]"
        print(f" Tier {tier_num} : {status_label} {status_str}")
        if ret_code != 0:
            all_passed = False

    print("-" * 80)
    print(f" Total Duration : {total_duration:.2f} seconds")
    verdict = "SUCCESS: ALL TESTS PASSED (100% READY)" if all_passed else "FAILURE: TEST DEFECTS DETECTED"
    print(f" Final Verdict  : {verdict}")
    print("=" * 80)

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
CLI entry point.

Usage:
    python run_pipeline.py --input data/messages.csv --output output/

Generates:
    output/classifications.json
    output/tasks_events.json
    output/sensitive_findings.json
    output/summary.json
"""

import argparse
import json

from src.pipeline import run_pipeline


def main():
    parser = argparse.ArgumentParser(description="Run the L1 message-intelligence pipeline.")
    parser.add_argument("--input", default="data/messages.csv", help="Path to messages.csv")
    parser.add_argument("--output", default="output", help="Directory to write JSON outputs to")
    args = parser.parse_args()

    result = run_pipeline(args.input, args.output)
    print(json.dumps(result["summary"], indent=2))
    print(f"\nWrote {len(result['classifications'])} classifications, "
          f"{len(result['tasks_events'])} tasks/events, "
          f"{len(result['sensitive_findings'])} sensitive findings to '{args.output}/'.")


if __name__ == "__main__":
    main()

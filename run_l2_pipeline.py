#!/usr/bin/env python3
"""
Usage:
    python run_pipeline.py                      # generate L1 outputs first
    python run_l2_pipeline.py \
        --l1-output output \
        --l1-messages data/messages.csv \
        --l2-messages data/l2_messages.csv \
        --demo-messages data/l2_demo_messages.csv \
        --demo-queries data/l2_demo_queries.csv \
        --output output
"""

import argparse
import json

from src.l2_pipeline import run_l2_pipeline


def main():
    parser = argparse.ArgumentParser(description="Run the L2 extension pipeline.")
    parser.add_argument("--l1-output", default="output")
    parser.add_argument("--l1-messages", default="data/messages.csv")
    parser.add_argument("--l2-messages", default="data/l2_messages.csv")
    parser.add_argument("--demo-messages", default="data/l2_demo_messages.csv")
    parser.add_argument("--demo-queries", default="data/l2_demo_queries.csv")
    parser.add_argument("--output", default="output")
    args = parser.parse_args()

    result = run_l2_pipeline(
        l1_output_dir=args.l1_output,
        l1_messages_csv=args.l1_messages,
        l2_messages_csv=args.l2_messages,
        output_dir=args.output,
        demo_messages_csv=args.demo_messages,
        demo_queries_csv=args.demo_queries,
    )
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    main()

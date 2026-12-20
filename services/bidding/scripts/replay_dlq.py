#!/usr/bin/env python3
"""Replay messages from an SQS DLQ back to its source queue (BB-010 / 13.2)."""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Redrive DLQ messages to source queue.")
    parser.add_argument("--dlq-url", required=True)
    parser.add_argument("--source-url", required=True)
    parser.add_argument("--max", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    try:
        import boto3
    except ImportError:
        print("boto3 required for DLQ replay", file=sys.stderr)
        return 1

    sqs = boto3.client("sqs")
    moved = 0
    while moved < args.max:
        resp = sqs.receive_message(QueueUrl=args.dlq_url, MaxNumberOfMessages=10, WaitTimeSeconds=1)
        messages = resp.get("Messages", [])
        if not messages:
            break
        for msg in messages:
            if args.dry_run:
                print("would replay", msg.get("MessageId"))
            else:
                body = msg["Body"]
                sqs.send_message(QueueUrl=args.source_url, MessageBody=body)
                sqs.delete_message(QueueUrl=args.dlq_url, ReceiptHandle=msg["ReceiptHandle"])
            moved += 1
            if moved >= args.max:
                break
    print(f"replay complete moved={moved} dry_run={args.dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
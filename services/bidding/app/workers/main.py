"""Worker entrypoint: outbox relay loop (SQS consumers in later tickets)."""

from __future__ import annotations

import argparse
import os

from app.events.publisher import EventBridgePublisher, InMemoryPublisher
from app.workers.outbox_relay import run_loop, run_relay_once


def main() -> None:
    parser = argparse.ArgumentParser(prog="bidding-worker")
    parser.add_argument("--once", action="store_true", help="Relay one batch and exit")
    args = parser.parse_args()
    bus = os.getenv("EVENT_BUS_NAME", "bidding-local")
    endpoint = os.getenv("AWS_ENDPOINT_URL")
    publisher = (
        EventBridgePublisher(bus_name=bus, endpoint_url=endpoint)
        if endpoint
        else InMemoryPublisher()
    )
    if args.once:
        count = run_relay_once(publisher)
        print(f"relayed={count}")
        return
    run_loop(publisher)


if __name__ == "__main__":
    main()

from __future__ import annotations

from typing import Any, Protocol


class EventPublisher(Protocol):
    def publish(self, *, source: str, detail_type: str, detail: dict[str, Any]) -> None: ...


class InMemoryPublisher:
    """Local/test publisher capturing PutEvents payloads."""

    def __init__(self) -> None:
        self.published: list[dict[str, Any]] = []

    def publish(self, *, source: str, detail_type: str, detail: dict[str, Any]) -> None:
        self.published.append(
            {"source": source, "detail_type": detail_type, "detail": detail},
        )


class EventBridgePublisher:
    """Publish to EventBridge (or Localstack) when endpoint URL is set."""

    def __init__(
        self,
        *,
        bus_name: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,
    ) -> None:
        import boto3

        kwargs: dict[str, Any] = {"region_name": region}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
        self._client = boto3.client("events", **kwargs)
        self._bus = bus_name

    def publish(self, *, source: str, detail_type: str, detail: dict[str, Any]) -> None:
        import json

        self._client.put_events(
            Entries=[
                {
                    "Source": source,
                    "DetailType": detail_type,
                    "Detail": json.dumps(detail),
                    "EventBusName": self._bus,
                }
            ]
        )
"""VAPID Web Push delivery adapter."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from pywebpush import WebPushException, webpush


class PushDeliveryError(RuntimeError):
    """A single push notification could not be delivered."""

    def __init__(self, status_code: int | None) -> None:
        super().__init__("Push notification delivery failed.")
        self.status_code = status_code


PushSender = Callable[[Mapping[str, Any], str], None]


def create_push_sender(config: Mapping[str, Any]) -> PushSender | None:
    """Build a VAPID sender when all required settings are present."""
    public_key = config.get("VAPID_PUBLIC_KEY")
    private_key = config.get("VAPID_PRIVATE_KEY")
    claim_email = config.get("VAPID_CLAIM_EMAIL")
    if not all((public_key, private_key, claim_email)):
        return None

    def send(subscription: Mapping[str, Any], payload: str) -> None:
        try:
            webpush(
                subscription_info={
                    "endpoint": subscription["endpoint"],
                    "keys": {
                        "p256dh": subscription["p256dh"],
                        "auth": subscription["auth"],
                    },
                },
                data=payload,
                vapid_private_key=private_key,
                vapid_claims={"sub": claim_email},
            )
        except WebPushException as exc:
            response = exc.response
            status_code = response.status_code if response is not None else None
            raise PushDeliveryError(status_code) from exc

    return send

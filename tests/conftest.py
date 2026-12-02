from __future__ import annotations

from shadow_eval.models import Action, Source


def make_action(
    *,
    case_id: str = "c1",
    source: Source = Source.AGENT,
    action_type: str = "refund",
    target: str = "order-1",
    fields: dict | None = None,
    timestamp: str | None = None,
) -> Action:
    return Action(
        case_id=case_id,
        source=source,
        action_type=action_type,
        target=target,
        fields=fields or {},
        timestamp=timestamp,
    )

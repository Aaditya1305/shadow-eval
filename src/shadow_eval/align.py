"""Deterministic case grouping and action alignment.

Within a case, actions are matched in two passes:

1. exact ``(action_type, target)`` matches, one-to-one in input order;
2. remaining actions with the same ``action_type``, paired to the closest
   remaining target using :class:`difflib.SequenceMatcher`.

Leftover agent actions are extras; leftover human actions are misses.
"""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher

from shadow_eval.models import Action, Pair


def group_by_case(actions: list[Action]) -> dict[str, list[Action]]:
    grouped: dict[str, list[Action]] = defaultdict(list)
    for action in actions:
        grouped[action.case_id].append(action)
    return grouped


def case_ids(agent_actions: list[Action], human_actions: list[Action]) -> set[str]:
    return {action.case_id for action in agent_actions} | {
        action.case_id for action in human_actions
    }


def _similarity(left: str, right: str) -> float:
    return SequenceMatcher(None, left, right).ratio()


def _align_case(case_id: str, agents: list[Action], humans: list[Action]) -> list[Pair]:
    remaining_agents = list(enumerate(agents))
    remaining_humans = list(enumerate(humans))
    matched: list[Pair] = []

    # Pass 1: exact (action_type, target). Stable because both lists preserve order.
    by_key: dict[tuple[str, str], list[tuple[int, Action]]] = defaultdict(list)
    for item in remaining_humans:
        action = item[1]
        by_key[(action.action_type, action.target)].append(item)
    used_humans: set[int] = set()
    still_agents: list[tuple[int, Action]] = []
    for item in remaining_agents:
        action = item[1]
        candidates = by_key.get((action.action_type, action.target), [])
        chosen = next(
            (candidate for candidate in candidates if candidate[0] not in used_humans),
            None,
        )
        if chosen is None:
            still_agents.append(item)
            continue
        used_humans.add(chosen[0])
        matched.append(Pair(case_id=case_id, agent=action, human=chosen[1]))

    # Pass 2: same action_type, closest target.
    still_humans = [item for item in remaining_humans if item[0] not in used_humans]
    extras: list[Pair] = []
    for _, agent in still_agents:
        same_type = [
            (index, human)
            for index, human in still_humans
            if human.action_type == agent.action_type
        ]
        if not same_type:
            extras.append(Pair(case_id=case_id, agent=agent))
            continue
        # Highest similarity wins; ties keep the earliest human action.
        best_index, best_human = max(
            same_type, key=lambda item: (_similarity(agent.target, item[1].target), -item[0])
        )
        still_humans = [item for item in still_humans if item[0] != best_index]
        matched.append(Pair(case_id=case_id, agent=agent, human=best_human))

    missed = [Pair(case_id=case_id, human=human) for _, human in still_humans]
    return matched + extras + missed


def align(agent_actions: list[Action], human_actions: list[Action]) -> list[Pair]:
    """Align two action lists, returning pairs for every action."""

    agents_by_case = group_by_case(agent_actions)
    humans_by_case = group_by_case(human_actions)
    pairs: list[Pair] = []
    for case_id in sorted(case_ids(agent_actions, human_actions)):
        pairs.extend(
            _align_case(
                case_id,
                agents_by_case.get(case_id, []),
                humans_by_case.get(case_id, []),
            )
        )
    return pairs

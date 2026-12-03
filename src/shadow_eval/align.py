"""Deterministic case grouping and action alignment.

Within a case, actions are matched in two passes:

1. exact ``(action_type, target)`` matches, one-to-one in input order;
2. optional fuzzy matching for remaining actions with the same ``action_type``
   whose target similarity is at least ``min_target_similarity`` (default 0.8).
   Fuzzy matching is opt-in: ``strict_target`` defaults to true, which keeps
   pass 2 limited to exact target matches. Set ``strict_target: false`` to
   enable it. Candidate pairs are assigned globally best-first rather than
   greedily in input order.

Leftover agent actions are extras; leftover human actions are misses.
"""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher

from shadow_eval.config import NormalizerConfig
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


def _align_case(
    case_id: str,
    agents: list[Action],
    humans: list[Action],
    *,
    min_target_similarity: float,
    strict_target: bool,
) -> list[Pair]:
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

    # Pass 2: same action_type with a sufficiently similar target, globally best-first.
    still_humans = [item for item in remaining_humans if item[0] not in used_humans]
    candidates: list[tuple[float, int, int]] = []
    for agent_index, agent in still_agents:
        for human_index, human in still_humans:
            if agent.action_type != human.action_type:
                continue
            if strict_target and agent.target != human.target:
                continue
            similarity = _similarity(agent.target, human.target)
            if similarity < min_target_similarity:
                continue
            candidates.append((similarity, agent_index, human_index))
    candidates.sort(key=lambda item: (-item[0], item[1], item[2]))

    agents_by_index = dict(still_agents)
    humans_by_index = dict(still_humans)
    used_agent_indexes: set[int] = set()
    used_human_indexes: set[int] = set()
    for _, agent_index, human_index in candidates:
        if agent_index in used_agent_indexes or human_index in used_human_indexes:
            continue
        used_agent_indexes.add(agent_index)
        used_human_indexes.add(human_index)
        matched.append(
            Pair(
                case_id=case_id,
                agent=agents_by_index[agent_index],
                human=humans_by_index[human_index],
            )
        )

    extras = [
        Pair(case_id=case_id, agent=action)
        for index, action in still_agents
        if index not in used_agent_indexes
    ]
    missed = [
        Pair(case_id=case_id, human=action)
        for index, action in still_humans
        if index not in used_human_indexes
    ]
    return matched + extras + missed


def align(
    agent_actions: list[Action],
    human_actions: list[Action],
    *,
    config: NormalizerConfig | None = None,
    min_target_similarity: float | None = None,
    strict_target: bool | None = None,
) -> list[Pair]:
    """Align two action lists, returning pairs for every action."""

    config = config or NormalizerConfig()
    similarity_threshold = (
        config.min_target_similarity
        if min_target_similarity is None
        else min_target_similarity
    )
    strict = config.strict_target if strict_target is None else strict_target

    agents_by_case = group_by_case(agent_actions)
    humans_by_case = group_by_case(human_actions)
    pairs: list[Pair] = []
    for case_id in sorted(case_ids(agent_actions, human_actions)):
        pairs.extend(
            _align_case(
                case_id,
                agents_by_case.get(case_id, []),
                humans_by_case.get(case_id, []),
                min_target_similarity=similarity_threshold,
                strict_target=strict,
            )
        )
    return pairs

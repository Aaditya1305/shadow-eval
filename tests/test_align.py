from __future__ import annotations

from conftest import make_action

from shadow_eval.align import align
from shadow_eval.config import NormalizerConfig
from shadow_eval.models import Source


def test_exact_match_and_leftovers() -> None:
    agents = [
        make_action(action_type="refund", target="order-1"),
        make_action(action_type="tag", target="vip"),
    ]
    humans = [
        make_action(source=Source.HUMAN, action_type="refund", target="order-1"),
        make_action(source=Source.HUMAN, action_type="reply", target="customer"),
    ]
    pairs = align(agents, humans)
    labels = {
        (
            pair.agent.target if pair.agent else None,
            pair.human.target if pair.human else None,
        )
        for pair in pairs
    }
    assert labels == {("order-1", "order-1"), ("vip", None), (None, "customer")}
    assert sum(pair.is_aligned for pair in pairs) == 1


def test_closest_target_is_used_for_same_action_type() -> None:
    agents = [make_action(action_type="escalate", target="tier-3")]
    humans = [
        make_action(source=Source.HUMAN, action_type="escalate", target="tier-2"),
        make_action(source=Source.HUMAN, action_type="escalate", target="tier-0"),
    ]
    pairs = align(agents, humans, config=NormalizerConfig(strict_target=False))
    aligned = [pair for pair in pairs if pair.is_aligned]
    assert len(aligned) == 1
    assert aligned[0].human is not None
    assert aligned[0].human.target == "tier-2"
    assert sum(1 for pair in pairs if pair.human is not None and pair.agent is None) == 1


def test_strict_target_is_the_default() -> None:
    assert NormalizerConfig().strict_target is True
    agents = [make_action(action_type="escalate", target="tier-3")]
    humans = [make_action(source=Source.HUMAN, action_type="escalate", target="tier-2")]
    pairs = align(agents, humans)
    assert not any(pair.is_aligned for pair in pairs)
    assert any(pair.agent is not None and pair.human is None for pair in pairs)
    assert any(pair.agent is None and pair.human is not None for pair in pairs)


def test_many_to_one_agent_side() -> None:
    agents = [
        make_action(action_type="tag", target="vip"),
        make_action(action_type="tag", target="vip"),
    ]
    humans = [make_action(source=Source.HUMAN, action_type="tag", target="vip")]
    pairs = align(agents, humans)
    assert sum(pair.is_aligned for pair in pairs) == 1
    assert sum(1 for pair in pairs if pair.agent is not None and pair.human is None) == 1


def test_many_to_one_human_side() -> None:
    agents = [make_action(action_type="tag", target="vip")]
    humans = [
        make_action(source=Source.HUMAN, action_type="tag", target="vip"),
        make_action(source=Source.HUMAN, action_type="tag", target="vip"),
    ]
    pairs = align(agents, humans)
    assert sum(pair.is_aligned for pair in pairs) == 1
    assert sum(1 for pair in pairs if pair.human is not None and pair.agent is None) == 1


def test_human_only_case_is_missed() -> None:
    humans = [make_action(source=Source.HUMAN, case_id="c9", action_type="reply")]
    pairs = align([], humans)
    assert len(pairs) == 1
    assert pairs[0].human is not None
    assert pairs[0].agent is None


def test_agent_only_case_is_extra() -> None:
    agents = [make_action(case_id="c9", action_type="reply")]
    pairs = align(agents, [])
    assert len(pairs) == 1
    assert pairs[0].agent is not None
    assert pairs[0].human is None


def test_empty_inputs_produce_no_pairs() -> None:
    assert align([], []) == []


def test_multiple_cases_are_sorted() -> None:
    agents = [
        make_action(case_id="b", action_type="reply"),
        make_action(case_id="a", action_type="reply"),
    ]
    humans = [
        make_action(source=Source.HUMAN, case_id="b", action_type="reply"),
        make_action(source=Source.HUMAN, case_id="a", action_type="reply"),
    ]
    pairs = align(agents, humans)
    assert [pair.case_id for pair in pairs] == ["a", "b"]


def test_different_types_do_not_align_even_with_same_target() -> None:
    agents = [make_action(action_type="reply", target="customer")]
    humans = [make_action(source=Source.HUMAN, action_type="tag", target="customer")]
    pairs = align(agents, humans)
    assert not any(pair.is_aligned for pair in pairs)
    assert {pair.agent is not None for pair in pairs} == {True, False}


def test_pass_two_requires_min_target_similarity() -> None:
    agents = [make_action(action_type="escalate", target="alpha")]
    humans = [make_action(source=Source.HUMAN, action_type="escalate", target="omega")]
    pairs = align(agents, humans)
    assert len(pairs) == 2
    assert any(pair.agent is not None and pair.human is None for pair in pairs)
    assert any(pair.agent is None and pair.human is not None for pair in pairs)


def test_min_target_similarity_is_configurable() -> None:
    agents = [make_action(action_type="escalate", target="alpha")]
    humans = [make_action(source=Source.HUMAN, action_type="escalate", target="omega")]
    pairs = align(
        agents,
        humans,
        config=NormalizerConfig(min_target_similarity=0.1, strict_target=False),
    )
    aligned = [pair for pair in pairs if pair.is_aligned]
    assert len(aligned) == 1
    assert len(pairs) == 1


def test_strict_target_turns_target_mismatch_into_extra_and_missed() -> None:
    agents = [make_action(action_type="escalate", target="tier-3")]
    humans = [make_action(source=Source.HUMAN, action_type="escalate", target="tier-2")]
    pairs = align(agents, humans, config=NormalizerConfig(strict_target=True))
    assert not any(pair.is_aligned for pair in pairs)
    assert any(pair.agent is not None and pair.human is None for pair in pairs)
    assert any(pair.agent is None and pair.human is not None for pair in pairs)


def test_pass_two_assigns_globally_best_first() -> None:
    agents = [
        make_action(action_type="escalate", target="order-10"),
        make_action(action_type="escalate", target="order-100"),
    ]
    humans = [
        make_action(source=Source.HUMAN, action_type="escalate", target="order-1000"),
        make_action(source=Source.HUMAN, action_type="escalate", target="order-11"),
    ]
    pairs = align(agents, humans, config=NormalizerConfig(strict_target=False))
    aligned = {
        (pair.agent.target, pair.human.target)
        for pair in pairs
        if pair.agent is not None and pair.human is not None
    }
    assert ("order-100", "order-1000") in aligned
    assert ("order-10", "order-11") in aligned

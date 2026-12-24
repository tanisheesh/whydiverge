"""Delta debugging."""

from hypothesis import given
from hypothesis import strategies as st

from whydiverge.ddmin import ddmin

ITEMS = tuple("abcdefg")


@given(st.sets(st.sampled_from(ITEMS)))
def test_finds_exactly_the_needed_items(needed: set[str]) -> None:
    assert set(ddmin(ITEMS, lambda chosen: needed <= set(chosen))) == needed


@given(st.lists(st.sets(st.sampled_from(ITEMS), min_size=1), min_size=1, max_size=4))
def test_result_is_accepted_and_no_item_can_go(options: list[set[str]]) -> None:
    def accept(chosen: tuple[str, ...]) -> bool:
        return any(option <= set(chosen) for option in options)

    found = ddmin(ITEMS, accept)
    assert accept(found)
    assert not any(accept(tuple(x for x in found if x != item)) for item in found)


def test_no_items() -> None:
    assert ddmin((), lambda _: True) == ()


def test_each_subset_is_tried_once() -> None:
    seen: list[tuple[str, ...]] = []

    def accept(chosen: tuple[str, ...]) -> bool:
        seen.append(chosen)
        return {"b", "f"} <= set(chosen)

    ddmin(ITEMS, accept)
    assert len(seen) == len(set(seen))

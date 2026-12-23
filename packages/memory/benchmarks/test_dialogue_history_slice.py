import pytest

from answer_dialogue_memos import whole_history_slice


def test_whole_history_slice_preserves_interleaved_frozen_order():
    units = [('a', '0'), ('b', '0'), ('c', '0'), ('a', '1'), ('b', '1')]
    assert whole_history_slice(units, 0, 2) == [units[0], units[3]]
    assert whole_history_slice(units, 1, 2) == [units[1], units[4]]
    assert whole_history_slice(units, 0, 4) == [units[i] for i in (0, 1, 3, 4)]
    with pytest.raises(ValueError, match='split a frozen history'):
        whole_history_slice(units, 0, 3)
    with pytest.raises(ValueError, match='slice exceeds'):
        whole_history_slice(units, 3, 1)

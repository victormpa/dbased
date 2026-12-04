import uuid

import pytest

from dbased.ids import ALPHABET, LENGTH, decode, encode, is_valid, new_id


def test_new_id_shape():
    short_id = new_id()
    assert len(short_id) == LENGTH
    assert set(short_id) <= set(ALPHABET)


def test_new_id_unique():
    assert len({new_id() for _ in range(1000)}) == 1000


@pytest.mark.parametrize("value", [uuid.UUID(int=0), uuid.UUID(int=(1 << 128) - 1), uuid.uuid4()])
def test_round_trip(value):
    assert decode(encode(value)) == value


@pytest.mark.parametrize("bad", ["", "abc", "0" * LENGTH, "z" * LENGTH, "2" * (LENGTH + 1)])
def test_decode_rejects_invalid(bad):
    with pytest.raises(ValueError):
        decode(bad)
    assert not is_valid(bad)


def test_is_valid():
    assert is_valid(new_id())
    assert not is_valid(None)

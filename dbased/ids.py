"""Short UUIDs: uuid4 values encoded as fixed-length base57 strings.

Every primary key in dbased is a short UUID -- never an auto-increment integer.
"""

import uuid

# Same alphabet as the `shortuuid` package: no visually ambiguous 0, O, 1, I, l.
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
LENGTH = 22  # ceil(log57(2**128))

_BASE = len(ALPHABET)
_INDEX = {char: i for i, char in enumerate(ALPHABET)}


def encode(value: uuid.UUID) -> str:
    number = value.int
    chars = []
    while number:
        number, remainder = divmod(number, _BASE)
        chars.append(ALPHABET[remainder])
    return "".join(reversed(chars)).rjust(LENGTH, ALPHABET[0])


def decode(short_id: str) -> uuid.UUID:
    if len(short_id) != LENGTH:
        raise ValueError(f"short id must be {LENGTH} characters long")
    number = 0
    for char in short_id:
        if char not in _INDEX:
            raise ValueError(f"invalid short id character: {char!r}")
        number = number * _BASE + _INDEX[char]
    if number >= 1 << 128:
        raise ValueError("short id out of range")
    return uuid.UUID(int=number)


def new_id() -> str:
    return encode(uuid.uuid4())


def is_valid(short_id: str) -> bool:
    try:
        decode(short_id)
    except (TypeError, ValueError):
        return False
    return True

"""Access rules for the data routes.

Each collection stores a `rules` expression. Until its interpreter is built, every action is allowed.
"""

from dbased.models import Collection


def allowed(collection: Collection, action: str, record: dict | None = None) -> bool:
    """Whether `action` (`list`, `view`, `create`, `update` or `delete`) is allowed on `collection`."""
    return True

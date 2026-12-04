from datetime import timedelta


class Config:
    """Application settings. Use the shared `config` instance rather than creating new ones."""

    # Seconds between sweeps that remove expired user sessions.
    SESSION_CLEANUP_INTERVAL: int = 3600

    # How long a user or admin login token stays valid.
    SESSION_TTL: timedelta = timedelta(days=30)

    # Mount the admin console router at /_. Read once when `dbased.server` is imported.
    CONSOLE_ENABLED: bool = True


config = Config()

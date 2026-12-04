class Config:
    """Application settings. Use the shared `config` instance rather than creating new ones."""

    # Seconds between sweeps that remove expired user sessions.
    SESSION_CLEANUP_INTERVAL: int = 3600


config = Config()

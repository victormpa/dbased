from dbased import config
from dbased.config import Config
from dbased.config import config as module_config


def test_config_is_singleton():
    assert isinstance(config, Config)
    assert config is module_config


def test_session_cleanup_interval():
    assert config.SESSION_CLEANUP_INTERVAL == 3600
    assert isinstance(config.SESSION_CLEANUP_INTERVAL, int)

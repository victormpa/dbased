import copy
from pathlib import Path

import click

from dbased.db import default_data_dir


@click.group()
def cli():
    """dbased CLI"""


@cli.command()
def init():
    click.echo("Initialized")


@cli.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host.")
@click.option("--port", default=8000, show_default=True, type=int, help="Bind port.")
@click.option(
    "--data-directory",
    type=click.Path(file_okay=False, path_type=Path),
    default=default_data_dir,
    show_default="$cwd/data",
    help="Directory holding the system.sqlite database.",
)
def serve(host, port, data_directory):
    """Start the HTTP server."""
    import uvicorn
    from uvicorn.config import LOGGING_CONFIG

    from dbased.server import app

    # Route dbased's own loggers through uvicorn's formatter so they match its "INFO:     ..." style.
    log_config = copy.deepcopy(LOGGING_CONFIG)
    log_config["loggers"]["dbased"] = {"handlers": ["default"], "level": "INFO", "propagate": False}

    app.state.data_dir = data_directory.resolve()
    uvicorn.run(app, host=host, port=port, log_config=log_config)

import copy
from pathlib import Path

import click

from dbased.db import default_data_dir

data_directory_option = click.option(
    "--data-directory",
    type=click.Path(file_okay=False, path_type=Path),
    default=default_data_dir,
    show_default="$cwd/data",
    help="Directory holding the system.sqlite database.",
)


@click.group()
def cli():
    """dbased CLI"""


@cli.command()
def init():
    click.echo("Initialized")


@cli.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host.")
@click.option("--port", default=8000, show_default=True, type=int, help="Bind port.")
@data_directory_option
@click.option(
    "--console/--no-console",
    default=None,
    help="Mount the admin console at /_ (defaults to config.CONSOLE_ENABLED).",
)
def serve(host, port, data_directory, console):
    """Start the HTTP server."""
    import uvicorn
    from uvicorn.config import LOGGING_CONFIG

    from dbased import config

    # Must happen before importing dbased.server, which reads the flag when it mounts routers.
    if console is not None:
        config.CONSOLE_ENABLED = console

    from dbased.server import app

    # Route dbased's own loggers through uvicorn's formatter so they match its "INFO:     ..." style.
    log_config = copy.deepcopy(LOGGING_CONFIG)
    log_config["loggers"]["dbased"] = {"handlers": ["default"], "level": "INFO", "propagate": False}

    app.state.data_dir = data_directory.resolve()
    uvicorn.run(app, host=host, port=port, log_config=log_config)


@cli.group()
def admin():
    """Manage console admins."""


@admin.command("create")
@click.option("--name", required=True, help="Admin display name.")
@click.option("--email", required=True, help="Admin login email.")
@click.password_option(help="Admin password (prompted when omitted).")
@data_directory_option
def create_admin(name, email, password, data_directory):
    """Create a console admin."""
    from pydantic import ValidationError
    from sqlalchemy.exc import IntegrityError

    from dbased.auth import hash_password
    from dbased.db import SessionLocal, create_db_engine, migrate
    from dbased.models import Admin
    from dbased.routes.admin.auth import AdminCreate

    try:
        payload = AdminCreate(name=name, email=email, password=password)
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors())
        raise click.UsageError(problems)

    engine = create_db_engine(data_directory.resolve())
    try:
        migrate(engine)
        SessionLocal.configure(bind=engine)
        with SessionLocal() as db:
            new_admin = Admin(name=payload.name, email=payload.email, password=hash_password(payload.password))
            db.add(new_admin)
            try:
                db.commit()
            except IntegrityError:
                raise click.ClickException("email already registered")
    finally:
        engine.dispose()
    click.echo(f"Created admin {new_admin.id} ({new_admin.email})")

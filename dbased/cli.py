import click


@click.group()
def cli():
    """dbased CLI"""


@cli.command()
def init():
    click.echo("Initialized")


@cli.command()
@click.option("--host", default="127.0.0.1", show_default=True, help="Bind host.")
@click.option("--port", default=8000, show_default=True, type=int, help="Bind port.")
def server(host, port):
    """Start the HTTP server."""
    import uvicorn

    uvicorn.run("dbased.server:app", host=host, port=port)

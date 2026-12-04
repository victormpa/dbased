import click


@click.group()
def cli():
    """dbased CLI"""


@cli.command()
def init():
    click.echo("Initialized")

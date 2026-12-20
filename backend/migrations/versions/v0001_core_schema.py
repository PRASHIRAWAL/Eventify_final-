"""Create the Eventify V4 SQLModel schema on a fresh PostgreSQL database."""

from sqlmodel import SQLModel


def upgrade(connection):
    SQLModel.metadata.create_all(connection)

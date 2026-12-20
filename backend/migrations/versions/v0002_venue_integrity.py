"""Add database-enforced interval exclusivity for reservations and blocks."""

from ..postgresql import _install_venue_exclusion


def upgrade(connection):
    _install_venue_exclusion(connection)

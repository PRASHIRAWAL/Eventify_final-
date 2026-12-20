"""Protect immutable records and serialize committee appointment validation."""

from ..postgresql import _install_appointment_guard, _install_audit_guards, _create_indexes


def upgrade(connection):
    _install_audit_guards(connection)
    _install_appointment_guard(connection)
    _create_indexes(connection)

"""Domain model: numbered tickets for a bank branch, tagged by service type."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class ServiceType(str, Enum):
    DEPOSITO = "deposito"
    RETIRO = "retiro"
    GESTION_CUENTA = "gestion_cuenta"

    @property
    def label(self) -> str:
        return {"deposito": "Depósitos", "retiro": "Retiros", "gestion_cuenta": "Gestión de cuenta"}[self.value]

    @classmethod
    def parse(cls, value: object) -> "ServiceType":
        """Accept a ServiceType or its exact string value; reject anything else with a clear message."""
        if isinstance(value, cls):
            return value
        if isinstance(value, str):
            try:
                return cls(value.strip().lower())
            except ValueError:
                pass
        valid = ", ".join(f'"{service.value}"' for service in cls)
        raise InvalidServiceError(f"Tipo de servicio no válido: {value!r}. Usa uno de: {valid}.")


class InvalidServiceError(ValueError):
    """Raised when a ticket is requested for a service the branch does not offer."""


class InvalidTicketError(ValueError):
    """Raised when ticket data is incomplete (e.g. empty client name)."""


@dataclass(frozen=True)
class Ticket:
    number: int
    client_name: str
    service_type: ServiceType
    issued_at: datetime

    def describe(self) -> str:
        return f"#{self.number:03d} {self.client_name} · {self.service_type.label} · {self.issued_at.astimezone():%H:%M:%S}"

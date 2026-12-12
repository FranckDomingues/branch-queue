"""Branch queue: one FIFO queue per service type plus a global ticket counter.

`call_next(service)` only touches that service's deque, so it is O(1) no matter how many clients wait
for other services. One lock guards the counter and all queues (see DESIGN.md).
"""
from __future__ import annotations

import threading
from collections import deque
from datetime import datetime, timezone
from typing import Callable

from branch.models import InvalidTicketError, ServiceType, Ticket


class EmptyServiceQueueError(LookupError):
    """Raised by call_next()/peek_next() when nobody waits for that service."""

    def __init__(self, service: ServiceType, operation: str) -> None:
        super().__init__(f"No hay clientes esperando para {service.label} ({service.value}): no se puede ejecutar {operation}().")
        self.service = service
        self.operation = operation


class BranchQueue:
    def __init__(self, clock: Callable[[], datetime] | None = None) -> None:
        self._queues: dict[ServiceType, deque[Ticket]] = {service: deque() for service in ServiceType}
        self._last_number = 0
        self._lock = threading.Lock()
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def issue_ticket(self, client_name: str, service_type: str | ServiceType) -> Ticket:
        """Create the next globally numbered ticket and enqueue it in its service queue."""
        service = ServiceType.parse(service_type)  # invalid service → InvalidServiceError, nothing issued
        name = client_name.strip() if isinstance(client_name, str) else ""
        if not name:
            raise InvalidTicketError("El nombre del cliente es obligatorio.")
        with self._lock:
            # Number and enqueue in the same critical section: numbers are unique and each
            # service queue stays in issue order.
            self._last_number += 1
            ticket = Ticket(number=self._last_number, client_name=name, service_type=service, issued_at=self._clock())
            self._queues[service].append(ticket)
        return ticket

    def call_next(self, service_type: str | ServiceType) -> Ticket:
        """Dequeue the client who has waited longest for this service (O(1))."""
        service = ServiceType.parse(service_type)
        with self._lock:
            queue = self._queues[service]
            if not queue:
                raise EmptyServiceQueueError(service, "call_next")
            return queue.popleft()  # removal happens before anyone serves the client

    def peek_next(self, service_type: str | ServiceType) -> Ticket:
        service = ServiceType.parse(service_type)
        with self._lock:
            queue = self._queues[service]
            if not queue:
                raise EmptyServiceQueueError(service, "peek_next")
            return queue[0]

    def list_waiting(self) -> dict[str, list[Ticket]]:
        """{service value: tickets in call order} — a snapshot copy."""
        with self._lock:
            return {service.value: list(self._queues[service]) for service in ServiceType}

    def stats(self) -> dict[str, int]:
        """Waiting clients per service plus "total"."""
        with self._lock:
            counts = {service.value: len(self._queues[service]) for service in ServiceType}
        counts["total"] = sum(counts.values())
        return counts

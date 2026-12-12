"""Text menu for the branch kiosk/agents. Input/output are injectable for tests."""
from __future__ import annotations

from typing import Callable

from branch.models import InvalidServiceError, InvalidTicketError, ServiceType
from branch.queue import BranchQueue, EmptyServiceQueueError

MENU = """
=== Banco Meridional · Cola de la sucursal ===
1. Emitir ticket
2. Llamar al siguiente cliente de un servicio
3. Ver lista de espera por servicio
4. Ver estadísticas
5. Salir"""

SERVICE_MENU = "Servicio (1 = deposito, 2 = retiro, 3 = gestion_cuenta): "
SERVICE_BY_OPTION = {"1": ServiceType.DEPOSITO, "2": ServiceType.RETIRO, "3": ServiceType.GESTION_CUENTA}


class BranchCLI:
    def __init__(
        self,
        queue: BranchQueue | None = None,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self.queue = queue if queue is not None else BranchQueue()
        self._input = input_fn
        self._print = output_fn
        self._actions = {"1": self.issue_ticket, "2": self.call_next, "3": self.show_waiting, "4": self.show_stats}

    def run(self) -> None:
        while True:
            self._print(MENU)
            try:
                choice = self._input("Elige una opción (1-5): ").strip()
                if choice == "5":
                    self._print("Saliendo del gestor de la sucursal.")
                    return
                action = self._actions.get(choice)
                if action is None:
                    self._print("Opción no válida. Escribe un número del 1 al 5.")
                    continue
                action()
            except (EOFError, KeyboardInterrupt):
                self._print("\nSaliendo del gestor de la sucursal.")
                return

    def _ask_service(self) -> ServiceType | None:
        """Accept 1-3 or the service name; print a clear message and return None otherwise."""
        raw = self._input(SERVICE_MENU).strip()
        if raw in SERVICE_BY_OPTION:
            return SERVICE_BY_OPTION[raw]
        try:
            return ServiceType.parse(raw)
        except InvalidServiceError as error:
            self._print(str(error))
            return None

    def issue_ticket(self) -> None:
        name = self._input("Nombre del cliente: ")
        service = self._ask_service()
        if service is None:
            self._print("No se emitió ningún ticket.")
            return
        try:
            ticket = self.queue.issue_ticket(name, service)
        except InvalidTicketError as error:
            self._print(f"No se emitió ningún ticket: {error}")
            return
        self._print(f"Ticket emitido: {ticket.describe()}")

    def call_next(self) -> None:
        service = self._ask_service()
        if service is None:
            return
        try:
            ticket = self.queue.call_next(service)
        except EmptyServiceQueueError:
            self._print(f"No hay clientes esperando para {service.label}.")
            return
        self._print(f"Llamando a {ticket.describe()}")

    def show_waiting(self) -> None:
        waiting = self.queue.list_waiting()
        for service in ServiceType:
            tickets = waiting[service.value]
            self._print(f"{service.label} ({len(tickets)}):")
            if not tickets:
                self._print("   (nadie en espera)")
            for ticket in tickets:
                self._print(f"   {ticket.describe()}")

    def show_stats(self) -> None:
        stats = self.queue.stats()
        parts = " · ".join(f"{service.label}: {stats[service.value]}" for service in ServiceType)
        self._print(f"En espera — {parts} · total: {stats['total']}")

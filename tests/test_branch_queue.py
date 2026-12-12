import threading
import unittest
from datetime import datetime, timedelta, timezone

from branch.models import InvalidServiceError, InvalidTicketError, ServiceType, Ticket
from branch.queue import BranchQueue, EmptyServiceQueueError


def fake_clock():
    start = datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc)
    ticks = iter(range(10_000))
    return lambda: start + timedelta(seconds=next(ticks))


class IssueTicketTests(unittest.TestCase):
    def setUp(self):
        self.queue = BranchQueue(clock=fake_clock())

    def test_ticket_fields(self):
        ticket = self.queue.issue_ticket("  Ana  ", "deposito")
        self.assertIsInstance(ticket, Ticket)
        self.assertEqual((ticket.number, ticket.client_name, ticket.service_type), (1, "Ana", ServiceType.DEPOSITO))
        self.assertEqual(ticket.issued_at, datetime(2026, 12, 12, 9, 0, tzinfo=timezone.utc))

    def test_numbers_are_global_and_sequential_across_services(self):
        services = ["deposito", "retiro", "gestion_cuenta", "retiro", "deposito", "retiro"]
        numbers = [self.queue.issue_ticket(f"c{i}", s).number for i, s in enumerate(services)]
        self.assertEqual(numbers, [1, 2, 3, 4, 5, 6])

    def test_invalid_service_is_rejected_clearly_and_consumes_no_number(self):
        for bad in ("hipoteca", "", None, 3, "DEPOSITOS"):
            with self.subTest(service=bad), self.assertRaises(InvalidServiceError) as error:
                self.queue.issue_ticket("Ana", bad)
            self.assertIn("deposito", str(error.exception))
        self.assertEqual(self.queue.issue_ticket("Ana", "retiro").number, 1)
        self.assertEqual(self.queue.stats()["total"], 1)

    def test_service_name_is_case_and_space_tolerant(self):
        self.assertIs(self.queue.issue_ticket("Ana", " Retiro ").service_type, ServiceType.RETIRO)

    def test_empty_client_name_is_rejected(self):
        with self.assertRaises(InvalidTicketError):
            self.queue.issue_ticket("   ", "deposito")


class CallOrderTests(unittest.TestCase):
    def setUp(self):
        self.queue = BranchQueue(clock=fake_clock())

    def test_fifo_within_each_service_and_services_are_independent(self):
        arrivals = [("a", "retiro"), ("b", "deposito"), ("c", "retiro"), ("d", "gestion_cuenta"), ("e", "deposito"), ("f", "retiro")]
        for name, service in arrivals:
            self.queue.issue_ticket(name, service)
        self.assertEqual([self.queue.call_next("retiro").client_name for _ in range(3)], ["a", "c", "f"])
        self.assertEqual([self.queue.call_next("deposito").client_name for _ in range(2)], ["b", "e"])
        self.assertEqual(self.queue.call_next("gestion_cuenta").client_name, "d")

    def test_deposit_agent_is_not_blocked_by_withdrawal_clients(self):
        for i in range(50):
            self.queue.issue_ticket(f"r{i}", "retiro")
        self.queue.issue_ticket("depositante", "deposito")
        self.assertEqual(self.queue.call_next("deposito").client_name, "depositante")
        self.assertEqual(self.queue.stats()["retiro"], 50)

    def test_peek_does_not_remove(self):
        self.queue.issue_ticket("Ana", "deposito")
        self.assertEqual(self.queue.peek_next("deposito").client_name, "Ana")
        self.assertEqual(self.queue.peek_next("deposito").number, 1)
        self.assertEqual(self.queue.stats()["deposito"], 1)

    def test_empty_service_queue_is_graceful_and_descriptive(self):
        self.queue.issue_ticket("Ana", "retiro")
        with self.assertRaises(EmptyServiceQueueError) as error:
            self.queue.call_next("deposito")
        self.assertIn("Depósitos", str(error.exception))
        with self.assertRaises(EmptyServiceQueueError):
            self.queue.peek_next("gestion_cuenta")
        self.assertEqual(self.queue.call_next("retiro").client_name, "Ana")

    def test_call_next_rejects_invalid_service(self):
        with self.assertRaises(InvalidServiceError):
            self.queue.call_next("hipoteca")


class ReportingTests(unittest.TestCase):
    def test_list_waiting_and_stats(self):
        queue = BranchQueue(clock=fake_clock())
        self.assertEqual(queue.stats(), {"deposito": 0, "retiro": 0, "gestion_cuenta": 0, "total": 0})
        for name, service in (("a", "retiro"), ("b", "deposito"), ("c", "retiro")):
            queue.issue_ticket(name, service)
        waiting = queue.list_waiting()
        self.assertEqual(list(waiting), ["deposito", "retiro", "gestion_cuenta"])
        self.assertEqual([t.client_name for t in waiting["retiro"]], ["a", "c"])
        self.assertEqual(waiting["gestion_cuenta"], [])
        waiting["retiro"].clear()  # snapshot: does not affect the queue
        self.assertEqual(queue.stats(), {"deposito": 1, "retiro": 2, "gestion_cuenta": 0, "total": 3})


class ConcurrencyTests(unittest.TestCase):
    def test_kiosks_and_agents_in_parallel_never_duplicate_numbers_or_clients(self):
        queue = BranchQueue()
        per_kiosk, kiosks = 300, 6
        issued, called, lock = [], [], threading.Lock()

        def kiosk(k):
            for i in range(per_kiosk):
                ticket = queue.issue_ticket(f"k{k}-{i}", list(ServiceType)[i % 3])
                with lock:
                    issued.append(ticket.number)

        def agent(service):
            misses = 0
            while misses < 200:
                try:
                    ticket = queue.call_next(service)
                except EmptyServiceQueueError:
                    misses += 1
                    continue
                with lock:
                    called.append(ticket.number)

        threads = [threading.Thread(target=kiosk, args=(k,)) for k in range(kiosks)]
        threads += [threading.Thread(target=agent, args=(s,)) for s in ServiceType for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        for service in ServiceType:  # drain what agents left
            while queue.stats()[service.value]:
                called.append(queue.call_next(service).number)
        total = per_kiosk * kiosks
        self.assertEqual(sorted(issued), list(range(1, total + 1)))
        self.assertEqual(sorted(called), list(range(1, total + 1)))


if __name__ == "__main__":
    unittest.main()

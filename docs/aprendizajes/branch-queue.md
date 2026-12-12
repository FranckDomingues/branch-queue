# Branch Queue — Gestor de Cola por Servicio
- **Qué pedía el reto:** tickets con número global secuencial y una cola por tipo de servicio, para que cada
  agente llame al siguiente de su servicio al instante; cinco operaciones, CLI y nota de diseño (eficiencia y
  concurrencia).
- **Qué se hizo y decisiones clave:**
  - `branch/queue.py`: `dict[ServiceType, deque]` + `_last_number`; numerar y encolar bajo el mismo lock.
  - `branch/models.py`: `ServiceType.parse` valida y da un mensaje claro con los valores válidos; `Ticket` inmutable.
  - Un servicio inválido se rechaza antes de incrementar el contador (no quedan huecos en la numeración).
  - `branch/cli.py`: `BranchCLI` con E/S inyectable; el servicio se elige con 1–3 o por nombre.
- **Conceptos clave:**
  - *Particionar una cola por clave:* `call_next` pasa de O(n), recorriendo una lista común, a O(1)
    (`test_deposit_agent_is_not_blocked_by_withdrawal_clients`).
  - *Contador global atómico:* sin lock, dos quioscos podrían leer el mismo `_last_number`; con lock, 1.800
    emisiones paralelas dan 1..1800 (`ConcurrencyTests`).
  - *Orden de mutación:* primero se retira el ticket de la cola compartida y después se atiende; nunca
    `peek_next` + `call_next`.
  - *Reloj inyectable:* `BranchQueue(clock=…)` hace deterministas los tests de `issued_at`.
- **Comandos que conviene recordar:** `python3 -m unittest discover -s tests -t . -v` ·
  `printf '1\nAna\nretiro\n5\n' | python3 branch_queue.py`
- **Errores que aparecieron y cómo se resolvieron:** el `git init -b` no existe en git 2.23 → `git init` +
  `git symbolic-ref HEAD refs/heads/main`; antes de cada `git add`, comprobar `git rev-parse --show-toplevel`
  (`$HOME` también es un repo git).
- **Dónde aplicarlo en el futuro:** colas por departamento en soporte, workers por tipo de job, enrutamiento de
  webhooks por tipo de evento.
- **Criterios oficiales y evidencia:**

| Criterio | Evidencia |
|---|---|
| Una cola interna por servicio | `BranchQueue._queues` (`dict[ServiceType, deque]`); `test_fifo_within_each_service_and_services_are_independent` |
| Números globales y secuenciales | `test_numbers_are_global_and_sequential_across_services`; concurrencia: 1..1800 sin huecos |
| FIFO por servicio | `test_fifo_within_each_service_and_services_are_independent`; sesión: Ana (#001) antes que Eva (#003) |
| Cinco operaciones | `IssueTicketTests`, `CallOrderTests`, `ReportingTests` |
| Cola vacía y servicio inválido | `test_empty_service_queue_is_graceful_and_descriptive`, `test_invalid_service_is_rejected_clearly_and_consumes_no_number` |
| Clases con responsabilidades claras | `models.py` / `queue.py` / `cli.py` |
| Nota: eficiencia por servicio | `DESIGN.md` § Una cola por tipo de servicio |
| Nota: `call_next` concurrente | `DESIGN.md` § Dos agentes… (retirar primero, bajo lock) |
| CLI robusta | `test_invalid_inputs_do_not_crash`, `test_end_of_input_exits_cleanly`; `docs/evidence/cli-session.txt` |

# branch-queue

Gestor de colas de una sucursal de **Banco Meridional** en terminal: cada cliente toma un ticket con
numeración **global y secuencial**, y cada agente llama al siguiente de **su** servicio (`deposito`, `retiro`,
`gestion_cuenta`) en orden de llegada, sin recorrer la sala entera. Solo biblioteca estándar de Python 3.10+.

## Uso

```bash
python3 branch_queue.py
```

Menú: 1 emitir ticket (nombre + servicio) · 2 llamar al siguiente de un servicio · 3 lista de espera por
servicio · 4 estadísticas · 5 salir. El servicio se elige con 1–3 o por nombre. Las entradas inválidas se
avisan sin romper el bucle; Ctrl+D o Ctrl+C salen limpiamente.

## Como librería

```python
from branch.queue import BranchQueue, EmptyServiceQueueError

q = BranchQueue()
q.issue_ticket("Ana", "retiro")         # Ticket #1
q.issue_ticket("Luis", "deposito")      # Ticket #2
q.peek_next("retiro").client_name       # 'Ana'
q.call_next("deposito").number          # 2
q.list_waiting()                        # {'deposito': [], 'retiro': [#1], 'gestion_cuenta': []}
q.stats()                               # {'deposito': 0, 'retiro': 1, 'gestion_cuenta': 0, 'total': 1}
q.issue_ticket("Eva", "hipoteca")       # InvalidServiceError con los servicios válidos
```

## Estructura

| Archivo | Responsabilidad |
|---|---|
| `branch/models.py` | `Ticket` (dataclass inmutable), `ServiceType` (con validación) y errores |
| `branch/queue.py` | `BranchQueue`: una `deque` por servicio + contador global, thread-safe |
| `branch/cli.py` | `BranchCLI`: menú en bucle, entrada y salida inyectables |
| `branch_queue.py` | Punto de entrada |
| `DESIGN.md` | Por qué una cola por servicio y el orden de mutación con agentes concurrentes |

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

16 tests: numeración global, FIFO por servicio, independencia entre servicios, las cinco operaciones, colas
vacías, servicio inválido, CLI con entradas inválidas y concurrencia (6 quioscos + 6 agentes). Evidencia en
`docs/evidence/`.

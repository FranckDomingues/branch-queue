# Notas de diseño — branch-queue

## Una cola por tipo de servicio (`dict[ServiceType, deque]`)

`BranchQueue` guarda `{"deposito": deque, "retiro": deque, "gestion_cuenta": deque}` y un contador global.

- **Por qué es más eficiente que una única cola compartida:** con una lista común, el agente de depósitos
  tendría que **recorrerla desde el principio** hasta encontrar el primer ticket de depósito, saltándose
  retiros y gestiones: O(n) por llamada. Además, retirar un elemento del medio de una lista desplaza el
  resto (otra vez O(n)). Con una `deque` por servicio, `call_next(servicio)` es un `popleft()` sobre su
  propia cola: **O(1)**, aunque haya 500 personas esperando para otros servicios. El test
  `test_deposit_agent_is_not_blocked_by_withdrawal_clients` reproduce el caso del enunciado.
- `issue_ticket` es un `append` (O(1)). El FIFO dentro de cada servicio lo garantiza la `deque`.
  `stats()` hace un `len()` por servicio.
- El número global sale de un contador (`_last_number`) que se incrementa **en la misma sección crítica**
  en la que se encola el ticket. Así ningún número se repite y el orden de cada cola coincide con la
  numeración. Un servicio inválido se rechaza **antes** de tocar el contador: no se pierden números.

## Dos agentes del mismo servicio llaman a `call_next` a la vez

Sin protección, ambos podrían leer el mismo `queue[0]` antes de que ninguno lo retire, y llamarían dos veces
al mismo cliente. O un `popleft` podría ejecutarse sobre una cola que el otro acaba de vaciar.

**Lo primero que debe ocurrir es retirar el ticket de la cola compartida.** Comprobación y retirada son
una sola operación atómica: `call_next` toma el lock, comprueba que la cola no está vacía, hace
`popleft()` y suelta el lock. Solo después, fuera del lock, el agente anuncia al cliente y lo atiende.
Quien gana el lock se lleva al cliente; el otro ve la cola ya actualizada y se lleva el siguiente o
recibe `EmptyServiceQueueError`. Nunca se usa `peek_next()` + `call_next()` para decidir a quién llamar:
`peek_next` es informativo.

El mismo lock protege el contador global: dos quioscos que emiten a la vez obtienen números distintos y
consecutivos. `ConcurrencyTests` lo comprueba con 6 quioscos y 6 agentes en paralelo: 1.800 tickets
numerados del 1 al 1.800 sin huecos ni repeticiones, y cada uno llamado exactamente una vez.

En producción (varios quioscos en procesos distintos) el lock en memoria no bastaría. La retirada atómica
iría al almacén compartido: `UPDATE … WHERE id = (SELECT … FOR UPDATE SKIP LOCKED) RETURNING`, un
`LPOP` en Redis o una secuencia de base de datos para los números.

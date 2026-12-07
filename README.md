# Dashboard Financiero

Aplicación de consulta y registro de movimientos financieros por empresa. El sistema expone una API GraphQL construida con FastAPI y Strawberry, un dashboard web que consume esa API y un almacén de datos en memoria con reglas de negocio para el cálculo de series diarias, el aislamiento entre empresas y la idempotencia de movimientos.

El objetivo funcional es que cada sesión pueda consultar únicamente las cuentas activas de su propia empresa, obtener una serie diaria consistente (saldo inicial, ingresos, egresos, neto y saldo acumulado) y registrar movimientos sin duplicarlos cuando el cliente reintenta la misma operación.

## 1. Presentación

- **Nombre:** Dashboard Financiero.
- **Propósito:** auditoría y consulta del cierre financiero diario por cuenta y empresa.
- **Stack:** Python, FastAPI, Strawberry GraphQL, JavaScript (sin framework), HTML/CSS, almacenamiento en memoria.
- **Pruebas:** pytest con cliente de pruebas de FastAPI.
- **Persistencia:** en memoria. Los datos se reinician al reiniciar el proceso y, en pruebas, antes de cada caso.

### Estructura del repositorio

```text
proyecto-base/
├── app/
│   ├── main.py        # Aplicación FastAPI y router GraphQL
│   ├── schema.py      # Tipos, queries y mutaciones GraphQL
│   ├── services.py    # Reglas de negocio y validaciones
│   ├── store.py       # Almacén en memoria, sesiones y semillas
│   ├── auth.py        # Autenticación y autorización
│   ├── errors.py      # Errores de dominio
│   └── models.py      # Modelos de datos
├── dashboard/
│   ├── index.html     # Interfaz del dashboard
│   ├── app.js         # Cliente GraphQL y renderizado
│   └── styles.css     # Estilos
├── tests/
│   ├── conftest.py        # Fixtures y helper GraphQL
│   ├── test_visible.py    # Pruebas base del examen
│   └── test_student.py    # Pruebas propias
├── operaciones.graphql   # Ejemplos de consultas y mutaciones
├── INSTRUCCIONES_EXAMEN.md
├── pytest.ini
└── requirements.txt
```

## 2. Arquitectura

### 2.1 Componentes y responsabilidades

| Componente | Responsabilidad |
| --- | --- |
| `app/main.py` | Crea la aplicación FastAPI, monta el router GraphQL en `/graphql`, sirve el dashboard en `/` y los archivos estáticos en `/static`, y expone `GET /health`. |
| `app/schema.py` | Define los tipos GraphQL (`viewer`, `accounts`, `accountFinancialSeries`, `createTransaction`), convierte modelos a tipos de salida y traduce errores de dominio a errores GraphQL. |
| `app/services.py` | Implementa las reglas de negocio: validación de acceso a cuentas, cálculo de la serie financiera y creación de movimientos con validación de importes y llave de idempotencia. |
| `app/store.py` | Mantiene cuentas, transacciones, sesiones y el índice de idempotencia en memoria. Serializa escrituras con un `RLock`. |
| `app/auth.py` | Extrae y valida el token `Bearer` de la petición y comprueba permisos de la sesión. |
| `app/errors.py` | Define `AuthenticationError`, `PermissionError` y `ValidationError`. |
| `app/models.py` | Define los modelos inmutables (`Session`, `Account`, `Transaction`, `FinancialPoint`, `FinancialSeries`). |
| `dashboard/app.js` | Ejecuta consultas y mutaciones GraphQL, renderiza métricas, tabla y gráfica, y gestiona la concurrencia de solicitudes. |
| `tests/` | Verifica autenticación, aislamiento por empresa, cálculos financieros, idempotencia y las pruebas propias del proyecto. |

### 2.2 Flujo de una consulta

```text
Navegador (dashboard/app.js)
        │  POST /graphql  (Authorization: Bearer <token>)
        ▼
FastAPI (app/main.py)
        │  contexto: request + store
        ▼
GraphQL (app/schema.py)
        │  resuelve la operación
        ▼
Servicios (app/services.py)
        │  permisos + reglas de negocio
        ▼
Store (app/store.py)
        │  datos en memoria
        ▼
Respuesta GraphQL → renderizado en el dashboard
```

- **Consulta de cuentas:** devuelve únicamente las cuentas activas de la empresa de la sesión.
- **Consulta de serie:** calcula la serie diaria con `Decimal` y la devuelve serializada con dos decimales.
- **Mutación de movimiento:** valida permisos y datos, y delega la inserción idempotente al `Store`.

### 2.3 Autenticación, autorización y aislamiento

1. `session_from_request()` lee el encabezado `Authorization`, exige el esquema `Bearer` y busca el token en el almacén. Si falta o no existe, responde `No autorizado`.
2. `require_permission()` comprueba que la sesión tenga el permiso solicitado. Si no lo tiene, responde `Permiso insuficiente`.
3. `get_account_for_session()` exige `accounts.read` y valida que la cuenta:
   - exista;
   - pertenezca a la empresa de la sesión;
   - esté activa.
4. Los tres casos de cuenta inválida (inexistente, de otra empresa o inactiva) comparten la misma respuesta: `Cuenta no disponible`, sin revelar nombre, saldo, empresa ni identificador.
5. La misma validación protege consultas y mutaciones, porque ambas pasan por los servicios.

La empresa nunca se recibe como parámetro libre: siempre se deriva de la sesión autenticada.

Los errores de dominio (`AuthenticationError`, `PermissionError` y `ValidationError`) conservan su mensaje en la respuesta GraphQL. Cualquier error no previsto se sustituye por `No fue posible completar la operación`.

## 3. Requisitos e instalación

### Requisitos previos

- Python 3.10 o superior.
- Git.
- El proyecto se verificó con Python 3.14.3.

### Clonar e instalar

```bash
git clone <URL-del-repositorio>
cd proyecto-base
python3 -m venv .venv
```

Activación del entorno virtual:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows (PowerShell o CMD)
.venv\Scripts\activate
```

Instalación de dependencias:

```bash
python -m pip install -r requirements.txt
```

Contenido de `requirements.txt`:

```text
fastapi>=0.115,<1
strawberry-graphql[fastapi]>=0.275,<1
uvicorn[standard]>=0.30,<1
pytest>=8,<10
httpx>=0.27,<1
```

### Ejecución

```bash
uvicorn app.main:app --reload
```

| Recurso | URL |
| --- | --- |
| Dashboard | `http://127.0.0.1:8000` |
| GraphiQL / endpoint GraphQL | `http://127.0.0.1:8000/graphql` |
| Health check | `http://127.0.0.1:8000/health` → `{"status": "ok"}` |
| Archivos estáticos | `http://127.0.0.1:8000/static` |

Si el puerto 8000 está ocupado:

```bash
uvicorn app.main:app --reload --port 8001
```

En ese caso, usa `http://127.0.0.1:8001` y `http://127.0.0.1:8001/graphql`.

### Variables de entorno

La ejecución básica **no requiere variables de entorno**. Los tokens, las cuentas y los movimientos se definen en `app/store.py`. No hay archivo `.env` ni configuración externa obligatoria.

### Datos en memoria

El almacén vive en el proceso del servidor. Los movimientos creados desde el dashboard se conservan hasta reiniciar el servidor. Las pruebas reinician el almacén antes de cada caso mediante el fixture `reset_store` de `tests/conftest.py`.

## 4. Usuarios y permisos de demostración

Las sesiones están definidas en `app/store.py`. Son tokens de demostración incluidos en el proyecto; no son credenciales reales.

| Token | Usuario | Empresa | Permisos |
| --- | --- | --- | --- |
| `admin-empresa-a` | Ana Administradora | `company-a` | `accounts.read`, `transactions.read`, `transactions.write` |
| `consulta-empresa-a` | Carlos Consulta | `company-a` | `accounts.read`, `transactions.read` |
| `admin-empresa-b` | Beatriz Administradora | `company-b` | `accounts.read`, `transactions.read`, `transactions.write` |
| `sin-lectura-empresa-a` | Samuel Sin Permiso | `company-a` | Ninguno |

Alcance real:

- `admin-empresa-a` administra las cuentas de `company-a`; **no** puede consultar ni modificar cuentas de `company-b`.
- `consulta-empresa-a` solo lee cuentas de `company-a`; cualquier mutación responde `Permiso insuficiente`.
- `admin-empresa-b` administra únicamente las cuentas de `company-b`.
- `sin-lectura-empresa-a` es un token válido, pero sin permisos financieros: responde `Permiso insuficiente`.
- Un token ausente o desconocido responde `No autorizado`.

### Autenticación en GraphiQL

En el panel **Headers** de GraphiQL:

```json
{ "Authorization": "Bearer admin-empresa-a" }
```

Ejemplo de consulta:

```graphql
query {
  viewer { name companyId permissions }
  accounts { id name currency }
}
```

Ejemplo de serie financiera:

```graphql
query {
  accountFinancialSeries(
    accountId: "account-a-bank"
    fromDate: "2026-11-01"
    toDate: "2026-11-07"
  ) {
    openingBalance
    closingBalance
    points { date totalIncome totalExpense net balance }
  }
}
```

Ejemplo de mutación:

```graphql
mutation {
  createTransaction(input: {
    accountId: "account-a-bank"
    transactionDate: "2026-11-07"
    transactionType: "INCOME"
    amount: "25.00"
    idempotencyKey: "exam-key-001"
  }) {
    id
    accountId
    transactionDate
    transactionType
    amount
    idempotencyKey
  }
}
```

Los mismos ejemplos están en `operaciones.graphql`.

## 5. Diagnóstico y decisiones técnicas

### 5.1 Seguridad y aislamiento empresarial

- **Problema:** una sesión podía consultar cuentas de otra empresa y cuentas inactivas.
- **Causa:** la búsqueda de cuenta no comprobaba empresa ni estado, y algunas rutas no exigían el permiso de lectura.
- **Solución:** `get_account_for_session()` exige `accounts.read` y valida existencia, empresa y estado. Cualquier fallo lanza `ValidationError("Cuenta no disponible")`.
- **Decisión técnica:** usar un único mensaje genérico para los tres casos evita filtrar información de la cuenta ajena. La empresa se toma siempre de la sesión, no de la petición.
- **Evidencia:** las pruebas de cuenta ajena e inactiva pasan; `sin-lectura-empresa-a` recibe `Permiso insuficiente`; un token inválido recibe `No autorizado`.

### 5.2 Serie financiera

- **Problema:** la serie podía omitir días, excluir movimientos anteriores al periodo o incluir movimientos inactivos.
- **Causa:** la lógica de cálculo no cubría correctamente los límites del periodo ni el estado de los movimientos.
- **Solución implementada en `build_financial_series()`:**
  - `openingBalance = saldo base + net de movimientos activos anteriores a fromDate`.
  - Los movimientos con `is_active = false` no participan.
  - Se emite exactamente un punto por cada día desde `fromDate` hasta `toDate`, ambos incluidos.
  - Un día sin movimientos tiene `totalIncome = 0.00`, `totalExpense = 0.00` y `net = 0.00`.
  - `net = totalIncome - totalExpense`.
  - El saldo acumulado parte del saldo inicial y suma el `net` de cada día.
  - El último punto coincide con `closingBalance`.
- **Decisión técnica:** todos los importes se calculan con `Decimal`; no se convierten a `float`. GraphQL los serializa como texto con dos decimales.
- **Evidencia:** las pruebas de invariantes, periodo parcial, Caja con saldo negativo y Ahorro sin movimientos pasan.

### 5.3 Idempotencia de movimientos

- **Problema:** repetir una operación con la misma llave creaba dos filas y devolvía identificadores distintos.
- **Causa:** no existía un registro de llaves procesadas.
- **Solución implementada en `app/store.py`:**
  - Índice `_idempotency_index: dict[company_id, dict[idempotency_key, Transaction]]`.
  - Antes de insertar, se busca la llave dentro de la empresa de la cuenta.
  - Si existe y coinciden cuenta, fecha, tipo e importe normalizado, se devuelve la transacción original con su mismo identificador.
  - Si existe pero algún dato difiere, se lanza `ValidationError` con el mensaje `La llave de idempotencia ya fue usada con otros datos`, que contiene la frase `otros datos`.
  - Si no existe, se crea la transacción y se registra en el índice.
  - La comprobación y la inserción están dentro del mismo bloque `with self._lock` (`RLock`), por lo que dos solicitudes concurrentes no pueden insertar dos filas para la misma llave.
  - `reset()` reconstruye el índice a partir de las transacciones semilla. Las semillas actuales no traen llave, por lo que el índice inicia vacío.
- **Decisión técnica:** la llave es única **por empresa**, no global. Esto respeta el aislamiento empresarial y evita que dos empresas colisionen por usar la misma llave. El examen no cruza empresas, y este alcance mantiene la coherencia del modelo multiempresa.
- **Evidencia:** repetir la misma llave devuelve el mismo identificador y deja una sola fila; reutilizarla con otro importe se rechaza; empresas distintas pueden usar la misma llave de forma independiente; una prueba concurrente con 25 hilos generó una sola fila.

### 5.4 Concurrencia asíncrona en el dashboard

- **Problema:** una respuesta lenta podía llegar después de una respuesta más reciente y sobrescribirla.
- **Causa:** `loadSeries()` lanzaba solicitudes independientes y `renderSeries()` se ejecutaba siempre al terminar cualquiera; además, el `catch` limpiaba el dashboard ante cualquier error.
- **Solución implementada en `dashboard/app.js`:**
  - `graphql()` acepta un `signal` opcional y lo transmite a `fetch()`.
  - Una variable `currentController` conserva el controlador vigente.
  - Cada ejecución de `loadSeries()` aborta el controlador anterior y crea uno nuevo.
  - Cada ejecución guarda una referencia local `controller` y define `isCurrent()` como `currentController === controller && !controller.signal.aborted`.
  - Antes de renderizar o actualizar el estado de éxito se comprueba `isCurrent()`.
  - En `catch`, una solicitud antigua o cancelada no modifica la interfaz; `AbortError` se ignora sin mostrar error ni ejecutar `clearDashboard()`.
  - Los errores reales de la solicitud vigente conservan el comportamiento anterior.
- **Decisión técnica:** la comprobación de identidad del controlador local evita el error de consultar `currentController.signal.aborted` después del `await`, cuando `currentController` ya podría apuntar a otra solicitud.
- **Parámetro de retardo:** `delayMs` se conserva como herramienta de reproducción; su valor por defecto es `0` y el servidor lo limita a un máximo de `2000` ms.
- **Evidencia:** `node --check dashboard/app.js` valida la sintaxis; una simulación con Node del archivo real, usando `document` y `fetch` sustituidos, mantuvo el periodo más reciente y no mostró error de cancelación. La validación en navegador real está pendiente (ver sección 9).

### 5.5 Pruebas propias

`tests/test_student.py` contiene tres pruebas que reemplazan los casos omitidos originales:

1. **`test_student_financial_invariant`** — crea un ingreso y verifica saldo inicial, ingreso diario, neto, saldo final y representación decimal en un periodo de un día.
2. **`test_student_security_case`** — distingue `No autorizado`, `Permiso insuficiente` y `Cuenta no disponible`, y comprueba que no se filtran datos de la cuenta ajena.
3. **`test_student_idempotency_case`** — verifica mismo identificador y una sola fila al reintentar, y rechazo con `otros datos` al reutilizar la llave con otro importe.

Cada prueba usa llaves y datos propios, y el fixture `reset_store` garantiza un estado limpio e independiente del orden de ejecución.

## 6. Resultados financieros

Datos semilla relevantes de Banco: saldo base `1000.00`; movimiento activo del `2026-10-31` por `200.00`; ingreso del `2026-11-01` por `300.00`; egreso del `2026-11-02` por `100.00`; ingreso del `2026-11-04` por `50.00`; movimiento inactivo del `2026-11-03` por `9999.00` (excluido).

### Banco — 1 al 7 de noviembre de 2026

- Saldo inicial: **1200.00** (`1000.00` base + `200.00` del movimiento activo anterior).
- Saldo final: **1450.00**.
- Puntos: **7** (uno por día, ambos extremos incluidos).
- Movimiento inactivo: excluido de todos los cálculos.

| Fecha | Ingresos | Egresos | Net | Saldo |
| --- | ---: | ---: | ---: | ---: |
| 2026-11-01 | 300.00 | 0.00 | 300.00 | 1,500.00 |
| 2026-11-02 | 0.00 | 100.00 | -100.00 | 1,400.00 |
| 2026-11-03 | 0.00 | 0.00 | 0.00 | 1,400.00 |
| 2026-11-04 | 50.00 | 0.00 | 50.00 | 1,450.00 |
| 2026-11-05 | 0.00 | 0.00 | 0.00 | 1,450.00 |
| 2026-11-06 | 0.00 | 0.00 | 0.00 | 1,450.00 |
| 2026-11-07 | 0.00 | 0.00 | 0.00 | 1,450.00 |

El día `2026-11-03` no tiene movimientos: sus totales son `0.00` y el saldo se conserva en `1,400.00`. El `2026-11-05`, `2026-11-06` y `2026-11-07` tampoco tienen movimientos y mantienen `1,450.00`.

Si el periodo comienza el 4 de noviembre, el saldo inicial es `1400.00` porque los movimientos activos anteriores ya forman parte de él.

### Caja — 1 al 7 de noviembre de 2026

- Saldo inicial: **100.00** (saldo base).
- Saldo final: **-50.00**.
- Puntos: **7**.
- El `2026-11-01` no tiene movimientos y conserva `100.00`. El `2026-11-02` registra un egreso de `150.00` (`net = -150.00`), lo que lleva el saldo a `-50.00`; desde ese día el saldo permanece en `-50.00`.
- La cuenta admite saldo negativo.

### Ahorro — 1 al 7 de noviembre de 2026

- Saldo inicial: **0.00**.
- Saldo final: **0.00**.
- Puntos: **7**, todos con `net = 0.00` y `balance = 0.00` porque no tiene movimientos.

### Otras cuentas

- `account-a-closed` es una cuenta inactiva de `company-a`: no aparece en el listado y responde `Cuenta no disponible`.
- `account-b-private` pertenece a `company-b`: su sesión ve saldo inicial `5000.00` y final `7500.00` en el periodo 1–7 de noviembre.

### Identificadores al repetir una llave

En un almacén recién iniciado, el primer movimiento creado recibe el identificador `tx-100` (el contador interno parte de 100). Si se repite la misma mutación con la misma llave y los mismos datos:

- la primera respuesta devuelve `tx-100`;
- la segunda respuesta devuelve `tx-100`;
- el almacén contiene una sola fila con esa llave.

Si la misma llave se reutiliza con un importe distinto, la operación se rechaza con un mensaje que contiene `otros datos` y no se agrega una nueva fila. Una llave distinta crea un movimiento nuevo, aunque los demás datos coincidan.

## 7. Ejecución de pruebas

```bash
pytest tests/test_visible.py -q
pytest tests/test_student.py -q
pytest -q
```

Resultados actuales:

| Comando | Resultado |
| --- | --- |
| `pytest tests/test_visible.py -q` | 12 passed |
| `pytest tests/test_student.py -q` | 3 passed |
| `pytest -q` | 15 passed, 0 skipped, 0 failed, 1 warning |

El único aviso es `StarletteDeprecationWarning` por el uso de `httpx` con `starlette.testclient`. No es una falla y no afecta el resultado de las pruebas.

`pytest.ini` configura `testpaths = tests` y `addopts = -q`, por lo que `pytest` ejecuta toda la suite sin necesidad de argumentos adicionales.

Cobertura funcional de la suite:

- autenticación y permisos;
- aislamiento entre empresas y cuentas inactivas;
- cálculo de series con días vacíos, periodos parciales y saldos negativos;
- idempotencia de movimientos;
- tres pruebas propias de finanzas, seguridad e idempotencia.

## 8. Decisión arquitectónica: notificaciones de saldo negativo

Esta sección describe una **propuesta de diseño**. La funcionalidad **no está implementada** en el código actual.

### Alternativas

| Estrategia | Ventajas | Limitaciones |
| --- | --- | --- |
| **Polling** | Simple, compatible con HTTP/GraphQL, sin infraestructura adicional, fácil de cancelar. | Latencia según el intervalo; tráfico periódico aunque no haya cambios. |
| **SSE** | El servidor empuja eventos por HTTP, reconexión automática del navegador. | Conexión persistente por cliente; requiere endpoint dedicado y gestión de reconexión. |
| **WebSocket** | Canal bidireccional y baja latencia. | Mayor complejidad de conexión, estado y escalado; sobredimensionado para este alcance. |
| **Cola + pub/sub** | Desacopla productores y consumidores; escala a varios servicios. | Requiere infraestructura externa (por ejemplo, un broker) y mayor complejidad operativa. |

### Recomendación

Para el alcance actual, **polling periódico desde el dashboard** es la opción más proporcionada:

- reutiliza la misma consulta GraphQL y el mismo transporte HTTP ya existentes;
- no añade dependencias ni infraestructura;
- el `AbortController` ya implementado evita que respuestas antiguas sobrescriban el estado;
- la complejidad operativa es mínima.

### Flujo propuesto

```text
Movimiento creado
        │
        ▼
Store actualiza la transacción en memoria
        │
        ▼
Dashboard consulta la serie cada N segundos (intervalo configurable)
        │
        ▼
Servicios calculan la serie con Decimal
        │
        ▼
Dashboard detecta saldo negativo
        │
        ▼
Presenta una alerta al usuario
```

Detalles del diseño:

- **Consulta periódica:** el dashboard puede ejecutar la consulta de la serie con un intervalo configurable; el valor concreto se definiría según la tolerancia a la latencia del negocio.
- **Navegador desconectado:** al cerrar o suspender la pestaña, el ciclo deja de ejecutarse. Al volver a conectarse, la siguiente consulta recupera el estado actual; no se pierden eventos porque la serie siempre refleja el estado consolidado.
- **Alertas repetidas:** se evita repetir la alerta con una clave lógica de evento, por ejemplo `cuenta + transición de saldo normal a negativo`. La alerta se emite solo cuando se cruza el umbral, no en cada consulta mientras el saldo siga negativo.
- **Comunicación interna y transporte:** internamente, el cambio ocurre en el `Store` y las reglas se aplican en los servicios; hacia el navegador, el transporte es HTTP/GraphQL. Son dos capas distintas y no deben confundirse.
- **Evolución:** si el sistema necesitara notificar a muchos clientes o desacoplar el cálculo en segundo plano, el polling podría sustituirse por una cola/pub-sub que publique eventos de cambio de saldo y un consumidor que los entregue por SSE o WebSocket al navegador.

## 9. Validación de TODO 4

Evidencias disponibles:

- Implementación de `AbortController` en `dashboard/app.js`, con controlador local por solicitud, comprobación de identidad y manejo silencioso de `AbortError`.
- `node --check dashboard/app.js` finaliza con código 0 (sintaxis válida).
- Simulación con Node del archivo real `dashboard/app.js`, sustituyendo `document` y `fetch`: se reprodujo el escenario de dos solicitudes (1–7 de noviembre con 1200 ms y, antes de que respondiera, 4–7 con 0 ms). La interfaz conservó el periodo 4–7, no mostró error de cancelación y no borró el resultado nuevo. El arnés de simulación era temporal y no forma parte del repositorio.
- **Validación manual en navegador real: pendiente.** No se realizó en este entorno por no contar con un navegador conectado.

Procedimiento para completarla:

1. Iniciar el servidor y abrir el dashboard.
2. Seleccionar la sesión `admin-empresa-a` (Ana).
3. Elegir el periodo `2026-11-01` a `2026-11-07`.
4. Configurar el retraso de prueba en `1.2 segundos` (1200 ms).
5. Pulsar **Actualizar**.
6. Antes de que responda la primera solicitud, cambiar el periodo a `2026-11-04` a `2026-11-07`.
7. Configurar el retraso en **Sin retraso** (0 ms).
8. Pulsar **Actualizar** antes de recibir la primera respuesta.
9. Confirmar que la interfaz permanece en el periodo `2026-11-04` — `2026-11-07` cuando llega la respuesta lenta, que no reaparece el periodo anterior y que no se muestra un error por cancelación.

## 10. Uso responsable de IA

El desarrollo puede apoyarse en herramientas de asistencia automatizada para explorar el código, contrastar hipótesis y redactar borradores. La responsabilidad técnica del resultado recae en quien desarrolla: cada cambio debe revisarse contra el código real, cada regla de negocio debe comprobarse con pruebas y cada afirmación del README debe corresponder a un comportamiento verificable del sistema.

En particular, se verificó que las correcciones respetaran las invariantes del examen: aislamiento por empresa, cálculo con `Decimal`, idempotencia por llave, protección contra respuestas fuera de orden y ejecución completa de la suite de pruebas. Las afirmaciones sobre validación en navegador se limitan a lo efectivamente ejecutado y se indica expresamente lo que queda pendiente.

## 11. Limitaciones conocidas

- La validación manual de TODO 4 en un navegador real está pendiente.
- El almacenamiento es en memoria: los datos no persisten entre reinicios del servidor.
- La idempotencia es única por empresa y se reinicia con el almacén; no está diseñada para persistencia distribuida.
- Las notificaciones de saldo negativo son una propuesta arquitectónica y no están implementadas.
- El dashboard usa `AbortController`, disponible en navegadores modernos.
- La suite actual no incluye pruebas automatizadas de la interfaz; TODO 4 se valida con revisión de código, comprobación de sintaxis, simulación en Node y la validación manual descrita.

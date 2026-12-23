# Network Device Controller and Monitoring

The Network Device Controller registers network devices by their reachable
management IP, discovers each device's identity over gRPC, and manages its
configuration and health status. A React dashboard communicates with the
Controller's FastAPI REST API. The Controller communicates directly with each
Device's gRPC server; Devices do not communicate with the frontend.

## Architecture

```mermaid
flowchart LR
    Browser["Browser"]
    Frontend["React frontend<br/>Nginx :80"]
    Controller["FastAPI Controller<br/>REST :8000"]
    Device1["Device 001<br/>gRPC :8080"]
    Device2["Device 002<br/>gRPC :8080"]
    Device3["Device 003<br/>gRPC :8080"]
    Device4["Device 004<br/>gRPC :8080"]
    Device5["Device 005<br/>gRPC :8080"]
    ControllerDB[("Controller SQLite")]
    DB1[("Device 001 SQLite")]
    DB2[("Device 002 SQLite")]
    DB3[("Device 003 SQLite")]
    DB4[("Device 004 SQLite")]
    DB5[("Device 005 SQLite")]

    Browser -->|"HTTP :5173"| Frontend
    Frontend -->|"/api and /healthz proxy"| Controller
    Controller -->|"gRPC :8080"| Device1
    Controller -->|"gRPC :8080"| Device2
    Controller -->|"gRPC :8080"| Device3
    Controller -->|"gRPC :8080"| Device4
    Controller -->|"gRPC :8080"| Device5
    Controller --- ControllerDB
    Device1 --- DB1
    Device2 --- DB2
    Device3 --- DB3
    Device4 --- DB4
    Device5 --- DB5
```

The frontend provides the dashboard, device list, details, configuration
comparison, and monitoring views. Nginx serves the compiled React application
and proxies browser API requests to the `controller` Compose service.

The Controller provides REST endpoints, stores registered devices and desired
configuration, and uses the generated Protocol Buffer gRPC client to discover,
configure, and monitor Devices. Each Device runs an independent gRPC server
and stores its applied configuration in its own SQLite database.

Docker Compose builds and runs seven application services on a shared bridge
network and mounts persistent volumes for all five databases.

## Project Demonstration

### Application Demo

Watch the complete demonstration of the Network Device Controller,
including device onboarding, configuration, gRPC communication,
monitoring, and Docker deployment.

<a href="https://youtu.be/zSzyGDwp9vY" target="_blank" rel="noopener noreferrer">
  <img src="https://i.ytimg.com/vi/zSzyGDwp9vY/maxresdefault.jpg" alt="Watch the Project Demo on YouTube" />
</a>

**<a href="https://youtu.be/zSzyGDwp9vY" target="_blank" rel="noopener noreferrer">Watch the Project Demo on YouTube</a>**

The local demo video file is available in the [`media/`](./media/) folder.

## Technology Stack

- Python (the Docker images use Python 3.11), FastAPI, Uvicorn, and Pydantic
- React and JavaScript
- Vite, Axios, React Router DOM, Recharts, and Lucide React
- SQLite
- gRPC and Protocol Buffers
- Docker and Docker Compose
- Nginx for production frontend serving and API proxying

## Project Structure

```text
.
├── controller/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── exception_handlers.py
│   │   ├── database/
│   │   │   ├── database.py
│   │   │   ├── device_repository.py
│   │   │   └── init_db.py
│   │   ├── grpc_client/
│   │   │   ├── device_client.py
│   │   │   ├── device_pb2.py
│   │   │   └── device_pb2_grpc.py
│   │   ├── models/device.py
│   │   ├── routes/devices.py
│   │   └── services/device_service.py
│   ├── test_grpc_client.py
│   └── tests/test_device_onboarding.py
├── device/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── database/
│   │   │   ├── database.py
│   │   │   ├── device_repository.py
│   │   │   └── init_db.py
│   │   ├── models/
│   │   │   └── __init__.py
│   │   └── grpc_server/
│   │       ├── device_pb2.py
│   │       ├── device_pb2_grpc.py
│   │       ├── device_service.py
│   │       └── server.py
│   ├── test_client.py
│   └── tests/test_apply_configuration.py
├── frontend/
│   ├── .dockerignore
│   ├── .env.example
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js
│   └── src/
│       ├── api/
│       ├── components/
│       ├── pages/
│       ├── styles/
│       ├── utils/
│       ├── App.jsx
│       └── main.jsx
├── proto/
│   └── device.proto
├── docker-compose.yml
└── README.md
```

The Controller's `database/`, `models/`, `routes/`, `services/`, and
`grpc_client/` directories separate persistence, request models, REST routes,
business logic, and gRPC communication. Device `database/` and `grpc_server/`
directories provide its independent persistence and RPC server. Frontend
`api/`, `components/`, and `pages/` separate backend access, reusable UI, and
route views. The Python protobuf modules are checked into the two application
source trees; `proto/device.proto` is the shared protocol definition.

## Features

- Register a Device using only its management IP.
- Discover and validate the immutable Device ID through `GetDeviceInfo`.
- Detect duplicate Device IDs and management IPs during registration.
- Configure Device Name, MAC Address, SSID, VLAN ID, Location, and Device Type
  after discovery.
- Compare Controller desired configuration with Device-reported actual
  configuration.
- Track desired and applied configuration versions and synchronization status.
- Monitor Device health through periodic gRPC Echo requests; display online,
  offline, and unknown states, consecutive failures, and Last Seen.
- View device details, configure devices, and search the device and monitoring
  tables.
- View summary metrics and device health/configuration charts on the dashboard.

The Controller checks registered Devices every 60 seconds using a five-second
gRPC timeout. It marks a Device offline after two consecutive failures and
online after a successful Echo response with a matching Device ID.

## REST API

All device-management routes are served under `/api`.

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Controller welcome response. |
| `GET` | `/healthz` | Controller health status. |
| `GET` | `/api/summary` | Device health counts: total, online, offline, and unknown. |
| `GET` | `/api/devices` | Return the registered Device list and count. |
| `POST` | `/api/devices` | Discover and register a Device. The JSON body contains `management_ip`. |
| `GET` | `/api/devices/{device_id}` | Get a Device record by its integer Controller database row ID. |
| `PUT` | `/api/devices/{device_id}` | Update Controller-side Device configuration fields. Changed fields increment the desired version and mark it out of sync; use the `/config` endpoint for gRPC delivery. |
| `DELETE` | `/api/devices/{device_id}` | Delete a Device record by its integer Controller database row ID. |
| `GET` | `/api/devices/{device_id}/config` | Read the Controller's desired configuration and version/sync metadata. |
| `GET` | `/api/devices/{device_id}/config/actual` | Read the currently applied configuration from the Device over gRPC. |
| `PUT` | `/api/devices/{device_id}/config` | Save desired configuration and deliver it to the Device over gRPC. |

The `{device_id}` path parameter in these REST routes is the integer row `id`
assigned by the Controller, not the Device's discovered string `device_id`.
The onboarding request is:

```json
{
  "management_ip": "172.28.0.11"
}
```

The Controller calls `GetDeviceInfo` at the supplied IP and stores the returned
`device_id`; configuration properties remain unconfigured until the separate
configuration operation. Duplicate identity or IP returns HTTP 409, unreachable
devices return HTTP 502, and gRPC timeouts return HTTP 504. Failed discovery
does not create a record.

The configuration REST request includes the discovered `device_id` and the six
configuration properties. The Controller sends those properties and a
configuration version to the Device over gRPC; the target Device is selected
using its stored management IP. The endpoint returns configuration state and
a `delivery` result. A successful Controller save does not by itself mean
delivery succeeded; inspect `delivery.success` and the synchronization status.
If delivery fails, the desired configuration remains stored and the Device
remains out of sync. When a later health check succeeds, the Controller
automatically retries delivery for an out-of-sync Device.

Interactive API documentation is available at
[`http://localhost:8000/docs`](http://localhost:8000/docs).

## gRPC Communication

Each Device listens on gRPC port `8080`. The Controller connects to the
management IP supplied during onboarding and uses these Protocol Buffer RPCs,
defined in `proto/device.proto`:

| RPC | Responsibility |
|---|---|
| `GetDeviceInfo` | Return the Device's immutable `device_id` for discovery. |
| `ApplyConfiguration` | Validate, persist, and acknowledge a desired configuration and its version. |
| `GetConfiguration` | Return the configuration currently stored on the Device. |
| `Echo` | Return a health response containing the Device ID. |

The Controller initiates all these RPCs. The current gRPC client uses insecure
channels and a five-second RPC timeout.

## Databases and Persistence

The Controller SQLite database stores a `devices` table with a Controller row
ID, unique required `device_id` and `management_ip`, optional configuration
fields, health status, configuration versions, synchronization status,
consecutive failures, and `last_seen`. Configuration fields can remain unset
after onboarding. Database initialization safely migrates older schemas while
preserving existing rows and configuration data.

Each Device has its own `device_info` table keyed by `device_id`, with
configuration properties, an optional management IP column, the applied
`config_version`, and `last_config_update`. The Controller's management IP is
supplied at onboarding and stored by the Controller; it remains immutable
through the current REST update endpoints.

Database paths:

| Application | Local default | Docker path |
|---|---|---|
| Controller | `controller/controller.db` | `/data/controller.db` via `CONTROLLER_DATABASE_PATH` |
| Each Device | `device.db` in the Device working directory | `/data/device.db` via `DEVICE_DATABASE_PATH` |

Compose mounts separate named volumes: `controller-data`, `device-001-data`,
`device-002-data`, `device-003-data`, `device-004-data`, and
`device-005-data`. Normal `docker compose down` preserves these volumes.

## Docker Deployment

The Compose application contains seven services:

| Service | Container port | Host port | Compose network address |
|---|---:|---:|---|
| Frontend | Nginx `80` | `5173` | Dynamically assigned |
| Controller | REST `8000` | `8000` | `172.28.0.10` |
| `device-001` | gRPC `8080` | Not published | `172.28.0.11` |
| `device-002` | gRPC `8080` | Not published | `172.28.0.12` |
| `device-003` | gRPC `8080` | Not published | `172.28.0.13` |
| `device-004` | gRPC `8080` | Not published | `172.28.0.14` |
| `device-005` | gRPC `8080` | Not published | `172.28.0.15` |

All services attach to the `network-controller-net` bridge using subnet
`172.28.0.0/24`. The Controller reaches Devices at their internal IP and port
`8080`; Device ports are not published to the host.

The frontend uses a multi-stage `frontend/Dockerfile`: Node builds the app with
`npm ci` and `npm run build`, then Nginx serves `dist/`. `frontend/nginx.conf`
provides SPA fallback for React Router paths and proxies `/api/` and `/healthz`
to the Controller. The Controller image is built from `controller/Dockerfile`;
Device images are built from `device/Dockerfile`. Compose builds the images and
creates/starts the containers, network, and missing named volumes:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f
docker compose down
```

`docker compose down` removes the containers and network but preserves named
database volumes. Avoid `docker compose down -v` if the database data must be
kept.

## Accessing the Application

- Frontend: [`http://localhost:5173`](http://localhost:5173/)
- Controller Swagger UI: [`http://localhost:8000/docs`](http://localhost:8000/docs)
- Controller health endpoint: [`http://localhost:8000/healthz`](http://localhost:8000/healthz)

In Docker production mode the browser sends requests to the frontend's own
origin. Nginx proxies API and health requests inside the Docker network to the
Controller; the browser does not need to resolve the `controller` service name.

## Local Development

Use Python virtual environments separately for the Controller and Device. From
the repository root, install each application's declared requirements:

```bash
cd controller
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

In a second terminal, start one local Device. `DEVICE_ID` is required; the
Device server listens on port `8080`:

```bash
cd device
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
DEVICE_ID=device-local python -m app.main
```

When both applications run directly on the same host, register the Device using
`127.0.0.1` as its management IP. The Controller and Device use their local
database defaults unless their respective database-path environment variables
are set.

The frontend requires Node.js 18 or newer. For local Vite development, set
`VITE_API_BASE_URL=http://localhost:8000` in `frontend/.env` (or copy
`frontend/.env.example`), then run:

```bash
cd frontend
npm ci
npm run dev
```

The Vite development frontend calls FastAPI directly and uses the Controller's
existing CORS allowance for `localhost:5173` and `127.0.0.1:5173`. In Docker,
the production build uses a relative API base URL and Nginx proxy instead.

## Tests

Run the backend test suites from their respective application directories:

```bash
cd controller
python -m unittest discover -s tests -v

cd ../device
python -m unittest discover -s tests -v
```

Run the frontend tests and production build with:

```bash
cd frontend
npm ci
npm run test:run
npm run build
```

## Important Deployment Notes

- The Controller initiates gRPC communication; Devices do not initiate
  communication with the frontend.
- The user supplies each Device's management IP during onboarding. Initial
  configuration is entered and applied separately after identity discovery.
- Docker Compose is the local integration environment. Outside it, the
  Controller must be able to route to each Device's management IP and port
  `8080`.
- The current gRPC channel is insecure. Production deployments should provide
  appropriate network reachability, firewall rules, routing, and secure gRPC
  transport (such as TLS).

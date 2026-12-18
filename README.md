# Network Device Controller

A Dockerized network device controller and monitoring application.

## Technology Stack

- React
- FastAPI
- gRPC
- Protocol Buffers
- SQLite
- Docker and Docker Compose
- Git

## Architecture

- controller/: REST API and gRPC client
- frontend/: React dashboard
- device/: Simulated network device and gRPC server
- proto/: Shared Protocol Buffer definitions

## Running the Application

Coming soon.

## Device onboarding and configuration versions

Register a device by sending its reachable management IP. The Controller calls
the device's `GetDeviceInfo` RPC at port `8080`; identity fields are taken from
that response, while the registered management IP is the address in the
request.

```http
POST /api/devices
Content-Type: application/json

{"management_ip": "192.0.2.10"}
```

Successful registration returns the stored device record, including
`config_version: 0`, `applied_config_version: 0`, and
`config_sync_status: "out_of_sync"`. A duplicate device ID or management IP
returns HTTP 409. An unreachable device returns HTTP 502, and a gRPC timeout
returns HTTP 504. Failed communication does not create a Controller record.

Example response:

```json
{
  "message": "Device registered successfully",
  "id": 6,
  "device": {
    "id": 6,
    "device_id": "AP-001",
    "device_name": "Office AP",
    "management_ip": "192.0.2.10",
    "mac_address": "AA:BB:CC:DD:EE:FF",
    "ssid": null,
    "vlan_id": null,
    "location": null,
    "device_type": "AP",
    "status": "unknown",
    "config_version": 0,
    "applied_config_version": 0,
    "config_sync_status": "out_of_sync"
  }
}
```

Changes to desired configuration through the device or configuration PUT APIs
increment `config_version` and mark the record `out_of_sync`. The Controller
delivers the desired configuration using `ApplyConfiguration`. A matching
device acknowledgment updates `applied_config_version` and marks the record
`synced`; failed delivery retains the desired configuration and leaves it
`out_of_sync`. Automatic retries are not implemented.

`GET /api/devices/{device_id}/config` returns the Controller's desired
configuration. `GET /api/devices/{device_id}/config/actual` reads the
configuration currently applied on the Device through `GetConfiguration`.

The Controller starts Echo health monitoring with the FastAPI application.
It checks each registered Device every 60 seconds with a five-second RPC
timeout, marks a Device offline after two consecutive failures, and marks it
online again after a successful, identity-matched Echo response.

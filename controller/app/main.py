import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from app.routes import devices
from app.database.init_db import initialize_database
from app.exception_handlers import global_exception_handler
from app.services import device_service


@asynccontextmanager
async def lifespan(app):
    stop_event = asyncio.Event()
    monitor_task = asyncio.create_task(
        device_service.monitor_devices(stop_event)
    )
    app.state.device_monitor_task = monitor_task

    try:
        yield
    finally:
        stop_event.set()
        await monitor_task


app = FastAPI(
    title="Network Device Controller",
    description="Backend API for managing network devices",
    version="1.0.0",
    lifespan=lifespan
)

app.add_exception_handler(
    Exception,
    global_exception_handler
)

initialize_database()

app.include_router(devices.router, prefix="/api")

@app.get("/")
def default():
    return {"message" : "Welcome!!!"}

@app.get("/healthz")
def health_check():
    return {"status": "healthy"}
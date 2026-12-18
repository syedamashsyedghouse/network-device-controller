import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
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
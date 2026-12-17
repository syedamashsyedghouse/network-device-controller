from fastapi import FastAPI
from app.routes import devices
from app.database.init_db import initialize_database
from app.exception_handlers import global_exception_handler

app = FastAPI(
    title="Network Device Controller",
    description="Backend API for managing network devices",
    version="1.0.0"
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
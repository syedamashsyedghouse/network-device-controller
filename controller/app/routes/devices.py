from fastapi import APIRouter
from app.services import database_service

router = APIRouter()


@router.get("/devices")
def get_devices():
    return database_service.get_all_devices()


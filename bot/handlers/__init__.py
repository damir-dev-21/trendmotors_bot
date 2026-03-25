from aiogram import Router

from .start import router as start_router
from .registration import router as registration_router
from .handlers_1c import router as router_1c
from .act_sverki import router as act_sverki_router
from .report import router as report_router

def setup_routers() -> Router:
    root = Router()
    root.include_router(start_router)
    root.include_router(registration_router)
    root.include_router(router_1c)
    root.include_router(act_sverki_router)
    root.include_router(report_router)
    return root

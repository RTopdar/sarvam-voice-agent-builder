from fastapi import APIRouter

from vap.api.v1 import admin, auth, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.admin_router)

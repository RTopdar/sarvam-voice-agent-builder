"""Mounts every version 1 router under /api/v1."""

from fastapi import APIRouter

from vap.api.v1 import admin, auth, conversations, users, ws_conversations

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.admin_router)
api_router.include_router(ws_conversations.router)
api_router.include_router(conversations.router)

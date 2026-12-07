from fastapi import APIRouter, Depends

from vap.api.deps import require_superuser
from vap.api.v1 import (
    admin_agents,
    admin_apps,
    admin_conversations,
    admin_latency,
    admin_models,
    admin_prices,
    admin_prompt,
    admin_templates,
    admin_voices,
)

admin_router = APIRouter(prefix="/admin", dependencies=[Depends(require_superuser)])
admin_router.include_router(admin_templates.router)
admin_router.include_router(admin_apps.router)
admin_router.include_router(admin_agents.router)
admin_router.include_router(admin_prompt.router)
admin_router.include_router(admin_prices.router)
admin_router.include_router(admin_models.router)
admin_router.include_router(admin_latency.router)
admin_router.include_router(admin_voices.router)
admin_router.include_router(admin_conversations.router)

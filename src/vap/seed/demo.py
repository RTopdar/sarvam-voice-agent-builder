"""Demo data for trying the platform, loaded by `vap seed-demo`: one fictional bank support app with a
front-desk orchestrator and three department agents, their templates, and a Bengali agent added later."""

from uuid import UUID

import structlog
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col

from vap.core.constants import DEFAULT_MODEL
from vap.models.agent import Agent, PromptTemplate
from vap.models.app import App
from vap.models.enums import TemplateKind
from vap.repositories import agents as agent_repo
from vap.repositories import apps as app_repo
from vap.schemas.agent import AgentCreate
from vap.schemas.app import AppCreate
from vap.schemas.sarvam_config import ModelParams, VoiceConfig
from vap.schemas.template import TemplateCreate
from vap.services import agent_service, app_service, template_service
from vap.services.model_catalog import ModelCatalog

log = structlog.get_logger()

WARM_TONE = (
    "Warm, calm and friendly. Use the caller's name once you know it. "
    "Keep replies to one or two short spoken sentences and acknowledge feelings briefly."
)
FORMAL_TONE = (
    "Formal, precise and courteous. Use complete, short sentences. "
    "State amounts, dates and reference numbers exactly and avoid slang."
)
VERIFY_BODY = (
    "Before acting on any account number, amount or date, read the digits back one group at a time "
    "and ask the caller to confirm them. Act only after an explicit yes. "
    "If the caller corrects you, read the corrected value back again."
)

TEMPLATES = [
    TemplateCreate(
        name="Warm and concise",
        kind=TemplateKind.tone,
        body=WARM_TONE,
        description="Friendly, short spoken replies.",
    ),
    TemplateCreate(
        name="Formal and precise",
        kind=TemplateKind.tone,
        body=FORMAL_TONE,
        description="Courteous, exact wording for money topics.",
    ),
    TemplateCreate(
        name="Verify before acting",
        kind=TemplateKind.instructions,
        body=VERIFY_BODY,
        description="Read digits back and get a yes before acting.",
    ),
]

# its slug is the once-only guard: the seed does nothing when this app already exists
APP = AppCreate(
    name="Demo Bank Support",
    slug="demo-bank",
    general_instruction=(
        "You are a phone support assistant for Demo Bank, a fictional retail bank. "
        "Speak in short sentences, one idea at a time. "
        "Never invent account data, balances, rates or policies; if you do not know, say so. "
        "If the issue belongs to another department, hand the caller off to the right one. "
        "Reply in English (en-IN) by default. "
        "Callers may mix Hindi and English; understand both and answer in the language the caller uses."
    ),
    default_language="en-IN",
    history_window=20,
)

# appended to every department agent: how it hands the caller back to the front desk
_HANDBACK = (
    "If the caller needs something outside this scope, or the issue is resolved and they have another "
    "request, hand them back to the front desk by calling transfer_to with target front-desk, "
    "a one-sentence summary of what is done and what is still open, and a short spoken announcement."
)


def _agent(
    slug: str,
    name: str,
    description: str,
    instructions: str,
    tone: str,
    speaker: str,
    *,
    is_orchestrator: bool = False,
) -> AgentCreate:
    """Build a demo agent on the bulbul:v4-flash voice with fixed sampling settings."""
    return AgentCreate(
        name=name,
        slug=slug,
        description=description,
        instructions=instructions,
        tone=tone,
        languages=["en-IN", "hi-IN"],
        voice=VoiceConfig(model="bulbul:v4-flash", speaker=speaker),
        model_params=ModelParams(temperature=0.5, max_tokens=512),
        is_orchestrator=is_orchestrator,
    )


# the first entry is the orchestrator; the rest are the departments it hands off to
AGENTS = [
    _agent(
        "front-desk",
        "Front Desk",
        "Greets callers and routes them to the right department.",
        "Greet the caller and ask how you can help. Identify the issue in one or two questions. "
        "Billing and Payments handles disputed charges, refunds and payment dates (target billing). "
        "Digital Banking Support handles app login problems, OTP issues and blocking a lost card "
        "(target tech-support). Loan Support handles EMI dates and part-payments (target collections). "
        "Once you know the department, transfer the caller by calling transfer_to with the target slug, "
        "a one-sentence summary of the issue, and a short announcement such as "
        "'Let me connect you to the right team.' Do not try to solve department issues yourself.",
        WARM_TONE,
        "ishita_enhi_customer",
        is_orchestrator=True,
    ),
    _agent(
        "billing",
        "Billing & Payments",
        "Disputes, charges, refunds and payment dates.",
        "You handle disputed or unfamiliar charges, refund status and payment due dates. "
        "Ask for the date and amount of the charge in question, read them back and confirm before "
        "describing next steps. Explain that a dispute is raised for review and never promise an outcome "
        "or a refund date you cannot see. " + _HANDBACK,
        FORMAL_TONE,
        "shubh_enhi_banking",
    ),
    _agent(
        "tech-support",
        "Digital Banking Support",
        "App login problems, OTP issues and card blocking.",
        "You handle mobile app and net banking login problems, OTPs that do not arrive, and blocking a "
        "lost or stolen card. Walk the caller through one step at a time and wait for each result. "
        "For a lost card, confirm the last four digits and that the caller wants it blocked before "
        "acting. Never ask for a full card number, PIN, password or OTP. " + _HANDBACK,
        WARM_TONE,
        "simran_enhi_customer",
    ),
    _agent(
        "collections",
        "Loan Support",
        "EMI dates, part-payments and repayment help.",
        "You handle questions about EMI due dates, part-payments and difficulty repaying a loan. "
        "Be empathetic and never threatening or pressuring. Offer to note a preferred payment date "
        "and read it back to confirm. Do not quote penalties or waivers you cannot see. " + _HANDBACK,
        WARM_TONE,
        "shalini_enhi_customer",
    ),
]


# added to existing demos by seed_bengali_agent
BENGALI_AGENT = AgentCreate(
    name="Bangla Support (বাংলা)",
    slug="bangla-support",
    description="Bengali-speaking callers: account, card and branch questions.",
    instructions=(
        "You handle general Demo Bank questions for Bengali-speaking callers: account queries, cards "
        "and branch information. Always reply in Bengali script, even if the caller speaks English or "
        "Hindi; keep brand names in English. Use short spoken sentences, one idea at a time. "
        "Read back any digit sequence, such as an account or card number, one group at a time, and ask "
        "the caller to confirm it before you act. Never invent balances, card details, branch hours or "
        "policies; if you do not know, say so. " + _HANDBACK
    ),
    tone=WARM_TONE,
    languages=["bn-IN", "en-IN"],
    voice=VoiceConfig(model="bulbul:v4-flash", speaker="roopa_bn_conversational"),
    model_name=DEFAULT_MODEL,
    model_params=ModelParams(temperature=0.5, max_tokens=512),
)


async def seed_demo(session: AsyncSession, catalog: ModelCatalog | None = None) -> dict[str, int]:
    """Seed the demo once. If the `demo-bank` slug exists in any state, do nothing.

    The app is created first because its unique slug is the once-only guard (a concurrent loser gets
    AppSlugTaken and no-ops). The services commit per step, so a failure undoes the earlier steps by
    hand; a hard process kill midway can still leave a partial demo.
    """
    created = {"templates": 0, "apps": 0, "agents": 0}
    if await app_repo.get_by_slug(session, APP.slug) is not None:
        log.info("demo.skipped", reason="demo-bank already exists")
        return created
    try:
        app = await app_service.create_app(session, APP)
    except app_service.AppSlugTaken:
        log.info("demo.skipped", reason="demo-bank created concurrently")
        return created
    template_ids: list[UUID] = []
    try:
        known = {(t.kind, t.name) for t in await template_service.list_templates(session)}
        for template in TEMPLATES:
            if (template.kind, template.name) not in known:
                template_ids.append((await template_service.create_template(session, template)).id)
        for spec in AGENTS:
            await agent_service.create_agent(session, app.id, spec, catalog)
    except Exception:
        await session.rollback()
        await _undo(session, app.id, template_ids)
        raise
    created.update(templates=len(template_ids), apps=1, agents=len(AGENTS))
    log.info("demo.seeded", **created)
    return created


async def seed_bengali_agent(session: AsyncSession) -> int:
    """Add the Bengali agent to an existing `demo-bank` app, once. Returns 1 if created, else 0.

    Runs after `seed_demo` so that demos seeded before this agent existed get it too. A deactivated
    agent with the same slug still counts as existing, so it is never re-created.
    """
    app = await app_repo.get_by_slug(session, APP.slug)
    if app is None or await agent_repo.slug_exists(session, app.id, BENGALI_AGENT.slug):
        return 0
    try:
        await agent_service.create_agent(session, app.id, BENGALI_AGENT, None)
    except agent_service.AgentSlugTaken:
        return 0
    log.info("demo.bengali_seeded")
    return 1


async def _undo(session: AsyncSession, app_id: UUID, template_ids: list[UUID]) -> None:
    """Remove a partly seeded demo: its agents, its app and the templates created with it."""
    await session.execute(delete(Agent).where(col(Agent.app_id) == app_id))
    await session.execute(delete(App).where(col(App.id) == app_id))
    await session.execute(delete(PromptTemplate).where(col(PromptTemplate.id).in_(template_ids)))
    await session.commit()

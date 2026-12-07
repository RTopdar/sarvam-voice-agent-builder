"""Client-to-server WebSocket messages. Parse only with `TypeAdapter(ClientMsg).validate_json(text)`:
StrictModel's strict mode rejects UUID strings once the text went through `json.loads`."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, TypeAdapter

from vap.schemas.base import StrictModel


class AuthMsg(StrictModel):
    """First message on a voice socket: the access token and the app to call."""
    type: Literal["auth"] = "auth"
    token: str
    app_id: UUID


class AuthRefreshMsg(StrictModel):
    """Replace the access token of a live call before it expires."""
    type: Literal["auth.refresh"] = "auth.refresh"
    token: str


class EndMsg(StrictModel):
    """Ask the server to end the call."""
    type: Literal["end"] = "end"


ClientMsg = Annotated[AuthMsg | AuthRefreshMsg | EndMsg, Field(discriminator="type")]
client_msg_adapter: TypeAdapter[AuthMsg | AuthRefreshMsg | EndMsg] = TypeAdapter(ClientMsg)

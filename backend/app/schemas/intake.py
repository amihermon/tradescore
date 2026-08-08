from pydantic import BaseModel


class PortalIntakeRequest(BaseModel):
    text: str
    attachment_note: str | None = None

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    playbooks_loaded: int
    automation_enabled: bool = True
    dry_run: bool = False
    auth_required: bool = False
    encryption_enabled: bool = False


class MessageResponse(BaseModel):
    message: str

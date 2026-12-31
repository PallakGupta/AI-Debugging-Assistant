from datetime import datetime

from pydantic import BaseModel, ConfigDict, HttpUrl


class ProjectBase(BaseModel):
    name: str
    description: str | None = None
    language: str
    framework: str | None = None
    repository_url: HttpUrl | None = None


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    language: str | None = None
    framework: str | None = None
    repository_url: HttpUrl | None = None


class ProjectResponse(ProjectBase):
    id: int
    owner_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
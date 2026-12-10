from datetime import datetime

from pydantic import BaseModel, Field


class SourceVersion(BaseModel):
    version_id: str
    url: str
    title: str
    fetched_at: datetime
    content_hash: str
    active: bool


class Chunk(BaseModel):
    chunk_id: str
    version_id: str
    heading: str
    position: int = Field(ge=0)
    text: str

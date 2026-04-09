from pydantic import BaseModel
from typing import Optional, List


class DBConfig(BaseModel):
    db_type: str
    host: str
    user: Optional[str] = ""
    password: Optional[str] = ""
    database: str


class MigrationJob(BaseModel):
    job_id: int
    source: DBConfig
    target: DBConfig
    table_names: List[str]
    status: str = "queued"
    description: Optional[str] = None
    result: Optional[str] = None


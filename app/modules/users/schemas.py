from datetime import datetime
from pydantic import BaseModel, ConfigDict

class userPublic(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        from_attributes=True
        )

    id: int
    name: str 
    email: str
    created_at: datetime
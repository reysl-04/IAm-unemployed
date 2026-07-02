from datetime import datetime

from pydantic import BaseModel, ConfigDict


class PresignedUploadResponse(BaseModel):
    resume_id: int
    upload_url: str
    storage_key: str


class ResumeExtractionPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
 
    id: int
    status: str
    raw_text: str | None
    structured_profile: dict | None
    created_at: datetime
    updated_at: datetime
 
class ResumePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)
 
    id: int
    user_id: int
    filename: str
    created_at: datetime
    extraction: ResumeExtractionPublic | None = None
 
 
class ResumeWithDownloadUrl(ResumePublic): 
    download_url: str
 
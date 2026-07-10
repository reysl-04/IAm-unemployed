from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from pgvector.sqlalchemy import Vector

from app.core.database import Base

class Resume(Base):
    __tablename__ = "resumes"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, 
        ForeignKey("users.id", ondelete="CASCADE"), 
        nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String, nullable=False) 
    
    
    # SHA-256 hash: To detect re-uploads
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    extraction: Mapped["ResumeExtraction | None"] = relationship(
        "ResumeExtraction", back_populates="resume", uselist=False
    )



class ResumeExtraction(Base):
    __tablename__ = "resume_extraction"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    resume_id: Mapped[int] = mapped_column(
        BigInteger, 
        ForeignKey("resumes.id", ondelete="CASCADE"), 
        nullable=False,
        unique=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    # AI structured output
    structured_profile: Mapped[dict | None] = mapped_column(JSONB,  nullable=True)

    embedding: Mapped[list[float] | None] = mapped_column(Vector(1024), nullable=True)

    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())

    resume: Mapped["Resume"] = relationship("Resume", back_populates="extraction")

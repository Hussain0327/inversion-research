import uuid

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import ChatRole


class ChatSession(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "chat_sessions"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(sa.String(500), nullable=False)

    company = relationship("Company")
    messages = relationship(
        "ChatMessage", back_populates="session", cascade="all, delete-orphan", lazy="noload"
    )

    __table_args__ = (
        sa.Index("ix_chat_sessions_company_created", "company_id", "created_at"),
    )


class ChatMessage(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "chat_messages"

    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[ChatRole] = mapped_column(
        sa.Enum(ChatRole, native_enum=True, name="chatrole",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(sa.Text, nullable=False)

    session = relationship("ChatSession", back_populates="messages")

    __table_args__ = (
        sa.Index("ix_chat_messages_session_created", "session_id", "created_at"),
    )

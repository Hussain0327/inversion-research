import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from src.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from src.models.enums import UserRole


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(sa.String(255), unique=True, nullable=False)
    role: Mapped[UserRole] = mapped_column(
        sa.Enum(UserRole, native_enum=True, name="userrole",
                values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
        default=UserRole.ANALYST,
    )
    hashed_password: Mapped[str | None] = mapped_column(
        sa.String(255), nullable=True, default=None
    )

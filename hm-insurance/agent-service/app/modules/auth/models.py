from sqlalchemy import BigInteger
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base


class User(Base):
    """Map the user ID for ORM foreign-key references."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)

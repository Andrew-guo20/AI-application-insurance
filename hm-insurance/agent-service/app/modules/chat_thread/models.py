from uuid import UUID, uuid4

from sqlalchemy import BigInteger, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class ChatThread(Base, CreateAtMixin, UpdateAtMixin):
    """客服会话"""

    __tablename__ = "chat_threads"

    id: Mapped[UUID] = mapped_column(
        # 使用 PostgreSQL 的 UUID 类型，并且在 Python 层面使用 uuid.UUID 类型（如果插入时，没提供id，SQLAlchemy 就调用 uuid4() 生成一个）
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[int] = mapped_column(BigInteger)

    # default="新会话" 是由SQLAlchemy Python 层面的默认值，server_default="新会话" 是由PostgreSQL 数据库层面的默认值
    title: Mapped[str] = mapped_column(
        String(200),
        default="新会话",
        server_default="新会话",
    )
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID

from .models import ChatThread

class ChatThreadRepository:

    def __init__(self, session:AsyncSession):
        self.session = session

    # 新增会话    
    async def add(self, chat_thread: ChatThread):
        self.session.add(chat_thread)

    # 查询当前用户的会话列表
    async def list_by_user(self, user_id: int) -> list[ChatThread]:
        # .scalars() 方法用于执行查询并返回标量结果集，适用于查询单个列或单个对象的情况
        result = await self.session.scalars(
            select(ChatThread)  # 查询ChatThread表 等同于 SELECT * FROM chat_thread
            .where(ChatThread.user_id == user_id)
            .order_by(
                ChatThread.updated_at.desc(),
                ChatThread.created_at.desc(),
            )
        )
        return list(result.all())    

    # 查询指定会话是否属于当前用户
    async def find_owned(
        self,
        thread_id: UUID,
        user_id: int,
    ) -> ChatThread | None:
        return await self.session.scalar(
            select(ChatThread).where(
                ChatThread.id == thread_id,
                ChatThread.user_id == user_id,
            )
        )

    async def delete(self, thread: ChatThread) -> None:
        await self.session.delete(thread)
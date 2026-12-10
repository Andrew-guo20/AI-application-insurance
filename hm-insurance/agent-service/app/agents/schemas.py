from dataclasses import dataclass

# frozen=True 表示 Context 创建后不能修改，符合运行时上下文只提供外部信息、不保存任务中间状态的定位
@dataclass(frozen=True)
class InsuranceAgentContext:
    """保险顾问Agent运行时上下文"""

    user_id: int
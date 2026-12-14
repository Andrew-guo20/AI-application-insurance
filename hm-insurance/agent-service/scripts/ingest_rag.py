import asyncio
import sys
from contextlib import AsyncExitStack
from pathlib import Path

# 直接运行脚本时，将 agent-service 加入模块搜索路径，确保能导入 app。
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infra.database import AsyncSessionFactory, close_database
from app.modules.product.models import Product
from app.modules.product.service import ProductService
from app.rag.pipeline import RAGPipeline

logger = get_logger(__name__)

# 初始化 Milvus 客户端和 RAGPipeline 实例，Milvus 用于存储向量，RAGPipeline 用于处理文档解析和切分。
def create_vector_store() -> Milvus:
    # Ollama 生成稠密向量（dense）用于语义检索，Milvus 用 BM25 生成稀疏向量（sparse）用于关键词检索。
    embeddings = OllamaEmbeddings(
        model="qwen3-embedding:0.6b",
        dimensions=1024,
    )
    return Milvus(
        embedding_function=embeddings,
        collection_name="insurance_collection",
        builtin_function=BM25BuiltInFunction(analyzer_params={"type": "chinese"}),
        vector_field=["dense", "sparse"],
        connection_args={"uri": settings.rag.milvus_url},
        auto_id=True,
    )

# 查询所有 active 产品，返回 Product 列表。查询结束即释放会话，避免解析条款时占用数据库连接。
async def find_all_products() -> list[Product]:
    async with AsyncSessionFactory() as session:
        return await ProductService(session).list_products()


async def main() -> None:
    # 初始化日志系统，日志级别由配置文件控制，方便在不同环境下调整日志输出。
    configure_logging(settings.logging.level)
    # 创建 AsyncExitStack 资源管理器
    async with AsyncExitStack() as stack:
        # 注册数据库关闭方法
        stack.push_async_callback(close_database)

        # 初始化 VectorStore ，注册 VectorStore 关闭方法
        vector_store = create_vector_store()
        stack.callback(vector_store.client.close)

        # 初始化 Pipeline ，注册 Pipeline 关闭方法
        pipeline = RAGPipeline(vector_store)
        stack.callback(pipeline.close)
        
        # 查询所有在售保险产品
        products = await find_all_products()
        total = len(products)
        logger.info("开始构建RAG知识库", product_count=total)

        # 复用同一个 Pipeline，逐个产品更新 Milvus 中的子块和 PostgreSQL 中的父块。
        for index, product in enumerate(products, start=1):
            logger.info(
                "开始处理保险产品",
                progress=f"{index}/{total}",
                product_id=product.id,
                product_name=product.name,
            )
            await pipeline.ingest(product)

        logger.info("RAG知识库构建完成", product_count=total)

# 项目上线前，把所有保险条款经过Pipeline处理，初始化知识库。（一次性任务）
if __name__ == "__main__":
    asyncio.run(main())

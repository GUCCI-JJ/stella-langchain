"""
切换 embedding 模型后，清空 Chroma 里旧的 product_docs 向量集合。

背景：旧向量是用百炼在线 embedding（1024 维）生成的，新模型
BAAI/bge-base-zh-v1.5 是 768 维，两者不在同一个向量空间，必须先清空
旧集合，再用新模型对已上传的文档重新入库，否则检索会报维度不匹配或
结果完全不对。

用法（在能连到 CHROMA_HOST:CHROMA_PORT 的机器上，加载好 .env 后执行）：
    python scripts/reset_chroma_collection.py

清空后，对 product_documents 表里已有的每个文件重新调用一次
app.agent.rag.ingest(path, doc_id)，把 chunks 数更新一下即可恢复检索。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import chromadb

from app.config import CHROMA_HOST, CHROMA_PORT

COLLECTION_NAME = 'product_docs'


def main():
    client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    try:
        client.delete_collection(name=COLLECTION_NAME)
        print(f'已删除集合 {COLLECTION_NAME!r}（旧向量已清空）')
    except Exception as e:
        print(f'删除集合 {COLLECTION_NAME!r} 时出错（如果集合本就不存在可忽略）：{e}')

    # 用新的 embedding 函数重新创建一个空集合，避免后续 Chroma(...) 懒加载时报找不到集合
    from app.agent.rag import embeddings
    from langchain_chroma import Chroma
    Chroma(client=client, collection_name=COLLECTION_NAME, embedding_function=embeddings)
    print(f'已用新 embedding 模型重新创建空集合 {COLLECTION_NAME!r}，可以开始重新入库文档了')


if __name__ == '__main__':
    main()

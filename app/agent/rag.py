import os
import pickle

import chromadb
from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from sqlalchemy import create_engine

from app.config import OPENAI_API_KEY, DB_CONFIG, CHROMA_HOST, CHROMA_PORT

PERSIS_DIR = 'chroma_db'

_retriever = None

# 本地 embedding 模型：不再调用阿里云百炼在线接口，免费且无调用额度限制。
# 注意：向量维度（768）与此前百炼模型（1024）不同，换模型后必须清空旧向量并重新入库，
# 见 scripts/reset_chroma_collection.py。
embeddings = HuggingFaceEmbeddings(model_name='BAAI/bge-base-zh-v1.5')

chroma_client = chromadb.HttpClient(
    host=CHROMA_HOST,
    port=CHROMA_PORT
)

vs = Chroma(
    client=chroma_client,
    collection_name='product_docs',
    embedding_function=embeddings,
)


# CONNECTION_STRING = f"postgresql+psycopg://{DB_CONFIG['user']}:{DB_CONFIG['password']}@{DB_CONFIG['host']}/{DB_CONFIG['dbname']}?sslmode=require"
#
# engine = create_engine(
#     CONNECTION_STRING,
#     pool_pre_ping=True,
#     pool_recycle=180,
#     pool_size=5,
#     max_overflow=10,
#     pool_timeout=30,
# )
#
# vs = PGVector(
#     embeddings=embeddings,
#     connection=engine,
#     collection_name='product_docs',
#     use_jsonb=True,
# )


# def reset_vector_engine():
#     vs.session_maker.remove()
#     engine.dispose()


def load_file(path: str):
    ext = os.path.splitext(path)[1].lower()
    print(f'文件扩展名：{repr(ext)}')
    if ext == '.pdf':
        return PyPDFLoader(path).load()
    elif ext in ('.docx', '.doc'):
        return Docx2txtLoader(path).load()
    raise Exception(f'File type not supported:{ext}')


def ingest(path: str, doc_id: int):
    # 加载文件
    docs = load_file(path)
    # 创建文件分割器（每块 500 字符，块间内容可重叠 50）
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    # 分割 docs
    chunks = splitter.split_documents(docs)
    # embeddings = HuggingFaceEmbeddings(model_name='BAAI/bge-large-zh-v1.5')
    # Chroma.from_documents(chunks, embeddings, persist_directory=PERSIS_DIR)

    # 给每个chunk加上doc_id
    for chunk in chunks:
        chunk.metadata['doc_id'] = doc_id
    Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        collection_name='product_docs',
        client=chroma_client
    )
    return len(chunks)


def get_retriever():
    global _retriever
    if _retriever is None:
        # embeddings = HuggingFaceEmbeddings(model_name='BAAI/bge-large-zh-v1.5')
        # vs = Chroma(persist_directory=PERSIS_DIR, embedding_function=embeddings)
        _retriever = vs.as_retriever(search_kwargs={'k': 4})
    return _retriever

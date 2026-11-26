"""原项目完整配置入口：DeepSeek、MySQL、Chroma、BGE 与 Agent。"""
import argparse
import asyncio
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'source'
BACKEND = SOURCE / 'backend'


async def database(settings, create=False):
    import aiomysql
    connection = await aiomysql.connect(
        host=settings.mysql_host, port=settings.mysql_port,
        user=settings.mysql_user, password=settings.mysql_password,
        connect_timeout=5, autocommit=True,
    )
    try:
        async with connection.cursor() as cursor:
            await cursor.execute('SELECT VERSION()')
            version = (await cursor.fetchone())[0]
            if create:
                if not re.fullmatch(r'[A-Za-z0-9_]+', settings.mysql_db):
                    raise ValueError('数据库名称只能包含字母、数字和下划线')
                await cursor.execute(
                    f'CREATE DATABASE IF NOT EXISTS `{settings.mysql_db}` CHARACTER SET utf8mb4'
                )
            await cursor.execute('SHOW DATABASES LIKE %s', (settings.mysql_db,))
            exists = await cursor.fetchone() is not None
        return {'connected': True, 'version': version, 'database_exists': exists}
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['check', 'init', 'serve'], default='check', nargs='?')
    args = parser.parse_args()
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    # 使用 source/.env，避免学习脚本或外部终端残留的 Lite 环境开关覆盖原配置。
    for key in ['DATABASE_URL', 'MOCK_LLM', 'AGENT_ENABLED', 'RETRIEVAL_MODE',
                'EMBEDDING_PROVIDER', 'RERANK_PROVIDER', 'SECRET_KEY']:
        os.environ.pop(key, None)
    from app.core.config import get_settings
    settings = get_settings()
    required = ['torch', 'sentence_transformers', 'langchain_huggingface', 'langchain_chroma', 'chromadb']
    missing = [name for name in required if importlib.util.find_spec(name) is None]
    model_ready = {}
    for name, value in [('embedding', settings.embedding_model), ('rerank', settings.rerank_model)]:
        path = Path(value)
        model_ready[name] = (path / 'config.json').is_file() and any(
            (path / weight).is_file() for weight in ['model.safetensors', 'pytorch_model.bin']
        )
    key_ready = bool(settings.resolved_llm_api_key and settings.resolved_llm_api_key != 'sk-xxx')
    report = {'agent_enabled': settings.agent_enabled, 'mock_llm': settings.mock_llm,
              'database_type': 'MySQL', 'llm_model': settings.llm_model,
              'llm_key_configured': key_ready, 'retrieval_mode': settings.retrieval_mode,
              'embedding_provider': settings.embedding_provider, 'rerank_provider': settings.rerank_provider,
              'missing_dependencies': missing, 'local_models_present': model_ready}
    try:
        report['mysql'] = asyncio.run(database(settings, create=args.action == 'init'))
    except Exception as exc:
        # 不输出含用户配置的异常全文。
        report['mysql'] = {'connected': False, 'error_type': type(exc).__name__,
                           'error_code': exc.args[0] if exc.args and isinstance(exc.args[0], int) else None,
                           'needs_cryptography': 'cryptography' in str(exc)}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    ready = (key_ready and not missing and all(model_ready.values())
             and report['mysql'].get('database_exists') and settings.secret_key
             and settings.agent_enabled and not settings.mock_llm
             and settings.retrieval_mode == 'hybrid')
    if args.action == 'serve':
        if not ready:
            raise SystemExit('完整配置尚未就绪，请先处理检查结果；不会降级为 Mock 或 SQLite。')
        import uvicorn
        uvicorn.run('app.main:app', host='127.0.0.1', port=8000)
    if args.action == 'init' and report['mysql'].get('database_exists'):
        from app.db.base import engine, Base, AsyncSessionLocal
        from app.db.models import Document
        from app.db.seed import seed_admin
        from sqlalchemy import select, func
        from scripts.seed_demo import seed

        async def seed_if_empty():
            try:
                async with engine.begin() as connection:
                    await connection.run_sync(Base.metadata.create_all)
                await seed_admin()
                async with AsyncSessionLocal() as session:
                    count = await session.scalar(select(func.count()).select_from(Document))
                if missing or not model_ready['embedding']:
                    print('数据库表已准备；模型未就绪，暂不导入向量知识库。')
                elif not count:
                    await seed()
                else:
                    print('保留已有文档，不重复导入。')
            finally:
                await engine.dispose()
        asyncio.run(seed_if_empty())


if __name__ == '__main__':
    main()

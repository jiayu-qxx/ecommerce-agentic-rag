"""保留上游源码的纯问答启动器，初始化独立 SQLite 数据库。"""
from __future__ import annotations

import argparse
import asyncio
import os
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / 'source' / 'backend'


async def initialize() -> None:
    from sqlalchemy import func, select
    from app.db.base import AsyncSessionLocal, Base, engine
    from app.db.models import Document
    from app.db.seed import seed_admin
    from scripts.seed_demo import seed

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await seed_admin()
        async with AsyncSessionLocal() as session:
            count = await session.scalar(select(func.count()).select_from(Document))
        if not count:
            await seed()
        else:
            print(f'保留现有 {count} 份文档，不重复灌入演示数据。')
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['mock', 'real-bm25', 'hybrid'], default='mock')
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    runtime = ROOT / 'runtime'
    runtime.mkdir(exist_ok=True)
    # 隔离 BM25 与向量模式的数据库，避免已有非向量文档被误认为已建立向量索引。
    db = runtime / ('qa-hybrid.db' if args.mode == 'hybrid' else 'qa-bm25.db')
    secret_path = runtime / 'jwt-secret.txt'
    if not secret_path.exists():
        secret_path.write_text(secrets.token_hex(32), encoding='utf-8')
    os.environ['DATABASE_URL'] = f'sqlite+aiosqlite:///{db.as_posix()}'
    os.environ['SECRET_KEY'] = secret_path.read_text(encoding='utf-8').strip()
    os.environ['AGENT_ENABLED'] = 'false'
    os.environ['MOCK_LLM'] = str(args.mode == 'mock').lower()
    os.environ['RETRIEVAL_MODE'] = 'hybrid' if args.mode == 'hybrid' else 'bm25'
    if args.mode != 'hybrid':
        os.environ['EMBEDDING_PROVIDER'] = 'none'
        os.environ['RERANK_PROVIDER'] = 'none'
    from app.core.config import get_settings
    settings = get_settings()
    if args.mode != 'mock' and (not settings.resolved_llm_api_key or settings.resolved_llm_api_key == 'sk-xxx'):
        raise SystemExit('请先在 source/.env 配置有效 LLM_API_KEY、LLM_BASE_URL、LLM_MODEL。')
    print(f'mode={args.mode}, agent_enabled={settings.agent_enabled}, database={db.name}')
    asyncio.run(initialize())
    if not args.prepare_only:
        import uvicorn
        uvicorn.run('app.main:app', host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()

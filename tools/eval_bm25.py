"""从原始文档分块建立 BM25 基线，不调用模型、不依赖数据库。"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'source' / 'backend'))


def main() -> None:
    from app.services.bm25_index import Bm25Index
    from app.services.rag.chunking import build_chunks
    from app.services.rag.cleaning import clean_text
    from app.services.rag.parsing import parse_file

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, default=ROOT / 'evaluation/qa_cases.jsonl')
    parser.add_argument('--corpus', type=Path, default=ROOT / 'source/sample_data/demo_catalog')
    parser.add_argument('--k', type=int, default=5)
    args = parser.parse_args()
    if args.k < 1:
        parser.error('--k 必须为正整数')
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    pairs = []
    for path in sorted(args.corpus.iterdir()):
        if path.suffix not in {'.md', '.csv'}:
            continue
        parsed = parse_file(path, path.suffix.lstrip('.'))
        if parsed.kind == 'text':
            parsed.pages = [(clean_text(t), m) for t, m in parsed.pages]
        for chunk in build_chunks(parsed, 'auto', path.suffix.lstrip('.')):
            pairs.append((chunk['id'], chunk['text'], {'doc_name': path.name}))
    if not pairs:
        raise SystemExit('语料为空，请检查 --corpus。')
    index = Bm25Index()
    index.rebuild(pairs)
    cases = [json.loads(line) for line in args.cases.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    if not cases or any(not c.get('expected_terms') for c in cases):
        raise SystemExit('至少需要一条包含非空 expected_terms 的用例。')
    rows = []
    for case in cases:
        start = time.perf_counter()
        hits = index.search(case['question'], k=args.k)
        elapsed = (time.perf_counter() - start) * 1000
        results = [index.get_doc(cid)[0] for cid, _ in hits]
        rank = next((i for i, text in enumerate(results, 1) if all(t in text for t in case['expected_terms'])), 0)
        rows.append({**case, 'first_relevant_rank': rank, 'latency_ms': round(elapsed, 3),
                     'top_results': [{'text': index.get_doc(cid)[0], 'score': score,
                                      'source': index.get_doc(cid)[1]['doc_name']} for cid, score in hits]})
    latencies = sorted(r['latency_ms'] for r in rows)
    report = {
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'mode': 'raw_bm25_without_coverage_gate', 'k': args.k, 'chunks': index.size(),
        'cases': len(rows), 'hit_at_k': sum(r['first_relevant_rank'] > 0 for r in rows) / len(rows),
        'mrr_at_k': sum(1 / r['first_relevant_rank'] if r['first_relevant_rank'] else 0 for r in rows) / len(rows),
        'mean_ms': statistics.mean(latencies), 'p95_ms': latencies[math.ceil(len(rows) * .95) - 1],
        'limitations': '入门 FAQ 用例以关键词全包含判定相关；不衡量答案正确性、库外拒答、多轮改写或端到端延迟。',
        'results': rows,
    }
    out = ROOT / 'reports/bm25-baseline.json'
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'results'}, ensure_ascii=False, indent=2))
    print(f'逐题结果：{out}')


if __name__ == '__main__':
    main()

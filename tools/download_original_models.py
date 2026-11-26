"""从 Hugging Face 官方仓库下载原项目两个本地模型，支持中断续传。"""
import json
import time
import urllib.request
import shutil
import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'source/backend/data/models'
WORKERS = 8
REUSE_HF_PARTS = False


def parallel_download(url, target):
    suffix = '.modelscope' if 'modelscope.cn/' in url and not REUSE_HF_PARTS else ''
    partial = target.with_name(target.name + suffix + '.part')
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Range': 'bytes=0-0'}), timeout=90) as response:
        value = response.headers.get('Content-Range', '')
        if response.status != 206 or '/' not in value:
            return False
        total = int(value.split('/')[-1])
    parts = target.with_name(target.name + suffix + '.parts')
    parts.mkdir(exist_ok=True)
    state_path = parts / 'state.json'
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state['total'] != total:
            raise RuntimeError('Remote model size changed; existing segments cannot be reused')
        base = state['base']
    else:
        base = partial.stat().st_size if partial.exists() else 0
        state_path.write_text(json.dumps({'base': base, 'total': total}))
    if base > total:
        raise RuntimeError('invalid partial size')
    if base and (not partial.exists() or partial.stat().st_size != base):
        raise RuntimeError('Partial prefix does not match saved segment state')
    step = 16 * 1024 * 1024
    segments = [(start, min(start + step, total) - 1) for start in range(base, total, step)]

    def fetch(segment):
        start, end = segment
        path = parts / str(start)
        expected = end - start + 1
        if path.exists() and path.stat().st_size == expected:
            return expected
        for attempt in range(5):
            try:
                saved = path.stat().st_size if path.exists() else 0
                if saved > expected:
                    raise RuntimeError('Oversized segment')
                if saved == expected:
                    return expected
                resume = start + saved
                request = urllib.request.Request(url + f'?download=true&segment={resume}&attempt={attempt}', headers={'Range': f'bytes={resume}-{end}'})
                with urllib.request.urlopen(request, timeout=45) as response:
                    actual = response.headers.get('Content-Range', '')
                    if response.status != 206 or actual != f'bytes {resume}-{end}/{total}':
                        raise OSError('range mismatch')
                    with path.open('ab' if saved else 'wb') as stream:
                        shutil.copyfileobj(response, stream, 256 * 1024)
                if path.stat().st_size != expected:
                    raise OSError('incomplete segment')
                return expected
            except Exception as exc:
                print(f'segment {start}: retry {attempt + 1} ({type(exc).__name__})', flush=True)
                if attempt == 4:
                    raise
                time.sleep(2)
    finished = base
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for future in as_completed([pool.submit(fetch, segment) for segment in segments]):
            finished += future.result()
            print(f'{target.name}: {finished / 1024**2:.0f}/{total / 1024**2:.0f} MiB', flush=True)
    assembled = target.with_name(target.name + '.assembling')
    with assembled.open('wb') as output:
        if base:
            with partial.open('rb') as prefix:
                shutil.copyfileobj(prefix, output, 1024 * 1024)
        for start, _ in segments:
            with (parts / str(start)).open('rb') as source:
                shutil.copyfileobj(source, output, 1024 * 1024)
    if assembled.stat().st_size != total:
        raise RuntimeError('assembled size mismatch')
    assembled.replace(target)
    partial.unlink(missing_ok=True)
    for start, _ in segments:
        (parts / str(start)).unlink()
    state_path.unlink()
    parts.rmdir()
    return True


def download(url, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        print(f'exists: {target.name}', flush=True)
        return
    if target.suffix in {'.bin', '.safetensors'}:
        if parallel_download(url, target):
            return
    partial = target.with_name(target.name + '.part')
    for attempt in range(4):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {'User-Agent': 'ecommerce-qa-learning/1.0'}
        if offset:
            headers['Range'] = f'bytes={offset}-'
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=90) as response:
                append = offset > 0 and response.status == 206
                if not append:
                    offset = 0
                total = offset + int(response.headers.get('Content-Length', 0))
                written, last = offset, offset
                with partial.open('ab' if append else 'wb') as stream:
                    while block := response.read(1024 * 1024):
                        stream.write(block)
                        written += len(block)
                        if written - last >= 64 * 1024 * 1024:
                            print(f'{target.name}: {written / 1024**2:.0f}/{total / 1024**2:.0f} MiB', flush=True)
                            last = written
                if total and written != total:
                    raise OSError('incomplete download')
            partial.replace(target)
            print(f'done: {target.name} ({target.stat().st_size} bytes)', flush=True)
            return
        except Exception as exc:
            print(f'retry {attempt + 1}: {target.name} ({type(exc).__name__})', flush=True)
            if attempt == 3:
                raise
            time.sleep(2)


def main():
    global WORKERS, REUSE_HF_PARTS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', choices=['bge-m3', 'bge-reranker-v2-m3'])
    parser.add_argument('--source', choices=['huggingface', 'modelscope'], default='huggingface')
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--reuse-huggingface-parts', action='store_true')
    args = parser.parse_args()
    if not 1 <= args.workers <= 32:
        parser.error('--workers must be between 1 and 32')
    WORKERS = args.workers
    REUSE_HF_PARTS = args.reuse_huggingface_parts
    for repo, folder, weight in [('BAAI/bge-m3', 'bge-m3', 'pytorch_model.bin'),
                                  ('BAAI/bge-reranker-v2-m3', 'bge-reranker-v2-m3', 'model.safetensors')]:
        if args.only and folder != args.only:
            continue
        with urllib.request.urlopen(f'https://huggingface.co/api/models/{repo}?blobs=true', timeout=30) as response:
            info = json.load(response)
        revision = info['sha']
        print(f'{repo} revision={revision}', flush=True)
        names = [item['rfilename'] for item in info['siblings']]
        chosen = [name for name in names if name == weight
                  or (('/' not in name or name.startswith('1_Pooling/'))
                      and name.endswith(('.json', '.model')))]
        for name in chosen:
            base = (f'https://modelscope.cn/models/{repo}/resolve/master' if args.source == 'modelscope'
                    else f'https://huggingface.co/{repo}/resolve/{revision}')
            download(f'{base}/{name}', ROOT / folder / name)
            if name == weight:
                expected = next(item for item in info['siblings'] if item['rfilename'] == name)['lfs']['sha256']
                with (ROOT / folder / name).open('rb') as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != expected:
                    (ROOT / folder / name).rename(ROOT / folder / (name + '.invalid'))
                    raise RuntimeError('Model SHA-256 mismatch; invalid file will not be loaded')
                print(f'SHA-256 verified: {name}', flush=True)
        (ROOT / folder / 'download-source.json').write_text(
            json.dumps({'repo': repo, 'source': args.source,
                        'revision': 'master' if args.source == 'modelscope' else revision,
                        'files': chosen}, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()

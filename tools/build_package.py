"""打包跟踪的上游源码和配套材料，排除环境、密钥和运行数据库。"""
from pathlib import Path
import json
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    filelist = ROOT / 'source-files.json'
    if (ROOT / 'source/.git').exists():
        tracked = subprocess.check_output(['git', '-C', str(ROOT / 'source'), 'ls-files', '-z'])
        source_names = [name.decode('utf-8') for name in tracked.split(b'\0') if name]
        filelist.write_text(json.dumps(source_names, ensure_ascii=False, indent=2), encoding='utf-8')
    else:
        source_names = json.loads(filelist.read_text(encoding='utf-8'))
    files = [ROOT / 'source' / name for name in source_names]
    for folder in ['docs', 'tools', 'evaluation']:
        files.extend(p for p in (ROOT / folder).rglob('*') if p.is_file()
                     and '__pycache__' not in p.parts and p.suffix != '.pyc')
    files.extend(ROOT / p for p in ['README.md', '.gitignore', 'requirements-verified.txt', 'source-files.json'])
    files.extend(ROOT / 'reports' / p for p in ['api-smoke.json', 'bm25-baseline.json',
                                              'tests.log', 'demo.log'] if (ROOT / 'reports' / p).is_file())
    archive = ROOT / '电商智能问答-源码与学习包.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(set(files)):
            if path.name == '.env' or path.suffix in {'.db', '.sqlite', '.sqlite3'}:
                raise RuntimeError(f'禁止打包私有配置或数据库：{path}')
            zf.write(path, 'ecommerce-qa/' + path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        assert 'ecommerce-qa/source/LICENSE' in names
        assert not any('/node_modules/' in n or '/.venv/' in n or n.endswith('/.env') for n in names)
        manifest = {'archive': archive.name, 'files': len(names), 'bytes': archive.stat().st_size,
                    'upstream_commit': 'a2ac77276ba929ed6442a552436efbf2adb2b0b3',
                    'excluded': ['.git', '.venv', 'node_modules', 'dist', '.env', 'runtime', 'databases']}
        (ROOT / 'reports/package-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

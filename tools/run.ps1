param(
    [ValidateSet('original', 'demo', 'mock', 'real-bm25', 'hybrid', 'test', 'eval')]
    [string]$Mode = 'original'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $pythonPath)) {
    throw '缺少 .venv，请先按照 docs/02-Windows运行指南.md 安装依赖。'
}
Push-Location (Join-Path $projectRoot 'source/backend')
try {
    switch ($Mode) {
        'original' { & $pythonPath (Join-Path $PSScriptRoot 'original.py') serve }
        'demo' { & $pythonPath scripts/demo.py }
        'mock' { & $pythonPath (Join-Path $PSScriptRoot 'qa.py') --mode mock }
        'real-bm25' { & $pythonPath (Join-Path $PSScriptRoot 'qa.py') --mode real-bm25 }
        'hybrid' { & $pythonPath (Join-Path $PSScriptRoot 'qa.py') --mode hybrid }
        'eval' { & $pythonPath (Join-Path $PSScriptRoot 'eval_bm25.py') }
        'test' {
            $env:MOCK_LLM = 'true'
            $env:RETRIEVAL_MODE = 'bm25'
            $env:EMBEDDING_PROVIDER = 'none'
            $env:RERANK_PROVIDER = 'none'
            $env:SECRET_KEY = 'local-test-only-secret-at-least-32-characters'
            $env:DATABASE_URL = 'sqlite+aiosqlite:///./local_checks.db'
            & $pythonPath -m pytest tests -q
        }
    }
    if ($LASTEXITCODE -ne 0) { throw "命令失败，退出码 $LASTEXITCODE" }
} finally { Pop-Location }

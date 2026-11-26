param([ValidateSet('check', 'init', 'serve')][string]$Action = 'serve')
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
& (Join-Path $projectRoot '.venv/Scripts/python.exe') -u (Join-Path $PSScriptRoot 'original.py') $Action
if ($LASTEXITCODE -ne 0) { throw "原项目命令失败：$LASTEXITCODE" }

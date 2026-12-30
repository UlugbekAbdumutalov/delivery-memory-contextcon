param([string]$Python='py')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
& $Python -m venv .venv
if ($LASTEXITCODE -ne 0) { throw 'Python 3.12+ is required. Pass -Python with the full interpreter path.' }
& '.\.venv\Scripts\python.exe' -m pip install -r apps/api/requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency install failed.' }
npm ci
if ($LASTEXITCODE -ne 0) { throw 'Node dependency install failed.' }
if (-not (Test-Path -LiteralPath '.env')) {
  $secret=[Convert]::ToBase64String([System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48))
  $template=[IO.File]::ReadAllText((Join-Path (Get-Location) '.env.example'))
  [IO.File]::WriteAllText((Join-Path (Get-Location) '.env'),$template.Replace('replace-with-a-long-random-local-value',$secret))
}
Write-Output 'Installed locally. Set DATABASE_URL in .env, then run npm run db:migrate and npm run db:seed-demo.'

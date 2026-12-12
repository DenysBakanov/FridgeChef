param(
  [string]$Password
)

$ErrorActionPreference = "Stop"
$psql = "C:\Program Files\PostgreSQL\19\bin\psql.exe"
if (-not (Test-Path $psql)) {
  throw "psql.exe not found at $psql. Ensure PostgreSQL 19 is installed or add psql to PATH."
}

if (-not $Password) {
  if ($env:PGPASSWORD) {
    $Password = $env:PGPASSWORD
  } else {
    $sec = Read-Host "Enter PostgreSQL password for user 'postgres'" -AsSecureString
    $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec)
    $Password = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
  }
}

$env:PGPASSWORD = $Password

Write-Host "1. Creating database fridge_chef_b (if not exists)..."
$exists = (& $psql -U postgres -h localhost -p 5432 -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='fridge_chef_b';")
if ($LASTEXITCODE -ne 0) {
  throw "Failed to connect to PostgreSQL on localhost:5432. Check your password."
}
if (($exists -join "").Trim() -ne "1") {
  & $psql -U postgres -h localhost -p 5432 -d postgres -c "CREATE DATABASE fridge_chef_b;"
  if ($LASTEXITCODE -ne 0) { throw "Failed to create database fridge_chef_b" }
} else {
  Write-Host "   Database fridge_chef_b already exists."
}

$envPath = Join-Path $PSScriptRoot "backend\.env"
$encodedPwd = [uri]::EscapeDataString($Password)
$envContent = @"
DATABASE_URL=postgresql+psycopg://postgres:$encodedPwd@localhost:5432/fridge_chef_b
JWT_SECRET=fridgechef_b_dev_jwt_secret_change_in_prod
JWT_EXPIRE_HOURS=24
PORT=8000
"@
[System.IO.File]::WriteAllText($envPath, $envContent, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "2. Updated backend\.env"

$venvPython = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"
Push-Location (Join-Path $PSScriptRoot "backend")
try {
  Write-Host "3. Applying PostgreSQL schema DDL, trigger, and view (sql\schema.sql)..."
  & $psql -U postgres -h localhost -p 5432 -d fridge_chef_b -v ON_ERROR_STOP=1 -f "sql\schema.sql"
  if ($LASTEXITCODE -ne 0) { throw "Schema DDL failed" }

  Write-Host "4. Seeding database (25 recipes + demo user)..."
  & $venvPython seed.py
  if ($LASTEXITCODE -ne 0) { throw "seed.py failed" }
} finally {
  Pop-Location
}

Write-Host "Done! Start Project B with: cd backend; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Write-Host "Then open http://localhost:8000 (API docs at http://localhost:8000/docs)"

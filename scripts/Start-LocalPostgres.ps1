$ErrorActionPreference = 'Stop'
$project = Split-Path $PSScriptRoot
$runtime = Join-Path $project 'runtime'
[IO.Directory]::CreateDirectory($runtime) | Out-Null
$pgCommand = Get-Command initdb.exe -ErrorAction SilentlyContinue
if ($pgCommand) { $bin = Split-Path $pgCommand.Source }
else { $bin = (Get-ChildItem "$env:ProgramFiles/PostgreSQL/*/bin/initdb.exe" | Sort-Object FullName -Descending | Select-Object -First 1).DirectoryName }
if (!$bin) { throw 'Install PostgreSQL or use Docker Compose.' }
$data = Join-Path $runtime 'postgres-data'
$passfile = Join-Path $runtime 'database-password'
if (!(Test-Path $passfile)) { [IO.File]::WriteAllText($passfile, [Guid]::NewGuid().ToString('N')) }
$password = [IO.File]::ReadAllText($passfile).Trim()
if (!(Test-Path (Join-Path $data 'PG_VERSION'))) {
    & "$bin/initdb.exe" -D $data -U relay -A scram-sha-256 --encoding=UTF8 --locale=C --pwfile=$passfile
    if ($LASTEXITCODE) { throw 'Database initialization failed.' }
}
& "$bin/pg_ctl.exe" status -D $data | Out-Null
if ($LASTEXITCODE) {
    & "$bin/pg_ctl.exe" start -w -D $data -l (Join-Path $runtime 'postgres.log') -o '-p 55432 -h 127.0.0.1'
    if ($LASTEXITCODE) { throw 'Could not start local PostgreSQL. Inspect runtime/postgres.log.' }
}
$env:PGPASSWORD = $password
try {
    $exists = & "$bin/psql.exe" -h 127.0.0.1 -p 55432 -U relay -d postgres -Atc "SELECT 1 FROM pg_database WHERE datname='relay'"
    if ($LASTEXITCODE) { throw 'Could not connect to the project database.' }
    if ($exists -ne '1') {
        & "$bin/createdb.exe" -h 127.0.0.1 -p 55432 -U relay relay
        if ($LASTEXITCODE) { throw 'Could not create the project database.' }
    }
} finally { Remove-Item Env:PGPASSWORD }
$env:DATABASE_URL = "postgresql+psycopg://relay:$password@127.0.0.1:55432/relay"


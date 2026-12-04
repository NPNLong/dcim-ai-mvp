param(
    [ValidateSet('start','stop','status','logs','backup','restore','test')]
    [string]$Action = 'start',
    [string]$Dump = '.local/db.dump'
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot

function Compose {
    & docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose failed (exit $LASTEXITCODE)." }
}

switch ($Action) {
    'start' {
        if (!(Test-Path -LiteralPath 'netbox-core/netbox/manage.py')) {
            git submodule update --init --recursive
            if ($LASTEXITCODE -ne 0) { throw 'Could not fetch the pinned NetBox source.' }
        }
        $image = & docker image ls -q dcim-netbox:4.4.10
        if ($LASTEXITCODE -ne 0) { throw 'Start Docker Desktop and retry.' }
        if (!$image) { Compose build web }
        Compose up -d --no-build
        Compose ps -a
        Write-Host 'Open the published web port at /plugins/dcim-assistant/. The model may still be downloading.'
        Write-Host 'Login: demo. Local password file: .local/demo-password.txt'
    }
    'stop' { Compose stop }
    'status' { Compose ps -a }
    'logs' { Compose logs --tail 100 -f web worker ollama model }
    'backup' {
        $name = 'netbox-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.dump'
        $dir = Join-Path $PSScriptRoot '.local/backups'
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $file = Join-Path $dir $name
        if (Test-Path -LiteralPath $file) { throw 'Backup already exists.' }
        Compose exec -T db pg_dump -U netbox -d netbox_lab -Fc --no-owner --no-acl -f "/tmp/$name"
        try {
            Compose exec -T db pg_restore --list "/tmp/$name" | Out-Null
            Compose cp "db:/tmp/$name" $file
            Get-FileHash -LiteralPath $file
            Write-Host 'Database only. Back up .local/auth, .local/demo-password.txt and .local/media separately.'
        } finally {
            Compose exec -T db unlink "/tmp/$name"
        }
    }
    'restore' {
        $file = (Resolve-Path -LiteralPath $Dump).Path
        if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw 'Expected a PostgreSQL dump file.' }
        Compose up -d --wait db
        $tables = Compose exec -T db psql -X -U netbox -d netbox_lab -Atc "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"
        if ("$tables".Trim() -ne '0') { throw 'Restore requires an empty database. Existing tables have been left intact.' }
        $tmp = '/tmp/' + [guid]::NewGuid().ToString() + '.dump'
        Compose cp $file "db:$tmp"
        try {
            Compose exec -T db pg_restore -U netbox -d netbox_lab --no-owner --no-acl --single-transaction --exit-on-error $tmp
        } finally {
            Compose exec -T db unlink $tmp
        }
        Write-Host 'Restore completed. Start the stack with .\netbox.ps1 start.'
    }
    'test' {
        Compose exec -T web python manage.py check
        Compose exec -T web python manage.py test dcim_assistant.tests --noinput
        Compose exec -T web sh -c 'python manage.py shell < /opt/experiments/live_chat.py'
    }
}

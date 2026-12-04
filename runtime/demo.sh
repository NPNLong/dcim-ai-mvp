#!/usr/bin/env bash
# Ubuntu 24.04 or WSL2. Run as an unprivileged user.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
export DCIM_LAB="${DCIM_LAB:-$HOME/.local/share/dcim-assistant-lab}"
L=$DCIM_LAB
[[ $L = /* && $L != *" "* && ${#L} -lt 80 && $EUID != 0 ]] || { echo 'Use a short absolute Linux directory without spaces, as a regular user.' >&2; exit 1; }
mkdir -p "$L"
[[ -O $L && ! -L $L && $(stat -c %a "$L") = 700 ]] || { echo 'Use a private directory owned by this user (mode 700).' >&2; exit 1; }
cd "$L"
export PATH="$L/venv/bin:$L/pkg/usr/lib/postgresql/16/bin:$L/pkg/usr/bin:$PATH"
export LD_LIBRARY_PATH="$L/pkg/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONPATH="$here" NETBOX_CONFIGURATION=lab_config
export PGHOST="$L" PGPORT=55441 PGUSER="$(id -un)"
unset PGSERVICE PGDATABASE
manage() { "$L/venv/bin/python" "$L/netbox/netbox/manage.py" "$@"; }
infra() {
  if ! pg_ctl -D pg status >/dev/null; then
    pg_ctl -D pg -l "$L/postgres.log" -o "-p 55441 -k $L -h '' -c jit=off" -w start
  fi
  if ! REDISCLI_AUTH="$(cat redis.key)" redis-cli -h 127.0.0.1 -p 56441 ping 2>/dev/null | grep -qx PONG; then
    redis-server "$L/redis.conf"
    sleep 1
    REDISCLI_AUTH="$(cat redis.key)" redis-cli -h 127.0.0.1 -p 56441 ping | grep -qx PONG
  fi
}
case "${1:-help}" in
 setup)
  if [[ ! -d netbox/.git ]]; then
    git clone --depth 1 --branch v4.4.10 https://github.com/netbox-community/netbox.git netbox
  fi
  test "$(git -C netbox rev-parse HEAD)" = fa8a9ef9de35b349d3ecd3c25ef98ba08a0a67c3
  if [[ ! -x pkg/usr/lib/postgresql/16/bin/postgres ]]; then
    mkdir -p debs
    (cd debs && apt download postgresql-16 postgresql-client-16 redis-tools redis-server libpq5 libjemalloc2 liblzf1 liblua5.1-0 libxml2 libxslt1.1 libhiredis1.1.0 libzip4t64)
    for f in debs/*.deb; do dpkg-deb -x "$f" pkg; done
  fi
  [[ -x venv/bin/python ]] || /usr/bin/python3 -m venv venv
  sed 's/psycopg\[c,pool\]/psycopg[binary,pool]/' netbox/requirements.txt > requirements-lab.txt
  python -m pip install -r requirements-lab.txt -e "$here/../plugin"
  for f in django.key redis.key demo-password.txt; do
    [[ -s $f ]] || python -c 'import secrets; print(secrets.token_urlsafe(48))' > "$f"
  done
  printf 'bind 127.0.0.1\nport 56441\nrequirepass %s\ndaemonize yes\npidfile %s/redis.pid\nlogfile %s/redis.log\ndir %s\n' "$(cat redis.key)" "$L" "$L" "$L" > redis.conf
  [[ -f pg/PG_VERSION ]] || initdb -D pg --auth-local=peer --auth-host=reject --encoding=UTF8 --locale=C.UTF-8
  infra
  if ! psql -d postgres -Atc "SELECT datname FROM pg_database WHERE datname='netbox_lab'" | grep -qx netbox_lab; then createdb netbox_lab; fi
  manage migrate --noinput
  manage collectstatic --noinput
  manage seed_dcim_assistant
  manage shell < "$here/account.py"
  manage check
  echo "Login: demo. Private password file: $L/demo-password.txt"
  ;;
 serve)
  infra
  if [[ -s web.pid ]] && kill -0 "$(cat web.pid)" 2>/dev/null; then
    echo 'The lab server is already running. Use stop before restarting it.' >&2
    exit 1
  fi
  echo "$$" > web.pid
  exec "$L/venv/bin/python" "$L/netbox/netbox/manage.py" runserver --noreload --insecure 127.0.0.1:18080 ;;
 manage) shift; infra; manage "$@" ;;
 stop)
  if [[ -s web.pid ]]; then
    pid=$(cat web.pid)
    if [[ $pid =~ ^[0-9]+$ && -r /proc/$pid/cmdline ]] &&
       grep -aFq "$L/netbox/netbox/manage.py" "/proc/$pid/cmdline" &&
       grep -aFq '127.0.0.1:18080' "/proc/$pid/cmdline"; then
      kill -TERM "$pid"
    fi
    : > web.pid
  fi
  REDISCLI_AUTH="$(cat redis.key)" redis-cli -h 127.0.0.1 -p 56441 shutdown || true
  if pg_ctl -D pg status >/dev/null; then pg_ctl -D pg -m fast -w stop; fi ;;
 *) echo 'Usage: bash runtime/demo.sh setup | serve | manage <arguments> | stop' ;;
esac

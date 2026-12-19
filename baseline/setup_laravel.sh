#!/usr/bin/env bash
set -euo pipefail
APP=${1:-/root/baseline/laravel-app}
SRC=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$APP/app/Http/Controllers" "$APP/app/Http/Middleware" "$APP/resources/views/baseline" "$APP/storage/app/pagecache"
cp "$SRC/RecordController.php" "$APP/app/Http/Controllers/RecordController.php"
cp "$SRC/FullPageCache.php" "$APP/app/Http/Middleware/FullPageCache.php"
cp "$SRC/record.blade.php" "$APP/resources/views/baseline/record.blade.php"
cp "$SRC/web.php" "$APP/routes/web.php"
python3 - "$APP/app/Http/Kernel.php" <<'PY'
import sys,re
p=sys.argv[1]; s=open(p).read()
if 'FullPageCache' not in s:
    s=s.replace("protected $middleware = [", "protected $middleware = [\n        \\App\\Http\\Middleware\\FullPageCache::class,")
    open(p,'w').write(s)
PY
# ensure storage writable and app key exists
chmod -R 0775 "$APP/storage" "$APP/bootstrap/cache"
if ! grep -q '^APP_KEY=base64:' "$APP/.env" 2>/dev/null; then php "$APP/artisan" key:generate --force; fi
php "$APP/artisan" optimize:clear >/dev/null 2>&1 || true

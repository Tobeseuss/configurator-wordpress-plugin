#!/usr/bin/env bash
# ساخت Release گیت‌هاب برای Configrator.
# استفاده: tools/release.sh <version> "<عنوان>" <فایل-یادداشت.md>
# پیش‌نیاز: توکن در tools/github-token.txt، تغییرات کامیت و پوش شده باشند.
# خروجی: configrator-vX.zip (پلاگین) + configurator-app-vX.zip (برنامه + مستندات) — اصل ۸.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?version مثل 0.6.0}"
TITLE="${2:-Configrator v$VERSION}"
NOTES_FILE="${3:-/dev/null}"
TOKEN=$(cat tools/github-token.txt | tr -d '\r\n')
REPO="Tobeseuss/configurator-wordpress-plugin"

# ۱) ساخت zip پلاگین (با پایتون — zip بومی در Git Bash موجود نیست)
rm -f "configrator-v${VERSION}.zip"
python -m zipfile -c "configrator-v${VERSION}.zip" configrator/

# ۲) ساخت zip برنامه دسکتاپ + مستنداتش (اصل ۸ — بدون کش‌ها و پوشه‌های موقت تست)
rm -f "configurator-app-v${VERSION}.zip"
python - "$VERSION" "configurator-app-v${VERSION}.zip" "configurator-app" <<'PYEOF'
import os, sys, zipfile
version, out, src = sys.argv[1], sys.argv[2], sys.argv[3]
skip_dirs = {"__pycache__", "_tmp_storage", "_tmp_storage_migrate", "_tmp_license", "_tmp_native13", ".pytest_cache", "work"}
skip_ext = (".pyc", ".pyo")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            if f.endswith(skip_ext):
                continue
            p = os.path.join(root, f)
            z.write(p, p)
print("app zip ok")
PYEOF

# ۳) ساخت zip ایجنت پل توسعه (اصول ۹ — runtime توکن/لاگ/state هرگز داخل zip نمی‌رود)
rm -f "configurator-agent-v${VERSION}.zip"
python - "$VERSION" "configurator-agent-v${VERSION}.zip" "configurator-agent" <<'PYEOF'
import os, sys, zipfile
version, out, src = sys.argv[1], sys.argv[2], sys.argv[3]
skip_dirs = {"__pycache__", "work", ".pytest_cache"}
skip_files = {"agent.json", "agent_state.json", "agent_runtime.json", "agent.log", "_tmp_storage"}
skip_ext = (".pyc", ".pyo")
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for f in files:
            if f.endswith(skip_ext) or f in skip_files:
                continue
            p = os.path.join(root, f)
            z.write(p, p)
print("agent zip ok")
PYEOF

# ۴) ساخت release (payload در فایل — نقل‌قول مستقیم متن فارسی در bash خطا می‌دهد)
python - "$VERSION" "$TITLE" "$NOTES_FILE" <<'PYEOF'
import json, sys
version, title, notes_file = sys.argv[1], sys.argv[2], sys.argv[3]
notes = open(notes_file, encoding="utf-8").read() if notes_file != "/dev/null" else ""
payload = {"tag_name": f"v{version}", "target_commitish": "main", "name": title, "body": notes, "draft": False, "prerelease": False}
open("tools/release-payload.json", "w", encoding="utf-8").write(json.dumps(payload, ensure_ascii=False))
PYEOF
RESP=$(curl -s -X POST -H "Authorization: Bearer ${TOKEN}" -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/${REPO}/releases" -d @tools/release-payload.json)
rm -f tools/release-payload.json
RELEASE_ID=$(echo "$RESP" | grep -oE '"id": [0-9]+' | head -1 | grep -oE '[0-9]+')
if [ -z "$RELEASE_ID" ]; then
  echo "release create failed:"; echo "$RESP" | head -5; exit 1
fi
echo "release id: ${RELEASE_ID}"

# ۵) آپلود هر سه zip به release
for ASSET in "configrator-v${VERSION}.zip" "configurator-app-v${VERSION}.zip" "configurator-agent-v${VERSION}.zip"; do
  UPLOAD_URL="https://uploads.github.com/repos/${REPO}/releases/${RELEASE_ID}/assets?name=${ASSET}"
  curl -s -X POST -H "Authorization: Bearer ${TOKEN}" -H "Content-Type: application/zip" \
    --data-binary "@${ASSET}" "$UPLOAD_URL" | grep -oE '"(name|state)": *"[^"]*"' | head -2
done

echo "done: https://github.com/${REPO}/releases/tag/v${VERSION}"

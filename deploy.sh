#!/usr/bin/env bash
set -e
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Pulse Agent Deploy ==="

# 1. Venv
python3 -m venv .venv
.venv/bin/pip install --quiet -r requirements.txt
echo "[deploy] Dependencies installed"

# 2. Workspace
mkdir -p workspace

# 3. Clone git-agents-sync if not already present
if [ ! -d "workspace/git-agents-sync/.git" ]; then
  NOVA_URL=$(grep NOVA_QUEUE_REPO_URL .env | cut -d'=' -f2- | tr -d '"' | tr -d "'")
  if [ -n "$NOVA_URL" ]; then
    git clone "$NOVA_URL" workspace/git-agents-sync
    echo "[deploy] git-agents-sync cloned"
  else
    echo "[deploy] WARNING: NOVA_QUEUE_REPO_URL not set — git-agents-sync not cloned"
  fi
else
  echo "[deploy] git-agents-sync already present, skipping clone"
fi

# 4. Git identity for commits
git config --global user.name "Pulse Agent" 2>/dev/null || true
git config --global user.email "pulse@localhost" 2>/dev/null || true

# 5. Install systemd service (replaces hardcoded path with actual path)
SERVICE_DEST="/etc/systemd/system/pulse-bot.service"
sed "s|/home/otto/pulse-agent|$SCRIPT_DIR|g" pulse-bot.service | sudo tee "$SERVICE_DEST" > /dev/null
sudo systemctl daemon-reload
sudo systemctl enable pulse-bot
sudo systemctl start pulse-bot

echo ""
echo "=== Deploy complete ==="
echo "Status:  sudo systemctl status pulse-bot"
echo "Logs:    journalctl -u pulse-bot -f"

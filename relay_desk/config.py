"""Where everything lives, on macOS, Linux and Windows.

- HOME: Relay Desk's own folder on this laptop (~/.relay-desk, or %LOCALAPPDATA%\\RelayDesk on Windows; RELAY_DESK_HOME
  wins). It holds the working copy of your orders, the checkout of the encrypted data branch, and the gig repo.
- GIG: the smtp-relay-gig repo (the delivery tool and every text the app sends), fetched by the app itself;
  RELAY_DESK_GIG points at another checkout (development, tests).
"""
import os
import sys
from pathlib import Path


def _home() -> Path:
    if os.environ.get("RELAY_DESK_HOME"):
        return Path(os.environ["RELAY_DESK_HOME"])
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "RelayDesk"
    return Path.home() / ".relay-desk"


HOME = _home()
ORDERS = HOME / "orders"          # plain working copy (this laptop only)
DATA = HOME / "data"              # checkout of the smtp-relay-desk-data branch (encrypted)
SETTINGS = HOME / "settings.json"  # GitHub user, device id and name; never a secret

GITHUB_OWNER = os.environ.get("RELAY_DESK_OWNER", "furkanpeker485")
APP_REPO = "smtp-relay-desk"
DATA_BRANCH = "smtp-relay-desk-data"
GIG_REPO = "smtp-relay-gig"

REPO = Path(os.environ.get("RELAY_DESK_GIG") or HOME / "gig")
FIVERR = REPO / "Fiverr"
UPWORK = REPO / "Upwork"
TOOL = FIVERR / "02_Teslimat_Kitleri" / "smtp-relay-cli" / "smtp-relay"
MESSAGES = FIVERR / "03_Rehberler" / "Musteri_Mesajlari.md"
RUNBOOK = FIVERR / "03_Rehberler" / "Runbook_Sablonu.md"
RUNBOOK_CSS = FIVERR / "03_Rehberler" / "kaynak" / "runbook.css"
RUNBOOK_FIGURES = FIVERR / "03_Rehberler" / "kaynak" / "runbook_figures.py"  # the diagrams, filled per client
FIVERR_OFFER = FIVERR / "ozel_teklif_bakim.md"
UPWORK_OFFER = UPWORK / "ozel_teklif_bakim.md"
MATRIX = UPWORK / "hosting_port25_matrisi.md"
WARMUP = UPWORK / "teslim_ekleri" / "isinma_plani.md"
UPWORK_NOTE = UPWORK / "teslim_ekleri" / "teslim_notu.md"
DECLINE = UPWORK / "musteri_tarama.md"

SSH_DIR = Path.home() / ".ssh"
SSH_KEY = SSH_DIR / "id_ed25519"


def pubkey() -> str:
    for name in ("id_ed25519.pub", "id_ecdsa.pub", "id_rsa.pub"):
        p = SSH_DIR / name
        if p.exists():
            return p.read_text(encoding="utf-8").strip()
    return ""

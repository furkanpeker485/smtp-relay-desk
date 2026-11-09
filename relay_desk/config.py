"""Where everything lives, on macOS, Linux and Windows.

- HOME: Relay Desk's own folder on this laptop (~/.relay-desk, or %LOCALAPPDATA%\\RelayDesk on Windows; RELAY_DESK_HOME
  wins). It holds the working copy of your orders, the checkout of the encrypted data branch, and the gig repo.
- GIG: the smtp-relay-gig repo (every service of the freelance work, Upwork and Fiverr kept apart), fetched by the app
  itself; RELAY_DESK_GIG points at another checkout (development, tests). This app reads only its service's folder,
  "1. SMTP Relay": Tools/ (what every order uses: the delivery tool, the runbook template, the port-25 matrix) and, for
  each order, its own platform's folder, Upwork/ or Fiverr/, never the other.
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
SERVICE = REPO / "1. SMTP Relay"
TOOLS = SERVICE / "Tools"
TOOL = TOOLS / "smtp-relay-cli" / "smtp-relay"
RUNBOOK = TOOLS / "Rehberler" / "Runbook_Sablonu.md"
RUNBOOK_CSS = TOOLS / "Rehberler" / "kaynak" / "runbook.css"
RUNBOOK_FIGURES = TOOLS / "Rehberler" / "kaynak" / "runbook_figures.py"  # the diagrams, filled per client
MATRIX = TOOLS / "hosting_port25_matrisi.md"  # provider facts every screening uses
UPWORK = SERVICE / "Upwork"
FIVERR = SERVICE / "Fiverr"
WARMUP = UPWORK / "teslim_ekleri" / "isinma_plani.md"
UPWORK_NOTE = UPWORK / "teslim_ekleri" / "teslim_notu.md"
PLATFORMS = {"upwork": UPWORK, "fiverr": FIVERR}


def platform_dir(platform: str) -> Path:
    """The order's own platform folder: Upwork/ for an Upwork order, Fiverr/ for a Fiverr one, nothing else."""
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform '{platform}': upwork or fiverr.")
    return PLATFORMS[platform]


def messages_file(platform: str) -> Path:
    return platform_dir(platform) / "Musteri_Mesajlari.md"


def offer_file(platform: str) -> Path:
    return platform_dir(platform) / "ozel_teklif_bakim.md"


def decline(platform: str):
    """(file, heading) of the polite decline in the platform's own words."""
    return (UPWORK / "musteri_tarama.md", "Reddederken") if platform == "upwork" else \
        (messages_file("fiverr"), "Reddederken")


SSH_DIR = Path.home() / ".ssh"
SSH_KEY = SSH_DIR / "id_ed25519"


def pubkey() -> str:
    for name in ("id_ed25519.pub", "id_ecdsa.pub", "id_rsa.pub"):
        p = SSH_DIR / name
        if p.exists():
            return p.read_text(encoding="utf-8").strip()
    return ""

"""Constants and defaults."""

GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
AUTHORITY = "https://login.microsoftonline.com/consumers"
SCOPES = ["Files.ReadWrite.All", "User.Read", "offline_access"]

TOKEN_CACHE_DIR = "~/.photo-dedup"
TOKEN_CACHE_FILE = "token_cache.bin"

DEFAULT_TRASH_FOLDER = "_Duplicates"
DEFAULT_PHASH_THRESHOLD = 10
PAGE_SIZE = 200

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".bmp",
    ".tiff", ".tif", ".webp", ".heic", ".heif",
}

MAX_RETRIES = 5
INITIAL_BACKOFF = 1.0  # seconds

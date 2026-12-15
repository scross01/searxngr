from .__version__ import __version__

SAMPLE_SEARXNG_URL = "https://searxng.example.com"
RESULT_COUNT = 10
SAFE_SEARCH = "strict"
ENGINES = None
EXPAND = False
CONFIG_FILE = "config.ini"
HTTP_METHOD = "GET"
HTTP_TIMEOUT = 30.0
USER_AGENT = f"searxngr/{__version__}"

MAX_CONTENT_WORDS = 128
PREFERENCES_URL_PATH = "/preferences"
RETRIES_DEFAULT = 2
RETRIES_MAX = 5

SAFE_SEARCH_OPTIONS = {
    "none": "0",
    "moderate": "1",
    "strict": "2",
}

URL_HANDLER = {
    "Darwin": "open",
    "Linux": "xdg-open",
    "Windows": "explorer",
}

SECONDARY_URL_HANDLER = None

TIME_RANGE_OPTIONS = ["day", "week", "month", "year"]
TIME_RANGE_SHORT_TO_LONG = {"d": "day", "w": "week", "m": "month", "y": "year"}

SEARXNG_CATEGORIES = [
    "general",
    "news",
    "videos",
    "images",
    "music",
    "map",
    "science",
    "it",
    "files",
    "social+media",
]

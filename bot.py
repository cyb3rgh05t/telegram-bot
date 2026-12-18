import asyncio
import functools
import html
import re
import json
import os
import sqlite3
import logging
import aiohttp
import telegram.error
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlite3 import Error
from telegram.constants import ChatAction
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    CallbackQueryHandler,
    ContextTypes,
)
import sys
import threading
import uvicorn
from colorama import Fore, Style, init

# Initialize colorama for Windows support
init(autoreset=True)

# Configurations
CONFIG_DIR = "config"
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DATABASE_DIR = "database"
DATABASE_FILE = os.path.join(DATABASE_DIR, "group_data.db")

# Logs directory
LOGS_DIR = "logs"

# Check if config.json is present
if not os.path.isfile(CONFIG_FILE):
    print(
        f"ERROR: '{CONFIG_FILE}' not found. Please create the configuration file before starting the bot."
    )
    sys.exit(1)  # Exit with status code 1


# Function to redact sensitive information like tokens and API keys
def redact_sensitive_info(value, visible_chars=4):
    if isinstance(value, str) and len(value) > visible_chars * 2:
        return f"{value[:visible_chars]}{'*' * (len(value) - visible_chars * 2)}{value[-visible_chars:]}"
    return value


# Load the config file
with open(CONFIG_FILE, "r") as config_file:
    config = json.load(config_file)

# BOT
TOKEN = config.get("bot").get("TOKEN")
TIMEZONE = config.get("bot").get("TIMEZONE", "Europe/Berlin")
LOG_LEVEL = config.get("bot").get("LOG_LEVEL", "INFO").upper()
# WELCOME: read at send time from config["welcome"] (see send_welcome)
# NIGHTMODE
NIGHTMODE_START = config.get("nightmode").get("NIGHTMODE_START")
NIGHTMODE_END = config.get("nightmode").get("NIGHTMODE_END")
# TMDB
TMDB_API_KEY = config.get("tmdb").get("API_KEY")
DEFAULT_LANGUAGE = config.get("tmdb").get("DEFAULT_LANGUAGE")
# SONARR
SONARR_URL = config.get("sonarr").get("URL")
SONARR_API_KEY = config.get("sonarr").get("API_KEY")
SONARR_QUALITY_PROFILE_NAME = config.get("sonarr").get("QUALITY_PROFILE_NAME")
SONARR_ROOT_FOLDER_PATH = config.get("sonarr").get("ROOT_FOLDER_PATH")
# RADARR
RADARR_URL = config.get("radarr").get("URL")
RADARR_API_KEY = config.get("radarr").get("API_KEY")
RADARR_QUALITY_PROFILE_NAME = config.get("radarr").get("QUALITY_PROFILE_NAME")
RADARR_ROOT_FOLDER_PATH = config.get("radarr").get("ROOT_FOLDER_PATH")
# COMMANDS
START_COMMAND = config.get("commands").get("START", "start")
WELCOME_COMMAND = config.get("commands").get("WELCOME", "welcome")
NIGHT_MODE_ENABLE_COMMAND = config.get("commands").get(
    "NIGHT_MODE_ENABLE", "enable_night_mode"
)
NIGHT_MODE_DISABLE_COMMAND = config.get("commands").get(
    "NIGHT_MODE_DISABLE", "disable_night_mode"
)
TMDB_LANGUAGE_COMMAND = config.get("commands").get("TMDB_LANGUAGE", "set_language")
SET_GROUP_ID_COMMAND = config.get("commands").get("SET_GROUP_ID", "set_group_id")
HELP_COMMAND = config.get("commands").get("HELP", "help")
SEARCH_COMMAND = config.get("commands").get("SEARCH", "search")
# TOPICS
TOPICS = config.get("topics", {})
# WEB UI
WEB_ENABLED = config.get("web", {}).get("ENABLED", False)
WEB_HOST = config.get("web", {}).get("HOST", "0.0.0.0")
WEB_PORT = int(os.environ.get("WEB_PORT", config.get("web", {}).get("PORT", 8000)))


# Custom colored formatter
class ColoredFormatter(logging.Formatter):
    """Custom formatter with colors for different log levels"""

    COLORS = {
        "DEBUG": Fore.GREEN,
        "INFO": Fore.BLUE,
        "WARNING": Fore.YELLOW,
        "ERROR": Fore.RED,
        "CRITICAL": Fore.RED + Style.BRIGHT,
    }

    def format(self, record):
        # Get the color for this log level
        log_color = self.COLORS.get(record.levelname, "")
        # Format the level name with color
        record.levelname = f"{log_color}{record.levelname}{Style.RESET_ALL}"
        return super().format(record)


# Configure the bot logger
logger = logging.getLogger("bot")

# Configure APScheduler logger to suppress INFO logs
apscheduler_logger = logging.getLogger("apscheduler")
apscheduler_logger.setLevel(
    logging.WARNING
)  # Set it to WARNING or ERROR to suppress INFO logs

# Create handlers with colored formatter
# Use sys.stdout with UTF-8 encoding to support Unicode characters on Windows
console_handler = logging.StreamHandler(
    stream=open(
        sys.stdout.fileno(), mode="w", encoding="utf-8", buffering=1, closefd=False
    )
)
console_handler.setFormatter(
    ColoredFormatter(
        fmt="[%(asctime)s] [%(levelname)s]   %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
)

# File handler without colors (UTF-8 encoding)
file_handler = logging.FileHandler(os.path.join(LOGS_DIR, "bot.log"), encoding="utf-8")
file_handler.setFormatter(
    logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s]   %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
)


# Never write secrets (bot token, API keys) to the logs, e.g. inside request URLs
class SecretRedactingFilter(logging.Filter):
    def __init__(self, secrets):
        super().__init__()
        self.secrets = [s for s in secrets if isinstance(s, str) and len(s) >= 8]

    def filter(self, record):
        if self.secrets:
            message = record.getMessage()
            redacted = message
            for secret in self.secrets:
                redacted = redacted.replace(secret, redact_sensitive_info(secret))
            if redacted != message:
                record.msg, record.args = redacted, ()
        return True


_secret_filter = SecretRedactingFilter(
    [
        TOKEN,
        TMDB_API_KEY,
        SONARR_API_KEY,
        RADARR_API_KEY,
        config.get("web", {}).get("PASSWORD"),
        config.get("web", {}).get("SECRET_KEY"),
    ]
)
for _handler in (console_handler, file_handler):
    _handler.addFilter(_secret_filter)

# httpx logs every Telegram request (incl. the token in the URL) at INFO level
for _noisy_logger in ("httpx", "httpcore"):
    logging.getLogger(_noisy_logger).setLevel(logging.WARNING)

# Configure root logger
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    handlers=[console_handler, file_handler],
)

# Create an asyncio lock for sequential logging
log_lock = asyncio.Lock()

# Global reference for bot application
application = None

# Global reference for bot start time (for uptime calculation)
bot_start_time = None

# Global reference for the group data
GROUP_CHAT_ID = None
LANGUAGE = None

# Global variable to track if night mode is active
night_mode_lock = asyncio.Lock()
task_lock = asyncio.Lock()


# Function to load version and author info from a file
def load_version_info(file_path):
    version_info = {}
    try:
        with open(file_path, "r") as file:
            for line in file:
                key, value = line.strip().split(
                    ": ", 1
                )  # Split on first colon and space
                version_info[key] = value
    except Exception as e:
        logger.error(f"Failed to load VERSION INFO: {e}")
    return version_info


# Function to check and log paths
def check_and_log_paths():
    # Check if config directory exists
    logger.info("Checking Directories.....")
    if not os.path.exists(CONFIG_DIR):
        os.makedirs(CONFIG_DIR)
        logger.info("")
        logger.warning(f"CONFIG directory '{CONFIG_DIR}' not found.")
        logger.info(f"Creating CONFIG directory....")
        logger.info(f"CONFIG directory '{CONFIG_DIR}' created.")
        logger.info("")
    else:
        logger.info(f"CONFIG directory '{CONFIG_DIR}' already exists.")

    # Check if database directory exists
    if not os.path.exists(DATABASE_DIR):
        os.makedirs(DATABASE_DIR)
        logger.info("")
        logger.warning(f"DATABASE directory '{DATABASE_DIR}' not found.")
        logger.info(f"Creating DATABASE directory....")
        logger.info(f"DATABASE directory '{DATABASE_DIR}' created.")
        logger.info("")
    else:
        logger.info(f"DATABASE directory '{DATABASE_DIR}' already exists.")

    # Check if logs directory exists
    if not os.path.exists(LOGS_DIR):
        os.makedirs(LOGS_DIR)
        logger.info(f"LOGS directory '{LOGS_DIR}' created.")
    else:
        logger.info(f"LOGS directory '{LOGS_DIR}' already exists.")

    # Check if database file exists
    if not os.path.exists(DATABASE_FILE):
        logger.warning(
            f"DATABASE FILE '{DATABASE_FILE}' does not exist. It will be created automatically."
        )
    else:
        logger.info(f"DATABASE FILE '{DATABASE_FILE}' already exists.")


# Database initialization
def init_db():
    try:
        if not os.path.exists(DATABASE_DIR):
            os.makedirs(DATABASE_DIR)

        with sqlite3.connect(DATABASE_FILE) as conn:
            cursor = conn.cursor()
            # Create the tables with the timezone column
            cursor.execute(
                """CREATE TABLE IF NOT EXISTS group_data (
                                id INTEGER PRIMARY KEY,
                                group_chat_id INTEGER,
                                group_name TEXT,
                                message_id INTEGER,
                                user_id INTEGER,
                                night_mode_message_id INTEGER,
                                night_mode_active BOOLEAN DEFAULT 0,
                                pause_active BOOLEAN DEFAULT 0,
                                language TEXT,
                                member_count INTEGER DEFAULT 0
                              )"""
            )

            # Add pause_active column if it doesn't exist (for existing databases)
            try:
                cursor.execute(
                    "ALTER TABLE group_data ADD COLUMN pause_active BOOLEAN DEFAULT 0"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists

            # Add member_count column if it doesn't exist (for existing databases)
            try:
                cursor.execute(
                    "ALTER TABLE group_data ADD COLUMN member_count INTEGER DEFAULT 0"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists

            # Add admin_count column if it doesn't exist (for existing databases)
            try:
                cursor.execute(
                    "ALTER TABLE group_data ADD COLUMN admin_count INTEGER DEFAULT 0"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists

            # Add night_mode_enabled column if it doesn't exist (for existing databases)
            # This tracks if the user has ENABLED auto night mode (separate from night_mode_active which tracks current state)
            try:
                cursor.execute(
                    "ALTER TABLE group_data ADD COLUMN night_mode_enabled BOOLEAN DEFAULT 0"
                )
            except sqlite3.OperationalError:
                pass  # Column already exists

            # Create dashboard_cache table for persistent storage
            cursor.execute(
                """CREATE TABLE IF NOT EXISTS dashboard_cache (
                                key TEXT PRIMARY KEY,
                                value INTEGER DEFAULT 0,
                                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                              )"""
            )

            # Get the default language
            default_language = config.get("tmdb", {}).get(
                "DEFAULT_LANGUAGE", "en"
            )  # Provide a fallback default

            # Check if the table is empty and set the default language, group name, and timezone
            cursor.execute("SELECT COUNT(*) FROM group_data")
            count = cursor.fetchone()[0]

            if count == 0:  # Only insert if the table is empty
                cursor.execute(
                    """INSERT INTO group_data (group_chat_id, group_name, language, night_mode_active, pause_active) VALUES (?, ?, ?, ?, ?)""",
                    (None, "Default Group", default_language, False, False),
                )

            conn.commit()
        logger.info("Database initialized.")
    except Error as e:
        logger.error(f"An error occurred: {e}")


# Log all config entries, redacting sensitive information
def log_config_entries(config):
    sensitive_keys = ["TOKEN", "API_KEY", "SECRET", "KEY"]  # Keys to redact
    secret_keys = ["PASSWORD", "PASSWD", "PWD", "SECRET"]  # Never partly shown
    logger.info("Initializing Config:")
    logger.info("Current Config.json settings:")
    for section, entries in config.items():
        if isinstance(entries, dict):
            logger.info(f"Section [{section}]:")
            for key, value in entries.items():
                if any(secret_key in key.upper() for secret_key in secret_keys):
                    value = "********"
                elif any(
                    sensitive_key in key.upper() for sensitive_key in sensitive_keys
                ):
                    value = redact_sensitive_info(value)
                logger.info(f"  → {key}: {value}")
        else:
            logger.info(f"{section}: {entries}")


def configure_bot(TOKEN, TIMEZONE="Europe/Berlin"):
    logger.info("Checking Globals....")
    # Log the successful retrieval of the token with only the first and last 4 characters visible
    if TOKEN:
        redacted_token = redact_sensitive_info(TOKEN)
        logger.info(f"→ TOKEN retrieved: '{redacted_token}'")
    else:
        logger.error(f"Failed to retrieve BOT TOKEN from config. <-----")
        raise ValueError("BOT TOKEN is missing or invalid.")

    # Timezone configuration
    try:
        TIMEZONE_OBJ = ZoneInfo(TIMEZONE)
        logger.info(f"→ TIMEZONE is set to '{TIMEZONE}'.")
    except Exception as e:
        logger.error("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        logger.error(f"Invalid TIMEZONE '{TIMEZONE}' in config.json <-----")
        logger.error("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        logger.info(f"Defaulting TIMEZONE to 'Europe/Berlin'. Error: {e}")
        TIMEZONE_OBJ = ZoneInfo("Europe/Berlin")

    return TIMEZONE_OBJ


# Save group chat ID and language to database (updates the row, keeps other settings)
def save_group_data(group_chat_id, group_name, language):
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT group_chat_id FROM group_data WHERE id=1")
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                "INSERT INTO group_data (id, group_chat_id, group_name, language) VALUES (1, ?, ?, ?)",
                (group_chat_id, group_name, language),
            )
        elif row[0] is not None and row[0] != group_chat_id:
            # A different group: its runtime state must not carry over
            cursor.execute(
                """UPDATE group_data SET group_chat_id = ?, group_name = ?, language = ?,
                   night_mode_message_id = NULL, night_mode_active = 0, pause_active = 0,
                   member_count = 0, admin_count = 0 WHERE id = 1""",
                (group_chat_id, group_name, language),
            )
        else:
            cursor.execute(
                "UPDATE group_data SET group_chat_id = ?, group_name = ?, language = ? WHERE id = 1",
                (group_chat_id, group_name, language),
            )
        conn.commit()


# Update only the stored group name
def update_group_name(group_chat_id, group_name):
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE group_data SET group_name = ? WHERE group_chat_id = ? AND group_name IS NOT ?",
            (group_name, group_chat_id, group_name),
        )
        changed = cursor.rowcount > 0
        conn.commit()
    return changed


# Load group chat ID and language from database
def load_group_data():
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT group_chat_id, language FROM group_data WHERE id=1")
        row = cursor.fetchone()
    if row:
        return row[0], row[1]
    return None, DEFAULT_LANGUAGE


LANGUAGE = DEFAULT_LANGUAGE

# Group ID fixed in config.json (bot.GROUP_CHAT_ID); takes precedence over the database
CONFIG_GROUP_CHAT_ID = None


def parse_config_group_chat_id():
    value = config.get("bot", {}).get("GROUP_CHAT_ID")
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        logger.error(
            f"Invalid bot.GROUP_CHAT_ID '{value}' in config.json (expected a number like -1001234567890). Ignoring it."
        )
        return None


# Telegram user IDs from config.json (bot.ADMIN_IDS) that count as admins in every chat,
# including the private chat with the bot. Accepts a list or "123, 456".
ADMIN_IDS = set()


def parse_admin_ids():
    value = config.get("bot", {}).get("ADMIN_IDS")
    if value is None:
        return set()
    items = value if isinstance(value, list) else re.split(r"[,;\s]+", str(value))
    admin_ids = set()
    for item in items:
        item = str(item).strip()
        if not item:
            continue
        try:
            admin_ids.add(int(item))
        except ValueError:
            logger.error(f"Invalid entry '{item}' in bot.ADMIN_IDS (expected a number). Ignoring it.")
    return admin_ids


# Check group data in database
def initialize_group_data():
    global GROUP_CHAT_ID, LANGUAGE, CONFIG_GROUP_CHAT_ID, ADMIN_IDS
    group_chat_id, language = load_group_data()
    language = language or DEFAULT_LANGUAGE

    ADMIN_IDS = parse_admin_ids()
    logger.info(f"→ ADMIN IDS from config.json: {len(ADMIN_IDS)} configured")

    CONFIG_GROUP_CHAT_ID = parse_config_group_chat_id()
    if CONFIG_GROUP_CHAT_ID is not None:
        if group_chat_id != CONFIG_GROUP_CHAT_ID:
            # The real name is filled in shortly after start by refresh_group_name
            save_group_data(CONFIG_GROUP_CHAT_ID, "Unknown Group", language)
            logger.info(
                f"→ GROUP CHAT ID taken from config.json (bot.GROUP_CHAT_ID): '{CONFIG_GROUP_CHAT_ID}'"
            )
        group_chat_id = CONFIG_GROUP_CHAT_ID

    GROUP_CHAT_ID = group_chat_id  # Only assign the chat ID
    LANGUAGE = language

    if GROUP_CHAT_ID is None:
        logger.info("")
        logger.warning("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        logger.warning("Missing GROUP CHAT ID....")
        logger.warning("GROUP CHAT ID is needed for NIGHT MODE")
        logger.warning(
            "Please set 'bot.GROUP_CHAT_ID' in config.json (or use '/set_group_id') <-----"
        )
        logger.warning("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        logger.info("")
        logger.info(f"→ TMDb LANGUAGE is set to: '{LANGUAGE}'")
    else:
        logger.info(f"→ GROUP CHAT ID is set to: '{GROUP_CHAT_ID}'")
        logger.info(f"→ TMDb LANGUAGE is set to: '{LANGUAGE}'")


# Load group name
def get_group_name(group_chat_id):
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT group_name FROM group_data WHERE group_chat_id = ?",
            (group_chat_id,),
        )
        row = cursor.fetchone()
        return row[0] if row else "Unknown Group"


# Save night mode message ID to database
def update_night_mode_message_id(group_chat_id, message_id):
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """UPDATE group_data SET night_mode_message_id = ? WHERE group_chat_id = ?""",
                (message_id, group_chat_id),
            )
            conn.commit()
            logger.info(
                f"Updated NIGHT MODE MESSAGE ID to {message_id} for GROUP CHAT ID: {group_chat_id}."
            )
        except Exception as e:
            logger.error(
                f"Failed to update NIGHT MODE MESSAGE ID for GROUP CHAT ID: {group_chat_id}. Error: {e}"
            )


def get_night_mode_info(group_chat_id):
    with sqlite3.connect(DATABASE_FILE) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT night_mode_message_id, night_mode_active, night_mode_enabled FROM group_data WHERE group_chat_id = ?",
            (group_chat_id,),
        )
        row = cursor.fetchone()
        if row:
            return row[0], row[1], row[2] if len(row) > 2 else 0
        return None, False, False  # Return None, False, False if not found


# Timezone configuration
try:
    TIMEZONE_OBJ = ZoneInfo(TIMEZONE)
except Exception as e:
    TIMEZONE_OBJ = ZoneInfo("Europe/Berlin")


# Get the current time in the desired timezone
def get_current_time():
    return datetime.now(TIMEZONE_OBJ)


# Avoid issues with special characters in MarkdownV2
# Function to escape special characters for MarkdownV2
def escape_markdown_v2(text):
    escape_chars = r"([_*\[\]()~`>#+\-=|{}.!])"
    return re.sub(escape_chars, r"\\\1", text)


# Convert the rating to a 10-star scale
def rating_to_stars(rating):
    stars = (rating / 10) * 10

    # Determine the number of full stars, half stars, and empty stars
    full_stars = int(stars)  # Full stars
    half_star = 1 if stars - full_stars >= 0.5 else 0  # Half star
    empty_stars = 10 - full_stars - half_star  # Empty stars

    # Build the star emoji string
    star_display = "⭐" * full_stars + "✨" * half_star + "★" * empty_stars
    return star_display


def extract_year_from_input(selected_title):
    # Use regex to find a year in parentheses, even if the parentheses are incomplete
    match = re.search(r"\((\d{4})", selected_title)
    if match:
        # Ensure the closing parenthesis is present and return the title up to the year
        return f"{selected_title[:match.end()]})"
    return selected_title  # If no year is found, return the original title


# Timeout for every outgoing HTTP call, so a hanging TMDb/Sonarr/Radarr request
# can never block the bot (updates are processed sequentially)
HTTP_TIMEOUT = aiohttp.ClientTimeout(total=20)
TMDB_API_BASE = "https://api.themoviedb.org/3"


class TMDbError(Exception):
    """TMDb request failed (message never contains the API key)."""


# Call the TMDb API; params are URL-encoded and the API key is never logged
async def tmdb_get(path, **params):
    params["api_key"] = TMDB_API_KEY
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
        for attempt in range(2):
            async with session.get(
                f"{TMDB_API_BASE}/{path}", params=params
            ) as response:
                if response.status == 429 and attempt == 0:
                    retry_after = min(int(response.headers.get("Retry-After", 1)), 10)
                    logger.warning(
                        f"Rate limited by TMDb. Retrying after {retry_after} seconds."
                    )
                    await asyncio.sleep(retry_after)
                    continue
                if response.status != 200:
                    raise TMDbError(
                        f"TMDb request '{path}' failed: HTTP {response.status}"
                    )
                return await response.json()


def media_display_title(media):
    return media.get("title") or media.get("name") or "Unbekannt"


# Search for a movie or TV show using TMDB API with multiple results handling
async def search_media(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    status_message = None
    try:
        if not context.args:
            await update.message.reply_text(
                "Bitte ergänze den Befehl mit einem Film oder Serien Titel (e.g., /search Inception)."
            )
            return

        title = " ".join(context.args)
        logger.info(f"Searching for media: {title}")

        # Show the typing indicator while the bot is working
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id, action=ChatAction.TYPING
        )
        await asyncio.sleep(
            0.5
        )  # Small delay to make sure the typing action is visible

        # Send a progress message
        status_message = await update.message.reply_text(
            "🔍 Suche nach Ergebnissen, bitte warten...."
        )

        # Actual processing logic (searching media); people are not requestable
        media_data = await tmdb_get("search/multi", query=title, language=LANGUAGE)
        results = [
            media
            for media in media_data.get("results", [])
            if media.get("media_type") in ("movie", "tv")
        ]

        if not results:
            await status_message.edit_text(
                text=f"🛑 Keine Ergebnisse gefunden für <b>{html.escape(title)}</b>. Bitte versuche einen anderen Titel.",
                parse_mode="HTML",
            )
            return

        # If more than one result is found, show a list to the user
        if len(results) > 1:
            keyboard = []
            for media in results:
                release_date = media.get("release_date") or media.get(
                    "first_air_date", ""
                )
                release_year = release_date[:4] if release_date else "N/A"

                # The callback data carries type and TMDb ID, so a click does not
                # depend on in-memory state (lost on restart / other user)
                keyboard.append(
                    [
                        InlineKeyboardButton(
                            f"{media_display_title(media)} ({release_year})",
                            callback_data=f"select_media_{media['media_type']}_{media['id']}",
                        )
                    ]
                )

            reply_markup = InlineKeyboardMarkup(keyboard)

            await status_message.edit_text(
                "Mehrere Ergebnisse gefunden, bitte wähle den richtigen Film oder Serie aus:",
                reply_markup=reply_markup,
            )
            logger.info(f"Media options shown: {len(results)} results")
            return

        # If only one result, continue with displaying details and confirmation
        await handle_media_selection(update, context, results[0])

    except Exception as e:
        logger.error(f"Search for media failed: {type(e).__name__}: {e}")
        error_text = (
            "🛑 Ein HTTP Fehler ist beim laden der Metadaten von TMDB aufgetreten. Bitte versuche es später erneut."
            if isinstance(e, (aiohttp.ClientError, asyncio.TimeoutError, TMDbError))
            else "🛑 Ein unerwarteter Fehler ist aufgetreten. Bitte versuche es später erneut."
        )
        if status_message:
            await status_message.edit_text(error_text)
        elif update.effective_message:
            await update.effective_message.reply_text(error_text)


# Function to fetch additional details of the movie/TV show from TMDb
async def fetch_media_details(media_type, media_id):
    media_details = await tmdb_get(f"{media_type}/{media_id}", language=LANGUAGE)
    logger.info(f"Details fetched successfully for media_id: {media_id}")
    return media_details


# Function to check if the series is already in Sonarr
async def check_series_in_sonarr(series_tvdb_id):
    try:
        async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
            async with session.get(
                f"{SONARR_URL}/api/v3/series", params={"apikey": SONARR_API_KEY}
            ) as response:
                series_list = await response.json()

        for series in series_list:
            if series["tvdbId"] == series_tvdb_id:
                logger.info(
                    f"Series '{series['title']}' already exists in Sonarr (TVDB ID: {series['tvdbId']})"
                )
                return True
        return False

    except aiohttp.ClientError as http_err:
        logger.error(f"HTTP error while checking Sonarr: {http_err}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error while checking Sonarr: {e}")
        return False


# Function to check if the movie is already in Radarr
async def check_movie_in_radarr(movie_tmdb_id):
    try:
        async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
            async with session.get(
                f"{RADARR_URL}/api/v3/movie", params={"apikey": RADARR_API_KEY}
            ) as response:
                movie_list = await response.json()

        for movie in movie_list:
            if movie["tmdbId"] == movie_tmdb_id:
                logger.info(f"Movie '{movie['title']}' already exists in Radarr.")
                return True
        return False

    except aiohttp.ClientError as http_err:
        logger.error(f"HTTP error while checking Radarr: {http_err}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error while checking Radarr: {e}")
        return False


# Function to get quality profile ID by name from Sonarr
async def get_quality_profile_id(sonarr_url, api_key, profile_name):
    try:
        async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
            async with session.get(
                f"{sonarr_url}/api/v3/qualityprofile", params={"apikey": api_key}
            ) as response:
                response.raise_for_status()
                profiles = await response.json()

        for profile in profiles:
            if profile["name"] == profile_name:
                return profile["id"]

        logger.warning(f"Quality profile '{profile_name}' not found in Sonarr.")
        return None

    except aiohttp.ClientResponseError as http_err:
        logger.error(
            f"HTTP error occurred while fetching quality profiles: HTTP {http_err.status}"
        )
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}")
        return None


# Function to add a series to Sonarr
async def add_series_to_sonarr(
    series_name, update: Update, context: ContextTypes.DEFAULT_TYPE
):

    # Show typing indicator while adding the series
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    await asyncio.sleep(0.5)  # Small delay to make sure the typing action is visible

    # Determine where to send the status message (handling both update.message and update.callback_query)
    if update.message:
        status_message = await update.message.reply_text(
            "🎬 Serien Anfrage läuft, bitte warten..."
        )
    else:
        status_message = await update.callback_query.message.reply_text(
            "🎬 Serien Anfrage läuft, bitte warten..."
        )

    # First, get the TMDb ID for the series
    try:
        tmdb_data = await tmdb_get("search/tv", query=series_name)
    except Exception as e:
        logger.error(f"TMDb search failed for series '{series_name}': {e}")
        await status_message.edit_text("🛑 TMDB Suche fehlgeschlagen. Bitte versuche es später erneut.")
        return

    if not tmdb_data["results"]:
        logger.error(f"No TMDb results found for the series '{series_name}'")
        await status_message.edit_text(
            f"🛑 Keine TMDB Ergebnisse für die Serie *{series_name}* gefunden.",
            parse_mode="Markdown",
        )
        return

    # Use the first search result for simplicity
    series_tmdb_id = tmdb_data["results"][0]["id"]

    # Use TMDb ID to get TVDB ID (Sonarr uses TVDB)
    try:
        external_ids_data = await tmdb_get(f"tv/{series_tmdb_id}/external_ids")
    except Exception as e:
        logger.error(f"TMDb external IDs failed for series '{series_name}': {e}")
        await status_message.edit_text("🛑 TMDB Suche fehlgeschlagen. Bitte versuche es später erneut.")
        return

    tvdb_id = external_ids_data.get("tvdb_id")
    if not tvdb_id:
        logger.error(f"No TVDB ID found for the series '{series_name}'")
        await status_message.edit_text(
            f"🛑 Keine TVDB ID für die Serie *{series_name}* gefunden.",
            parse_mode="Markdown",
        )
        return

    # Check if the series is already in Sonarr
    if await check_series_in_sonarr(tvdb_id):
        logger.info(
            f"Series '{series_name}' already exists in Sonarr, skipping addition."
        )
        await status_message.edit_text(
            f"✅ Die Serie *{series_name}* ist bereits bei StreamNet TV vorhanden.",
            parse_mode="Markdown",
        )
        return

    # Proceed with adding the series if it's not found in Sonarr
    quality_profile_id = await get_quality_profile_id(
        SONARR_URL, SONARR_API_KEY, SONARR_QUALITY_PROFILE_NAME
    )
    if quality_profile_id is None:
        logger.error("Quality profile not found in Sonarr.")
        await status_message.edit_text("🛑 Quality Profil in Sonarr nicht gefunden.")
        return

    data = {
        "title": series_name,
        "qualityProfileId": quality_profile_id,
        "rootFolderPath": SONARR_ROOT_FOLDER_PATH,
        "seasonFolder": True,
        "tvdbId": tvdb_id,
        "monitored": True,
        "addOptions": {
            "searchForMissingEpisodes": True  # Attempt to trigger search via addOptions
        },
    }

    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
        async with session.post(
            f"{SONARR_URL}/api/v3/series", json=data, params={"apikey": SONARR_API_KEY}
        ) as response:
            if response.status == 201:
                logger.info(f"Series '{series_name}' added to Sonarr successfully.")

                series_id = (await response.json()).get("id")

                if (
                    not (await response.json())
                    .get("addOptions", {})
                    .get("searchForMissingEpisodes", False)
                ):
                    logger.info(f"Triggering manual search for series '{series_name}'.")
                    search_data = {"name": "SeriesSearch", "seriesId": series_id}
                    async with session.post(
                        f"{SONARR_URL}/api/v3/command",
                        json=search_data,
                        params={"apikey": SONARR_API_KEY},
                    ) as search_response:
                        if search_response.status == 201:
                            logger.info(
                                f"Manual search for series '{series_name}' started."
                            )
                            await status_message.edit_text(
                                f"✅ Die Serie *{series_name}* wurde angefragt. Manuelle Suche wurde gestartet.",
                                parse_mode="Markdown",
                            )
                        else:
                            logger.error(
                                f"Failed to start manual search for series '{series_name}'. Status code: {search_response.status}"
                            )
                            await status_message.edit_text(
                                f"🛑 Suche für die Serie *{series_name}* gescheitert.",
                                parse_mode="Markdown",
                            )
                else:
                    logger.info(
                        f"Search for series '{series_name}' started automatically."
                    )
                    await status_message.edit_text(
                        f"✅ Die Serie *{series_name}* wurde angefragt und die Suche wurde gestartet.",
                        parse_mode="Markdown",
                    )
            else:
                logger.error(
                    f"Failed to add series '{series_name}' to Sonarr. Status code: {response.status}"
                )
                await status_message.edit_text(
                    f"🛑 Anfragen der Serie *{series_name}* gescheitert.\nStatus code: *{response.status}*",
                    parse_mode="Markdown",
                )


# Function to get quality profile ID by name from Radarr
async def get_radarr_quality_profile_id(radarr_url, api_key, profile_name):
    try:
        async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
            async with session.get(
                f"{radarr_url}/api/v3/qualityprofile", params={"apikey": api_key}
            ) as response:
                response.raise_for_status()  # Raise an error for bad responses
                profiles = await response.json()

        for profile in profiles:
            if profile["name"] == profile_name:
                return profile["id"]

        logger.warning(f"Quality profile '{profile_name}' not found in Radarr.")
        return None

    except aiohttp.ClientResponseError as http_err:
        logger.error(
            f"HTTP error occurred while fetching quality profiles: HTTP {http_err.status}"
        )
        return None
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}")
        return None


# Function to add a movie to Radarr
async def add_movie_to_radarr(
    movie_name, update: Update, context: ContextTypes.DEFAULT_TYPE
):

    # Show typing indicator while adding the movie
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    await asyncio.sleep(0.5)  # Small delay to make sure the typing action is visible

    # Determine where to send the status message (handling both update.message and update.callback_query)
    if update.message:
        status_message = await update.message.reply_text(
            "🎬 Film Anfrage läuft, bitte warten..."
        )
    else:
        status_message = await update.callback_query.message.reply_text(
            "🎬 Film Anfrage läuft, bitte warten..."
        )

    # First, get the TMDb ID for the movie
    try:
        tmdb_data = await tmdb_get("search/movie", query=movie_name)
    except Exception as e:
        logger.error(f"TMDb search failed for movie '{movie_name}': {e}")
        await status_message.edit_text("🛑 TMDB Suche fehlgeschlagen. Bitte versuche es später erneut.")
        return

    if not tmdb_data["results"]:
        logger.error(f"No TMDb results found for the movie '{movie_name}'")
        await status_message.edit_text(
            f"🛑 Keine TMDB Ergebnisse für den Film *{movie_name}* gefunden.",
            parse_mode="Markdown",
        )
        return

    # Use the first search result for simplicity
    movie_tmdb_id = tmdb_data["results"][0]["id"]

    # Check if the movie is already in Radarr
    if await check_movie_in_radarr(movie_tmdb_id):
        logger.info(
            f"Movie '{movie_name}' already exists in Radarr, skipping addition."
        )
        await status_message.edit_text(
            f"✅ Der Film *{movie_name}* ist bereits bei StreamNet TV vorhanden.",
            parse_mode="Markdown",
        )
        return

    # Proceed with adding the movie if it's not found in Radarr
    quality_profile_id = await get_radarr_quality_profile_id(
        RADARR_URL, RADARR_API_KEY, RADARR_QUALITY_PROFILE_NAME
    )
    if quality_profile_id is None:
        logger.error("Quality profile not found in Radarr.")
        await status_message.edit_text("🛑 Quality Profil in Radarr nicht gefunden.")
        return

    data = {
        "title": movie_name,
        "qualityProfileId": quality_profile_id,
        "rootFolderPath": RADARR_ROOT_FOLDER_PATH,
        "tmdbId": movie_tmdb_id,
        "monitored": True,
        "addOptions": {
            "searchForMovie": True  # Attempt to trigger search via addOptions
        },
    }

    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
        async with session.post(
            f"{RADARR_URL}/api/v3/movie", json=data, params={"apikey": RADARR_API_KEY}
        ) as response:
            if response.status == 201:
                logger.info(f"Movie '{movie_name}' added to Radarr successfully.")

                movie_id = (await response.json()).get("id")

                if (
                    not (await response.json())
                    .get("addOptions", {})
                    .get("searchForMovie", False)
                ):
                    logger.info(f"Triggering manual search for movie '{movie_name}'.")
                    search_data = {"name": "MoviesSearch", "movieIds": [movie_id]}
                    async with session.post(
                        f"{RADARR_URL}/api/v3/command",
                        json=search_data,
                        params={"apikey": RADARR_API_KEY},
                    ) as search_response:
                        if search_response.status == 201:
                            logger.info(
                                f"Manual search for movie '{movie_name}' started."
                            )
                            await status_message.edit_text(
                                f"✅ Der Film *{movie_name}* wurde angefragt. Manuelle Suche wurde gestartet.",
                                parse_mode="Markdown",
                            )
                        else:
                            logger.error(
                                f"Failed to start manual search for movie '{movie_name}'. Status code: {search_response.status}"
                            )
                            await status_message.edit_text(
                                f"🛑 Suche für den Film *{movie_name}* gescheitert.",
                                parse_mode="Markdown",
                            )
                else:
                    logger.info(
                        f"Search for movie '{movie_name}' started automatically."
                    )
                    await status_message.edit_text(
                        f"✅ Der Film *{movie_name}* wurde angefragt und die Suche wurde gestartet.",
                        parse_mode="Markdown",
                    )
            else:
                logger.error(
                    f"Failed to add movie '{movie_name}' to Radarr. Status code: {response.status}"
                )
                await status_message.edit_text(
                    f"🛑 Anfragen des Films *{movie_name}* gescheitert.\nStatus code: *{response.status}*",
                    parse_mode="Markdown",
                )


# Handle the user's media selection and display media details before confirming
async def handle_media_selection(
    update: Update, context: ContextTypes.DEFAULT_TYPE, media=None
):
    # If media is not passed directly, try to get from user data (legacy buttons)
    message = update.effective_message
    if media is None:
        media = context.user_data.get("selected_media")
    if not media:
        await message.reply_text("Ungültige Auswahl. Bitte versuche es erneut.")
        logger.error("No selected media found in user data.")
        return

    # Show the typing indicator while the bot is working
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    await asyncio.sleep(0.5)  # Small delay to make sure the typing action is visible

    # Send a progress message
    status_message = await message.reply_text(
        "📄 Metadaten werden geladen, bitte warten..."
    )

    media_type = media["media_type"]
    media_id = media["id"]

    # Fetch additional media details from TMDb
    try:
        media_details = await fetch_media_details(media_type, media_id)
        logger.info(f"Fetched media details for TMDb ID: {media_id}")
    except Exception as e:
        await status_message.edit_text(
            "Fehler beim Laden der Metadaten. Bitte versuche es später erneut."
        )
        logger.error(f"Failed to fetch media details: {type(e).__name__}: {e}")
        return

    media_title = media_display_title(media_details)

    # Convert rating to stars using the helper function
    rating = media_details.get("vote_average", 0)
    star_rating = rating_to_stars(rating)

    # Extract the year from the release date for the detailed message as well
    full_release_date = media_details.get(
        "release_date", media_details.get("first_air_date", "N/A")
    )
    release_year_detailed = (
        full_release_date[:4] if full_release_date else "N/A"
    )

    # Generate the TMDb URL
    tmdb_url = f"https://www.themoviedb.org/{'movie' if media_type == 'movie' else 'tv'}/{media_id}"

    # Prepare the message with media details, star rating, and the TMDb URL
    # (HTML + escaping: TMDb texts contain characters that break Markdown)
    header = (
        f"🎬 <b>{html.escape(media_title)}</b> ({release_year_detailed}) \n\n"
        f"{star_rating} - {rating}/10\n\n"
    )
    footer = f'\n\n<a href="{tmdb_url}">Weitere Infos bei TMDb</a>'
    overview = media_details.get("overview") or "Keine Zusammenfassung verfügbar."
    # Telegram limits photo captions to 1024 characters
    overview_budget = 1024 - len(header) - len(footer) - 1
    if len(overview) > overview_budget:
        overview = overview[: max(overview_budget, 0)].rstrip() + "…"
    caption = f"{header}{html.escape(overview)}{footer}"

    # Send media details regardless of existence in Sonarr/Radarr
    poster_sent = False
    if media_details.get("poster_path"):
        poster_url = f"https://image.tmdb.org/t/p/w500{media_details['poster_path']}"
        try:
            await message.reply_photo(
                photo=poster_url, caption=caption, parse_mode="HTML"
            )
            poster_sent = True
        except telegram.error.TelegramError as e:
            logger.warning(f"Could not send poster, falling back to text: {e}")

    if poster_sent:
        await status_message.edit_text(text="🎬 Metadaten geladen!")
    else:
        await status_message.edit_text(
            text=f"{header}{html.escape(media_details.get('overview') or 'Keine Zusammenfassung verfügbar.')}{footer}",
            parse_mode="HTML",
        )

    # Now check if the media already exists in Radarr or Sonarr
    # Send status message that it's checking if the media exists
    checking_status_message = await message.reply_text(
        "👀 Überprüfe, ob der Titel bereits vorhanden ist..."
    )

    if media_type == "movie":
        if await check_movie_in_radarr(media_id):
            await checking_status_message.edit_text(
                text=f"✅ Der Film <b>{html.escape(media_title)}</b> ist bereits bei StreamNet TV vorhanden.",
                parse_mode="HTML",
            )
        else:
            # Update the status message to indicate the media is being added
            await checking_status_message.edit_text("‼️ Titel wurde nicht gefunden...")

            # Store media information for the confirmation (before the buttons appear)
            context.user_data["media_info"] = {
                "title": media_title,
                "media_type": "movie",
            }

            # Ask the user whether they want to add the media
            await ask_to_add_media(update, context, media_title, "movie")
    elif media_type == "tv":
        try:
            external_ids_data = await tmdb_get(f"tv/{media_id}/external_ids")
        except Exception as e:
            await checking_status_message.edit_text(
                text=f"🛑 Fehler beim Abrufen der TVDB ID für die Serie <b>{html.escape(media_title)}</b>.",
                parse_mode="HTML",
            )
            logger.error(
                f"Error fetching external IDs for series '{media_title}': {type(e).__name__}: {e}"
            )
            return

        tvdb_id = external_ids_data.get("tvdb_id")
        if not tvdb_id:
            await checking_status_message.edit_text(
                text=f"🛑 Keine TVDB ID gefunden für die Serie <b>{html.escape(media_title)}</b>.",
                parse_mode="HTML",
            )
            logger.error(f"No TVDB ID found for the series '{media_title}'")
            return

        if await check_series_in_sonarr(tvdb_id):
            await checking_status_message.edit_text(
                text=f"✅ Die Serie <b>{html.escape(media_title)}</b> ist bereits bei StreamNet TV vorhanden.",
                parse_mode="HTML",
            )
        else:
            # Update the status message to indicate the media is being added
            await checking_status_message.edit_text("‼️ Titel wurde nicht gefunden...")

            # Store media information for the confirmation (before the buttons appear)
            context.user_data["media_info"] = {
                "title": media_title,
                "media_type": "tv",
                "tvdb_id": tvdb_id,
            }

            # Ask the user whether they want to add the media
            await ask_to_add_media(update, context, media_title, "tv")


# Function to ask the user whether they want to add media
async def ask_to_add_media(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    media_title: str,
    media_type: str,
):

    # Show typing indicator while adding the movie
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id, action=ChatAction.TYPING
    )
    await asyncio.sleep(0.5)  # Small delay to make sure the typing action is visible

    # Create "Yes" and "No" buttons
    keyboard = [
        [
            InlineKeyboardButton("Ja", callback_data=f"add_{media_type}_yes"),
            InlineKeyboardButton("Nein", callback_data=f"add_{media_type}_no"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    # Reply to the message of the update (command message or callback query message)
    await update.effective_message.reply_text(
        f"Willst du <b>{html.escape(media_title)}</b> anfragen?",
        parse_mode="HTML",
        reply_markup=reply_markup,
    )


# Handle the user's choice when they press an InlineKeyboard button
async def handle_add_media_callback(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    query = update.callback_query
    await query.answer()

    callback_data = query.data or ""
    logger.info(
        f"Button pressed: '{callback_data}' by USER '{query.from_user.username}' (ID: '{query.from_user.id}')"
    )
    if callback_data.startswith("select_media_"):
        # New format: select_media_<movie|tv>_<tmdb_id>; legacy format: select_media_<index>
        parts = callback_data.split("_")
        media = None
        if len(parts) == 4 and parts[2] in ("movie", "tv") and parts[3].isdigit():
            media = {"media_type": parts[2], "id": int(parts[3])}
        elif len(parts) == 3 and parts[2].isdigit():
            media_options = context.user_data.get("media_options") or []
            media_index = int(parts[2])
            if 0 <= media_index < len(media_options):
                media = media_options[media_index]

        if media:
            await handle_media_selection(update, context, media)
        else:
            await query.message.reply_text(
                "Ungültige Auswahl. Bitte starte die Suche erneut."
            )
            logger.error("Media selection did not match any option.")
    else:
        # Handle other types of callbacks (e.g., yes/no for adding media)
        media_info = context.user_data.get("media_info")

        if media_info:
            media_title = media_info["title"]
            media_type = media_info["media_type"]

            if callback_data == f"add_{media_type}_yes":
                await add_media_response(update, context)
            elif callback_data == f"add_{media_type}_no":
                await query.edit_message_text(
                    f"Anfrage von <b>{html.escape(media_title)}</b> wurde abgebrochen.",
                    parse_mode="HTML",
                )
                context.user_data.pop("media_info", None)
        else:
            await query.message.reply_text(
                "⌛ Diese Anfrage ist abgelaufen oder gehört zu einer anderen Suche. Bitte starte die Suche erneut."
            )


# Message handler for general text
async def handle_text_message(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    # Only handle if user has pending media info (waiting for yes/no confirmation)
    if context.user_data.get("media_info"):
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id, action=ChatAction.TYPING
        )
        await asyncio.sleep(0.5)
        await handle_user_confirmation(update, context)
    # Check night mode for regular messages (only in the configured group)
    elif (
        GROUP_CHAT_ID
        and update.effective_chat.id == GROUP_CHAT_ID
        and (night_mode_active or await night_mode_checker(context))
    ):
        await restrict_night_mode(update, context)


# Handle user's confirmation (yes/no)
async def handle_user_confirmation(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    media_info = context.user_data.get("media_info")

    if media_info:

        # Show typing indicator while adding the movie
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id, action=ChatAction.TYPING
        )
        # Allow the typing indicator to be shown for a short period
        await asyncio.sleep(
            0.5
        )  # Small delay to make sure the typing action is visible

        if update.message.text.lower() == "yes":
            await add_media_response(update, context)
        elif update.message.text.lower() == "no":
            await update.message.reply_text(
                "Anfrage beendet. Der Titel wurde nicht angefordert."
            )
            context.user_data.pop("media_info", None)
        else:
            await update.message.reply_text("Bitte antworte mit 'yes' oder 'no'.")
    else:
        await update.message.reply_text(
            "Kein Film oder Serie angegeben. Bitte suche zuerst nach einem Film oder Serie."
        )


# Add media to Sonarr or Radarr after user confirmation
async def add_media_response(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    media_info = context.user_data.get("media_info")

    if media_info:
        title = media_info["title"]
        media_type = media_info["media_type"]

        # Show typing indicator while adding the media
        await context.bot.send_chat_action(
            chat_id=update.effective_chat.id, action=ChatAction.TYPING
        )
        await asyncio.sleep(
            0.5
        )  # Small delay to make sure the typing action is visible

        # Check whether the update is from a normal message or a callback query
        # if update.message:
        #    status_message = await update.message.reply_text("👀 Anfrage läuft, bitte warten...")
        # else:
        #    status_message = await update.callback_query.message.reply_text("👀 Anfrage läuft, bitte warten...")

        # Handle TV shows (Sonarr) or movies (Radarr)
        if media_type == "tv":
            await add_series_to_sonarr(title, update, context)
            # await status_message.edit_text(f"Die Serie *{title}* wurde angefragt.", parse_mode="Markdown")
        elif media_type == "movie":
            await add_movie_to_radarr(title, update, context)
            # await status_message.edit_text(f"Der Film *{title}* wurde angefragt.", parse_mode="Markdown")
        else:
            # If no media_info found, send a message about the missing metadata
            if update.message:
                await update.message.reply_text(
                    "Unerwarteter Fehler aufgetreten. Bitte versuche es erneut."
                )
            else:
                await update.callback_query.message.reply_text(
                    "Unerwarteter Fehler aufgetreten. Bitte versuche es erneut."
                )

        # Clear media_info after adding the media
        context.user_data.pop("media_info", None)
    else:
        # If no media_info found, send a message about the missing metadata
        if update.message:
            await update.message.reply_text(
                "Keine Metadaten Ergebnisse gefunden. Bitte versuche es erneut."
            )
        else:
            await update.callback_query.message.reply_text(
                "Keine Metadaten Ergebnisse gefunden. Bitte versuche es erneut."
            )


# Function for admin commands
def admin_required(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        user_id = update.effective_user.id

        # Admins listed in config.json (bot.ADMIN_IDS) are admins everywhere,
        # all others need to be a group admin (there are no admins in private chats)
        is_admin = user_id in ADMIN_IDS
        if not is_admin and chat.type != "private":
            member = await context.bot.get_chat_member(chat.id, user_id)
            is_admin = member.status in ("administrator", "creator")

        if not is_admin:
            await update.message.reply_text(
                "🚫 Dieser Befehl ist nur für Staff Mitglieder..."
            )
            return
        return await func(update, context)

    return wrapper


# Group-bound commands only work in the configured group
# (and in the private chat with the bot for the admins from bot.ADMIN_IDS)
def configured_group_only(func):
    @functools.wraps(func)
    async def wrapper(update: Update, context: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        private_admin = chat.type == "private" and update.effective_user.id in ADMIN_IDS
        if GROUP_CHAT_ID and chat.id != GROUP_CHAT_ID and not private_admin:
            await update.message.reply_text(
                "🚫 Dieser Befehl kann nur in der konfigurierten Gruppe verwendet werden."
            )
            return
        return await func(update, context)

    return wrapper


# Enable or disable night mode
@configured_group_only
@admin_required
async def enable_night_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global night_mode_active
    if not GROUP_CHAT_ID:
        await update.message.reply_text(
            "⚠️ GROUP CHAT ID ist nicht konfiguriert. Bitte setze bot.GROUP_CHAT_ID in der config.json"
        )
        return
    if not night_mode_active:
        night_mode_active = True
        user_id = update.message.from_user.id
        username = update.message.from_user.username  # Get the username
        logger.info(f"NIGHT MODE enabled by USER '{username}' (ID: '{user_id}')")
        await context.bot.send_message(
            chat_id=GROUP_CHAT_ID,
            text="🌙 NACHTMODUS AKTIVIERT.\n\nStreamNet TV Staff Team braucht auch mal eine Pause 😴😪🥱💤🛌🏼",
        )


@configured_group_only
@admin_required
async def disable_night_mode(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    global night_mode_active
    if not GROUP_CHAT_ID:
        await update.message.reply_text(
            "⚠️ GROUP CHAT ID ist nicht konfiguriert. Bitte setze bot.GROUP_CHAT_ID in der config.json"
        )
        return
    if night_mode_active:
        night_mode_active = False
        user_id = update.message.from_user.id
        username = update.message.from_user.username  # Get the username
        logger.info(
            f"NIGHT MODE disabled by USER '{username}' (ID: '{user_id}')"
        )  # Log username
        await context.bot.send_message(
            chat_id=GROUP_CHAT_ID,
            text="☀️ ENDE DES NACHTMODUS.\n\n✅ Ab jetzt kannst du wieder Mitteilungen in der Gruppe senden.",
        )


# Function to parse time from the config
def get_night_mode_times():
    start_time_str = NIGHTMODE_START
    end_time_str = NIGHTMODE_END

    # Convert strings to time objects
    start_time = datetime.strptime(start_time_str, "%H:%M").time()
    end_time = datetime.strptime(end_time_str, "%H:%M").time()
    return start_time, end_time


# Night Mode checker function
async def night_mode_checker(context):
    global night_mode_active, GROUP_CHAT_ID, night_mode_message_id

    # Ensure GROUP_CHAT_ID is only the chat ID (integer) and not a tuple
    if isinstance(GROUP_CHAT_ID, tuple):
        GROUP_CHAT_ID = GROUP_CHAT_ID[0]  # Extract only the chat ID part

    # Check if auto night mode is enabled for this group
    _, _, night_mode_enabled = get_night_mode_info(GROUP_CHAT_ID)
    if not night_mode_enabled:
        # Auto night mode is disabled, skip checking
        return False

    # Retrieve the group name
    group_name = get_group_name(GROUP_CHAT_ID)

    now = get_current_time().time()  # Get current time only
    logger.info(f"Current time (UTC+2): {now.strftime('%H:%M:%S')}")

    # Get night mode times from the config
    night_mode_start, night_mode_end = get_night_mode_times()
    logger.info(f"NIGHT MODE set from '{night_mode_start}' to '{night_mode_end}'")

    if not GROUP_CHAT_ID:
        logger.warning("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        logger.warning("Missing GROUP CHAT ID....")
        logger.warning("GROUP CHAT ID is needed for NIGHT MODE")
        logger.warning("Please set 'bot.GROUP_CHAT_ID' in config.json <-----")
        logger.warning("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        return False

    logger.info(
        f"NIGHT MODE CHECKER started for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}'"
    )

    # Check if current time is within the night mode time
    if night_mode_start < night_mode_end:
        # Normal case: night mode doesn't cross midnight
        if now >= night_mode_start and now < night_mode_end and not night_mode_active:
            night_mode_active = True
            logger.info(
                f"NIGHT MODE activated for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}'"
            )

            # Delete old night mode message if exists
            if night_mode_message_id:
                try:
                    await context.bot.delete_message(
                        chat_id=GROUP_CHAT_ID, message_id=night_mode_message_id
                    )
                    logger.info(
                        f"Old night mode message deleted for GROUP CHAT ID: '{GROUP_CHAT_ID}'"
                    )
                except telegram.error.BadRequest as e:
                    logger.debug(f"Could not delete old night mode message: {e}")

            # Send the initial night mode activation message and store its ID
            try:
                message = await context.bot.send_message(
                    chat_id=GROUP_CHAT_ID,
                    text="🌙 NACHTMODUS AKTIVIERT.\n\nStreamNet TV Staff Team braucht auch mal eine Pause 😴😪🥱💤🛌🏼",
                )
                night_mode_message_id = message.message_id

                # Store the message ID in the database
                update_night_mode_message_id(GROUP_CHAT_ID, night_mode_message_id)

                # Update the database to set night_mode_active to 1 (True)
                with sqlite3.connect(DATABASE_FILE) as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE group_data SET night_mode_active = ? WHERE group_chat_id = ?",
                        (1, GROUP_CHAT_ID),
                    )
                    conn.commit()

            except telegram.error.BadRequest as e:
                logger.error(f"Failed to send NIGHT MODE ACTIVATION MESSAGE: {e}")

    else:
        # Case where night mode crosses midnight
        if (now >= night_mode_start or now < night_mode_end) and not night_mode_active:
            night_mode_active = True
            logger.info(
                f"NIGHT MODE activated for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}'"
            )

            # Delete old night mode message if exists
            if night_mode_message_id:
                try:
                    await context.bot.delete_message(
                        chat_id=GROUP_CHAT_ID, message_id=night_mode_message_id
                    )
                    logger.info(
                        f"Old night mode message deleted for GROUP CHAT ID: '{GROUP_CHAT_ID}'"
                    )
                except telegram.error.BadRequest as e:
                    logger.debug(f"Could not delete old night mode message: {e}")

            # Send activation message and store ID (same logic as above)
            try:
                message = await context.bot.send_message(
                    chat_id=GROUP_CHAT_ID,
                    text="🌙 NACHTMODUS AKTIVIERT.\n\nStreamNet TV Staff Team braucht auch mal eine Pause 😴😪🥱💤🛌🏼",
                )
                night_mode_message_id = message.message_id

                # Store the message ID in the database
                update_night_mode_message_id(GROUP_CHAT_ID, night_mode_message_id)

                # Update the database to set night_mode_active to 1 (True)
                with sqlite3.connect(DATABASE_FILE) as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE group_data SET night_mode_active = ? WHERE group_chat_id = ?",
                        (1, GROUP_CHAT_ID),
                    )
                    conn.commit()

            except telegram.error.BadRequest as e:
                logger.error(f"Failed to send NIGHT MODE ACTIVATION MESSAGE: {e}")

    # If night mode is active and current time is past the end time, deactivate it
    if night_mode_active and now >= night_mode_end:
        night_mode_active = False
        logger.info(
            f"NIGHT MODE deactivated for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}'"
        )

        # If there is a previous message ID, delete it and send a new deactivation message
        try:
            if night_mode_message_id:
                # Delete the night mode activation message
                try:
                    await context.bot.delete_message(
                        chat_id=GROUP_CHAT_ID, message_id=night_mode_message_id
                    )
                    logger.info(
                        f"NIGHT MODE ACTIVATION MESSAGE deleted for GROUP CHAT ID: '{GROUP_CHAT_ID}'"
                    )
                except telegram.error.BadRequest as e:
                    logger.warning(f"Could not delete night mode message: {e}")

            # Send new message indicating night mode has ended
            new_message = await context.bot.send_message(
                chat_id=GROUP_CHAT_ID,
                text="☀️ ENDE DES NACHTMODUS.\n\n✅ Ab jetzt kannst du wieder Mitteilungen in der Gruppe senden.",
            )

            # Update the database with new message ID
            update_night_mode_message_id(GROUP_CHAT_ID, new_message.message_id)

            # Update the database to set night_mode_active to 0 (False)
            with sqlite3.connect(DATABASE_FILE) as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "UPDATE group_data SET night_mode_active = ? WHERE group_chat_id = ?",
                    (0, GROUP_CHAT_ID),
                )
                conn.commit()

        except telegram.error.BadRequest as e:
            logger.error(
                f"Failed to send NIGHT MODE DEACTIVATION MESSAGE for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}': {e}"
            )

    logger.info(
        f"NIGHT MODE CHECKER finished for GROUP CHAT ID: '{GROUP_CHAT_ID}' in GROUP: '{group_name}'."
    )


# Restrict messages during night mode
async def restrict_night_mode(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    # Night mode only applies to the configured group
    if not GROUP_CHAT_ID or update.effective_chat.id != GROUP_CHAT_ID:
        return

    now = get_current_time().time()
    night_mode_start, night_mode_end = get_night_mode_times()

    # Check if night mode is active and within the restricted hours
    if night_mode_active and (now >= night_mode_start and now < night_mode_end):
        user_id = update.effective_user.id
        username = update.effective_user.username  # Get the username
        chat_id = update.effective_chat.id

        try:
            # Check the status of the user in the chat (config admins are always exempt)
            is_admin = user_id in ADMIN_IDS
            if not is_admin:
                member = await context.bot.get_chat_member(chat_id, user_id)
                is_admin = member.status in ("administrator", "creator")

            # If the user is not an admin, delete their message
            if not is_admin:
                logger.info(
                    f"Deleting message from non-admin USER '{username}' (ID: '{user_id}') due to NIGHT MODE."
                )

                # Notify the user about the restriction
                await update.message.reply_text(
                    f"🛑 Sorry, solange der NACHTMODUS aktiviert ist ({night_mode_start.strftime('%H:%M')} - {night_mode_end.strftime('%H:%M')}), "
                    f"kannst du keine Mitteilungen in der Gruppe oder in den Topics senden."
                )

                # Delete the user's message
                await context.bot.delete_message(
                    chat_id=chat_id, message_id=update.message.message_id
                )

        except telegram.error.BadRequest as e:
            logger.error(f"Failed to get chat member status or delete message: {e}")
        except Exception as e:
            logger.error(f"An unexpected error occurred: {e}")


# Keep the stored group name in sync when the group is renamed in Telegram
async def group_title_changed(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    if update.effective_chat.id != GROUP_CHAT_ID:
        return
    new_title = update.message.new_chat_title
    if update_group_name(GROUP_CHAT_ID, new_title):
        logger.info(f"GROUP renamed to '{new_title}' (GROUP CHAT ID: '{GROUP_CHAT_ID}')")


# Periodic fallback (e.g. renamed while the bot was offline); retried every 15 minutes
async def refresh_group_name(context: ContextTypes.DEFAULT_TYPE) -> None:
    if not GROUP_CHAT_ID:
        return
    try:
        chat = await context.bot.get_chat(GROUP_CHAT_ID)
        if chat.title and update_group_name(GROUP_CHAT_ID, chat.title):
            logger.info(
                f"GROUP name updated to '{chat.title}' (GROUP CHAT ID: '{GROUP_CHAT_ID}')"
            )
    except telegram.error.TelegramError as e:
        logger.warning(
            f"Could not refresh GROUP name ({type(e).__name__}: {e or 'no details'}), will retry"
        )


# Command to set the group ID
@admin_required
async def set_group_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global GROUP_CHAT_ID
    if update.effective_chat.type == "private":
        await update.message.reply_text(
            "ℹ️ Dieser Befehl muss in der Gruppe ausgeführt werden, die registriert werden soll."
        )
        return
    if CONFIG_GROUP_CHAT_ID is not None:
        await update.message.reply_text(
            "ℹ️ Die Gruppen-ID ist in der config.json (bot.GROUP_CHAT_ID) festgelegt und kann nicht per Befehl geändert werden."
        )
        return
    GROUP_CHAT_ID = update.message.chat_id

    # Retrieve the group name
    group_name = (
        update.message.chat.title if update.message.chat.title else "Unknown Group"
    )

    # Save group data (assuming LANGUAGE is already defined)
    save_group_data(GROUP_CHAT_ID, group_name, LANGUAGE)

    username = update.message.from_user.username  # Get the username
    user_id = update.message.from_user.id
    logger.info(
        f"GROUP CHAT ID set to: '{GROUP_CHAT_ID}' for GROUP: '{group_name}' by USER '{username}' (ID: '{user_id}')"
    )

    await update.message.reply_text(f"Group Chat ID set to: '{GROUP_CHAT_ID}'")


# Command to set the language for TMDB searches
@configured_group_only
@admin_required
async def set_language(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global LANGUAGE
    if context.args:
        language_code = context.args[0]
        if len(language_code) == 2:
            LANGUAGE = language_code
            group_name = get_group_name(GROUP_CHAT_ID)
            save_group_data(GROUP_CHAT_ID, group_name, LANGUAGE)
            user_id = update.message.from_user.id
            username = update.message.from_user.username
            logger.info(
                f"Language set to: '{LANGUAGE}' by user '{username}' (ID: '{user_id}')"
            )
            await update.message.reply_text(f"TMDb LANGUAGE gesetzt: {LANGUAGE}")
        else:
            await update.message.reply_text(
                "Ungültiger Language Code. (e.g., 'en', 'de')"
            )
    else:
        await update.message.reply_text(
            "Bitte gebe einen TMDb Language Code ein (e.g., 'en', 'de')"
        )


# Escape Markdown special characters in full_name and username
def escape_markdown(text):
    return re.sub(r"([_`\[\]()~>#+\-=|{}.!])", r"\\\1", text)


# Default welcome text (HTML). Placeholders: {full_name} {first_name} {username} {date_time} {group_name}
DEFAULT_WELCOME_MESSAGE = (
    "🎉 Howdy, <b>{full_name}</b>!\n\n"
    "Vielen Dank, dass du diesen <b>Service</b> ausgewählt hast ❤️.\n\n"
    "Username: <b>{username}</b>\n"
    "Beitritt: <b>{date_time}</b>\n\n"
    "Wir hoffen, du hast eine gute Unterhaltung mit <b>StreamNet TV</b>.\n\n"
    "Bei Fragen einfach in den verschiedenen <b>Kategorien</b> schreiben.\n\n"
    "Happy streamnet-ing 📺"
)


def render_welcome_message(template, member, chat):
    username = f"@{member.username}" if member.username else member.full_name
    values = {
        "full_name": member.full_name,
        "first_name": member.first_name,
        "username": username,
        "date_time": get_current_time().strftime("%d.%m.%Y %H:%M:%S"),
        "group_name": chat.title or "",
    }
    message = template
    for key, value in values.items():
        message = message.replace("{" + key + "}", html.escape(value or ""))
    return message


# Send the welcome message (text, image and buttons come from config.json "welcome")
async def send_welcome(chat, member):
    settings = config.get("welcome", {})
    image_url = (settings.get("IMAGE_URL") or "").strip()
    template = settings.get("MESSAGE") or DEFAULT_WELCOME_MESSAGE
    message = render_welcome_message(template, member, chat)

    buttons = []
    for text_key, url_key, default_text in (
        ("BUTTON1_TEXT", "BUTTON_URL", "StreamNet TV Store"),
        ("BUTTON2_TEXT", "SUPPORT_URL", "StreamNet Club Spende"),
    ):
        url = (settings.get(url_key) or "").strip()
        if url:
            buttons.append(
                [InlineKeyboardButton(settings.get(text_key) or default_text, url=url)]
            )
    keyboard = InlineKeyboardMarkup(buttons) if buttons else None

    # Telegram limits photo captions to 1024 visible characters
    visible_length = len(re.sub(r"<[^>]+>", "", html.unescape(message)))
    try:
        if image_url and visible_length <= 1024:
            await chat.send_photo(
                photo=image_url,
                caption=message,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
        else:
            if image_url:
                await chat.send_photo(photo=image_url)
            await chat.send_message(
                message, parse_mode="HTML", reply_markup=keyboard
            )
    except telegram.error.BadRequest as e:
        logger.warning(f"Welcome message was rejected by Telegram ({e}), sending text only")
        try:
            await chat.send_message(message, parse_mode="HTML", reply_markup=keyboard)
        except telegram.error.BadRequest:
            plain = re.sub(r"<[^>]+>", "", html.unescape(message))
            await chat.send_message(plain, reply_markup=keyboard)


# Function to welcome new members
async def welcome_new_members(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    for member in update.message.new_chat_members:
        logger.info(f"New member '{member.full_name}' joined the group.")
        await send_welcome(update.message.chat, member)


# Preview of the welcome message for admins (also in the private chat with the bot)
@admin_required
async def welcome_preview(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await send_welcome(update.effective_chat, update.effective_user)


# Help command function
async def help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    help_text = (
        "Hier sind die Befehle, die du verwenden kannst:\n\n"
        "/start  - Bot Willkommensnachricht\n"
        "/welcome  - Vorschau der Willkommensnachricht (nur Admins)\n"
        "/set_group_id  - Setze die Gruppen-ID (nur in der Gruppe, nur wenn nicht in der config.json festgelegt)\n"
        "/set_language [code]  - TMDB-Sprache für Mediensuche (standard: en)\n"
        "/enable_night_mode  - Aktiviere den Nachtmodus\n"
        "/disable_night_mode - Deaktiviere den Nachtmodus\n"
        "/search [title] - Suche nach einem Film oder einer TV-Show\n\n"
        "Um einen Befehl auszuführen, tippe ihn einfach in den Chat ein oder kopiere und füge ihn ein."
    )
    await update.message.reply_text(help_text)


# Start bot function
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user = update.effective_user
    await update.message.reply_html(
        rf"Hi {user.mention_html()} !"
        "\n\n"
        "Willkommen bei <b>StreamNet TV</b>\n"
        "Ich bin <b>Mr.StreamNet</b> - der Butler des <b>StreamNet Club's</b>.\n\n"
        "Ich stehe dir zur Verfügung, um deine Medienanfragen zu verwalten und vieles Mehr.\n"
        "Wenn du Hilfe benötigst, benutze/klicke auf den Befehl  /help .",
        reply_markup=ReplyKeyboardRemove(),
    )


def print_logo():
    logo = r"""   

   __  __        ____  _                            _   _      _   
 |  \/  |_ __  / ___|| |_ _ __ ___  __ _ _ __ ___ | \ | | ___| |_ 
 | |\/| | '__| \___ \| __| '__/ _ \/ _` | '_ ` _ \|  \| |/ _ \ __|
 | |  | | |_    ___) | |_| | |  __/ (_| | | | | | | |\  |  __/ |_ 
 |_|  |_|_(_)  |____/ \__|_|  \___|\__,_|_| |_| |_|_| \_|\___|\__|
                                                                  
                   StreamNet Club Butler

    """
    print(logo)


# Central error handler: keeps the log readable and tells the user when a click failed
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    error = context.error
    if isinstance(error, telegram.error.Conflict):
        logger.error(
            "Conflict: another instance is polling with the same bot token."
        )
    elif isinstance(error, telegram.error.NetworkError):
        logger.warning(f"Network error while talking to Telegram: {error}")
    else:
        logger.error(
            "Unhandled exception while processing an update", exc_info=error
        )

    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "🛑 Ein Fehler ist aufgetreten. Bitte versuche es später erneut."
            )
        except telegram.error.TelegramError:
            pass


# Main function to run the bot
def run_bot():
    global application
    global GROUP_CHAT_ID
    global night_mode_message_id, night_mode_active

    # Print the logo at startup
    print_logo()
    sys.stdout.flush()  # Ensure the logo output is flushed to the console

    try:
        # Load version info and log it
        version_info = load_version_info("version.txt")

        # Log bot information asynchronously to ensure order
        if version_info:
            logger.info("")
            logger.info("Starting Telegram Bot...")
            logger.info(f"Version {version_info.get('Version', 'Unknown')}")
            # Log all configuration entries
            log_config_entries(config)

            # Check and log the paths for config and database
            check_and_log_paths()

            # Log the successful retrieval of the token and timezone
            configure_bot(TOKEN, TIMEZONE="Europe/Berlin")

            # Initialize Database
            init_db()

            # Initialize group data from db
            initialize_group_data()

            # Assume GROUP_CHAT_ID has already been set through /set_group_id
            night_mode_message_id, night_mode_active, night_mode_enabled = (
                get_night_mode_info(GROUP_CHAT_ID)
            )
            group_name = get_group_name(GROUP_CHAT_ID)  # Retrieve the group name

            # Startup check: Correct night mode status based on current time
            # Only correct if auto night mode is ENABLED by the user
            now = get_current_time().time()
            night_mode_start, night_mode_end = get_night_mode_times()

            # Determine if we should be in night mode right now
            if night_mode_start < night_mode_end:
                # Normal case: night mode doesn't cross midnight
                should_be_active = now >= night_mode_start and now < night_mode_end
            else:
                # Case where night mode crosses midnight
                should_be_active = now >= night_mode_start or now < night_mode_end

            # Only correct if auto night mode feature is enabled
            if night_mode_enabled:
                # Correct database if status is wrong
                if should_be_active and not night_mode_active:
                    logger.warning(
                        f"→ NIGHT MODE status correction: Should be ACTIVE but DB says INACTIVE. Correcting..."
                    )
                    with sqlite3.connect(DATABASE_FILE) as conn:
                        cursor = conn.cursor()
                        cursor.execute(
                            "UPDATE group_data SET night_mode_active = 1 WHERE group_chat_id = ?",
                            (GROUP_CHAT_ID,),
                        )
                        conn.commit()
                    night_mode_active = True
                elif not should_be_active and night_mode_active:
                    logger.warning(
                        f"→ NIGHT MODE status correction: Should be INACTIVE but DB says ACTIVE. Correcting..."
                    )
                    with sqlite3.connect(DATABASE_FILE) as conn:
                        cursor = conn.cursor()
                        cursor.execute(
                            "UPDATE group_data SET night_mode_active = 0 WHERE group_chat_id = ?",
                            (GROUP_CHAT_ID,),
                        )
                        conn.commit()
                    night_mode_active = False

            # Log night mode configuration
            logger.info(
                f"→ NIGHT MODE set from '{NIGHTMODE_START}' to '{NIGHTMODE_END}'"
            )

            # Log whether night mode is currently active
            if night_mode_enabled:
                if night_mode_active:
                    logger.info(
                        f"→ AUTO NIGHT MODE is ENABLED and currently ACTIVE for GROUP: '{group_name}' with MESSAGE ID: '{night_mode_message_id}'"
                    )
                else:
                    logger.info(
                        f"→ AUTO NIGHT MODE is ENABLED but currently INACTIVE (outside scheduled time)"
                    )
            else:
                logger.info(f"→ AUTO NIGHT MODE is DISABLED")

            application = ApplicationBuilder().token(TOKEN).build()

            # Store start time for uptime calculation in global variable
            global bot_start_time
            bot_start_time = datetime.now()

            # Start Web API in background thread if enabled
            if WEB_ENABLED:
                web_thread = threading.Thread(
                    target=start_web_api, args=(application.bot,), daemon=True
                )
                web_thread.start()
                logger.info("Web UI thread started")

            # Register the command handlers
            application.add_handler(CommandHandler(START_COMMAND, start))
            application.add_handler(CommandHandler(HELP_COMMAND, help))
            application.add_handler(
                CommandHandler(WELCOME_COMMAND, welcome_preview)
            )
            application.add_handler(CommandHandler(SET_GROUP_ID_COMMAND, set_group_id))
            application.add_handler(CommandHandler(TMDB_LANGUAGE_COMMAND, set_language))
            application.add_handler(
                CommandHandler(NIGHT_MODE_ENABLE_COMMAND, enable_night_mode)
            )
            application.add_handler(
                CommandHandler(NIGHT_MODE_DISABLE_COMMAND, disable_night_mode)
            )
            application.add_handler(CommandHandler(SEARCH_COMMAND, search_media))

            # Register callback query handlers for buttons
            application.add_handler(CallbackQueryHandler(handle_add_media_callback))
            application.add_error_handler(error_handler)

            # Register the message handler for new members
            application.add_handler(
                MessageHandler(
                    filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new_members
                )
            )

            # Start the night mode checker task with max_instances set to 1
            application.job_queue.run_repeating(
                night_mode_checker, interval=300, first=0
            )
            application.job_queue.run_repeating(
                refresh_group_name,
                interval=900,
                first=15,
                job_kwargs={"misfire_grace_time": 60},
            )
            application.add_handler(
                MessageHandler(
                    filters.StatusUpdate.NEW_CHAT_TITLE, group_title_changed
                )
            )

            # Register the message handler for user confirmation and general messages
            application.add_handler(
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_message)
            )

            # Start the bot's polling mechanism
            # Start the Bot
            logger.info("Bot started polling...")
        # Explicit allowed_updates: Telegram otherwise keeps the setting of the last client
        # that polled with this token, which can silently drop button clicks (callback queries)
        application.run_polling(allowed_updates=["message", "callback_query"])
    except Exception as e:
        logger.error(f"An error occurred during bot operation: {e}")
    finally:
        logger.info("Shutting down the bot.")


# Web API server function
def start_web_api(bot_instance):
    """Start the FastAPI web server in a separate thread"""
    try:
        from api.main import app, set_bot_instance

        # Pass bot instance and start time to API
        set_bot_instance(bot_instance, bot_start_time)

        logger.info(f"→ Starting Web UI on http://{WEB_HOST}:{WEB_PORT}")

        # Run uvicorn server
        uvicorn.run(
            app,
            host=WEB_HOST,
            port=WEB_PORT,
            log_level="warning",
            access_log=False,
        )
    except Exception as e:
        logger.error(f"Failed to start Web UI: {e}")


# Entry point
def main():
    try:
        # Start the bot in the main thread
        run_bot()
    except KeyboardInterrupt:
        logger.info("Bot stopped by user.")
    except Exception as e:
        logger.error(f"An unexpected error occurred: {e}")
    finally:
        logger.info("Bot has been stopped, ensuring clean shutdown.")


if __name__ == "__main__":
    main()

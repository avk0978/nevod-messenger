"""«Напомнить об обновлении» (admin panel, Обзор): a message from the node's administrator
cell to the members whose app is older than the version now in the App Store
(user request 2026-11-30, when 1.4 was approved).

Who: home cells only, never the administrator/registrar cells or an AI bot. The app version
is what the app sent at registration (1.4+); no version = an app before 1.4 = older than any
target. Language: the app's language (CELL_LANGS, sent by 1.3+); any other or unknown
language gets English (user decision 2026-11-30). The text names the version and links to
the App Store page; it is an ordinary E2E message (Node.reply_as_administrator), so it also
lands in the Обращения thread with that person, where their answer would arrive."""
import re
from typing import Optional

APP_STORE_URL = "https://apps.apple.com/app/id6805214654"

# The version an administrator types: "1.4", "1.10", "2.0.1".
_TARGET = re.compile(r"^[0-9]{1,3}(\.[0-9]{1,3}){0,2}$")
# The numeric head of a stored app_version: "1.4 (297)" -> "1.4".
_HEAD = re.compile(r"^([0-9]{1,3}(?:\.[0-9]{1,3}){0,2})")

TEXTS = {
    "en": "Hello! A new version of Nevod is out: {version}. Please update the app in the App Store: {url}",
    "uk": "Вітаємо! Вийшла нова версія Nevod: {version}. Будь ласка, оновіть застосунок в App Store: {url}",
    "ru": "Здравствуйте! Вышла новая версия Nevod: {version}. Пожалуйста, обновите приложение в App Store: {url}",
    "de": "Hallo! Eine neue Version von Nevod ist da: {version}. Bitte aktualisiere die App im App Store: {url}",
    "tr": "Merhaba! Nevod’un yeni sürümü çıktı: {version}. Lütfen uygulamayı App Store’dan güncelleyin: {url}",
    "es": "¡Hola! Hay una nueva versión de Nevod: {version}. Por favor, actualiza la app en el App Store: {url}",
    "it": "Ciao! È uscita una nuova versione di Nevod: {version}. Aggiorna l’app nell’App Store: {url}",
    "fr": "Bonjour ! Une nouvelle version de Nevod est disponible : {version}. Merci de mettre à jour l’app dans l’App Store : {url}",
}


def parse_target(value) -> Optional[tuple]:
    """The administrator's version as a comparable tuple, or None if it isn't one."""
    v = str(value or "").strip()
    if not _TARGET.match(v):
        return None
    return _as_tuple(v)


def _as_tuple(v: str) -> tuple:
    parts = [int(p) for p in v.split(".")]
    return tuple(parts + [0] * (3 - len(parts)))


def is_older(app_version: str, target: tuple) -> bool:
    """True if the stored app_version is below target. No/unreadable version = before 1.4."""
    m = _HEAD.match(str(app_version or "").strip())
    if not m:
        return True
    return _as_tuple(m.group(1)) < target


def message_lang(cell_lang: str) -> str:
    return cell_lang if cell_lang in TEXTS else "en"


def message_text(cell_lang: str, version: str) -> str:
    return TEXTS[message_lang(cell_lang)].format(version=version, url=APP_STORE_URL)

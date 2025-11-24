import os
from yt_dlp import YoutubeDL
from config import NOTES_FILE_NAME, ressources_dir
from submodules.python_helpers.helpers_python.files_mgmt import (
    try_create_dir,
    create_file_if_inexistant,
)
from submodules.python_helpers.helpers_python.Logger import Logger
from submodules.python_helpers.helpers_python.SingletonMeta import SingletonMeta
import re

# ============================================================
# Helpers
# ============================================================


def sanitize_filename(filename: str) -> str:
    """Remove potentially illegal filename characters."""
    return re.sub(r"[^a-zA-Z0-9-_]", " ", filename).strip().replace(" ", "_")


def add_to_notes(directory: str, line: str):
    path = os.path.join(directory, NOTES_FILE_NAME)
    with open(path, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def note_contains(directory: str, line: str) -> bool:
    path = os.path.join(directory, NOTES_FILE_NAME)
    if not os.path.exists(path):
        return False
    with open(path, "r", encoding="utf-8") as f:
        return any(l.strip() == line for l in f)


# ============================================================
# Core Logic using yt-dlp
# ============================================================


def download_video(url: str, save_path: str, accepted_resolutions=None):
    logger = SingletonMeta.get_instance(Logger)
    accepted_resolutions = accepted_resolutions or ["2160p", "1440p", "1080p"]

    ydl_opts = {
        "outtmpl": os.path.join(save_path, "%(title)s.%(ext)s"),
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "progress_hooks": [
            lambda d: (
                logger.log(f"[Video] Downloading {d.get('filename', '')}", level=2)
                if d["status"] == "downloading"
                else None
            )
        ],
    }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = sanitize_filename(info["title"])
            if note_contains(save_path, title):
                logger.log(f"[Video] Skipping (already downloaded): {title}", level=3)
                return
            ydl.download([url])
            add_to_notes(save_path, title)
            logger.log(f"[Video] Saved: {title}", level=1)
            return os.path.join(save_path, f"{title}.mp4")
    except Exception as e:
        logger.log(f"[Video] Error: {e}", level=4)
        return None


def download_playlist(url: str, save_path: str):
    logger = SingletonMeta.get_instance(Logger)

    ydl_opts = {
        "format": "bestvideo+bestaudio/best",
        "merge_output_format": "mp4",
        "quiet": True,
        "progress_hooks": [
            lambda d: (
                logger.log(f"[Playlist] Downloading {d.get('filename', '')}", level=2)
                if d["status"] == "downloading"
                else None
            )
        ],
    }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            for entry in info.get("entries", []):
                title = sanitize_filename(entry["title"])
                if note_contains(save_path, title):
                    logger.log(
                        f"[Playlist] Skipping (already downloaded): {title}", level=3
                    )
                    continue
                ydl.download([entry["webpage_url"]])
                add_to_notes(save_path, title)
                logger.log(f"[Playlist] Saved: {title}", level=1)
    except Exception as e:
        logger.log(f"[Playlist] Error: {e}", level=4)


def download_audio_as_mp3(url: str, save_path: str, filename: str = None):
    logger = SingletonMeta.get_instance(Logger)

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": os.path.join(save_path, "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
        "quiet": True,
        "progress_hooks": [
            lambda d: (
                logger.log(f"[Audio] Downloading {d.get('filename', '')}", level=2)
                if d["status"] == "downloading"
                else None
            )
        ],
    }

    try:
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            title = sanitize_filename(info["title"])
            final_name = filename or title
            if note_contains(save_path, title):
                logger.log(f"[Audio] Skipping (already downloaded): {title}", level=3)
                return
            if filename:
                ydl_opts["outtmpl"] = os.path.join(save_path, filename + ".mp3")
            ydl.download([url])
            add_to_notes(save_path, title)
            logger.log(f"[Audio] Saved MP3: {final_name}", level=1)
            return os.path.join(save_path, f"{final_name}.mp3")
    except Exception as e:
        logger.log(f"[Audio] Error: {e}", level=4)
        return None


# ============================================================
# MAIN for tests
# ============================================================

if __name__ == "__main__":

    # Example content
    videos = [
        # ("science", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
    ]
    playlists = [
        # ("math_course", "https://www.youtube.com/playlist?list=PLu0W_9lII9ah7DDtYtflgwMwpT3xmjXY9"),
    ]
    audios = [
        ("hard_groove", "https://www.youtube.com/watch?v=P6_OcwgO6js"),
    ]

    for category, url in videos:
        directory = os.path.join(ressources_dir, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))
        download_video(url, directory)

    for category, url in playlists:
        directory = os.path.join(ressources_dir, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))
        download_playlist(url, directory)

    for category, url in audios:
        directory = os.path.join(ressources_dir, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))
        download_audio_as_mp3(url, directory)

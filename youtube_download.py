import os
import re

from pytubefix import YouTube, Playlist
from pytubefix.cli import on_progress

from .config import NOTES_FILE_NAME, ressources_dir
from submodules.python_helpers.helpers_python.files_mgmt import *
from submodules.python_helpers.helpers_python.Logger import Logger
from submodules.python_helpers.helpers_python.SingletonMeta import SingletonMeta


# ============================================================
# Helpers
# ============================================================


def sanitize_filename(filename: str) -> str:
    """Remove potentially illegal filename characters."""
    return re.sub(r"[^a-zA-Z0-9-_]", " ", filename).strip().replace(" ", "_")


def add_to_notes(directory: str, line: str):
    path = os.path.join(directory, NOTES_FILE_NAME)
    with open(path, "a") as f:
        f.write(line + "\n")


def note_contains(directory: str, line: str) -> bool:
    path = os.path.join(directory, NOTES_FILE_NAME)
    if not os.path.exists(path):
        return False

    with open(path, "r") as f:
        for l in f:
            if l.strip() == line:
                return True
    return False


def safe_remove(path: str):
    """Remove file only if it exists."""
    if os.path.exists(path):
        try:
            os.remove(path)
        except:
            pass


# ============================================================
# Core Logic — BASIC VIDEO DOWNLOAD
# ============================================================


def download_video(
    url: str,
    save_path: str,
    accepted_resolutions=["2160p", "1440p", "1080p"],
    accepted_codecs=["vp9"],
):
    """
    Download raw video (no processing).
    Picks best matching stream.
    """
    logger = SingletonMeta.get_instance(Logger)

    try:
        yt = YouTube(url, on_progress_callback=on_progress)
        title = sanitize_filename(yt.title)

        # Skip if already downloaded (noted)
        if note_contains(save_path, title):
            logger.log(f"[Video] Skipping (already downloaded): {title}", level=3)
            return

        filename = sanitize_filename(title) + ".mp4"
        filepath = os.path.join(save_path, filename)

        # Pick best stream that matches accepted resolution & codec
        matched = None
        for stream in yt.streams.filter(progressive=True):
            if stream.resolution in accepted_resolutions:
                matched = stream
                break

        if matched is None:
            # fallback: best progressive mp4
            matched = (
                yt.streams.filter(progressive=True)
                .order_by("resolution")
                .desc()
                .first()
            )

        if matched is None:
            logger.log(f"[Video] No progressive mp4 streams found for {title}", level=4)
            return

        logger.log(f"[Video] Downloading {title} ({matched.resolution})", level=1)

        matched.download(output_path=save_path, filename=filename)

        add_to_notes(save_path, title)
        logger.log(f"[Video] Saved: {filepath}", level=1)

        return filepath

    except Exception as e:
        logger.log(f"[Video] Error: {e}", level=4)
        return None


# ============================================================
# BASIC PLAYLIST DOWNLOAD
# ============================================================


def download_playlist(
    url: str,
    save_path: str,
    accepted_resolutions=["2160p", "1440p", "1080p"],
    accepted_codecs=["vp9"],
):
    logger = SingletonMeta.get_instance(Logger)

    try:
        pl = Playlist(url)

        for yt in pl.videos:
            title = sanitize_filename(yt.title)

            if note_contains(save_path, title):
                logger.log(f"[Playlist] Skipping (exists): {title}", level=3)
                continue

            logger.log(f"[Playlist] Downloading: {title}", level=1)

            download_video(
                yt.watch_url,
                save_path,
                accepted_resolutions,
                accepted_codecs,
            )

    except Exception as e:
        logger.log(f"Critical error in playlist download: {e}", level=4)


# ============================================================
# AUDIO → MP3 DOWNLOAD
# ============================================================


def download_audio_as_mp3(
    url: str,
    save_path: str,
    filename: str | None = None,
    use_notes: bool = True,
):
    """
    Download ONLY the audio in the best quality,
    convert it to .mp3, and save it.
    """
    logger = SingletonMeta.get_instance(Logger)
    temp_audio_path = None

    try:
        yt = YouTube(url, on_progress_callback=on_progress)
        video_title = sanitize_filename(yt.title)

        # Skip if already downloaded
        if use_notes and note_contains(save_path, video_title):
            logger.log(f"[Audio] Skipping (already done): {video_title}", level=3)
            return

        # Determine final filename
        if filename is None:
            filename = video_title

        mp3_path = os.path.join(save_path, filename + ".mp3")
        temp_audio_path = os.path.join(save_path, filename + ".tmp")

        # Pick best audio stream
        best_audio = yt.streams.filter(only_audio=True).order_by("abr").desc().first()

        if not best_audio:
            logger.log(f"[Audio] No audio streams found for {url}", level=4)
            return

        logger.log(
            f"[Audio] Best audio: {best_audio.mime_type}, {best_audio.abr}",
            level=2,
        )

        # Download temporary file
        best_audio.download(
            output_path=save_path,
            filename=filename + ".tmp",
        )

        # Convert to MP3 using ffmpeg-based helper
        convert_video(
            temp_audio_path,
            temp_audio_path.split(".")[-1],
            "mp3",
            mp3_path,
        )

        safe_remove(temp_audio_path)

        if use_notes:
            add_to_notes(save_path, video_title)

        logger.log(f"[Audio] Saved MP3: {mp3_path}", level=1)
        return mp3_path

    except Exception as e:
        logger.log(f"[Audio] Critical error: {e}", level=4)
        safe_remove(temp_audio_path)
        return None


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":
    save_root = os.path.join(ressources_dir, "vid")

    # -----------------------------------------
    # Dummy examples
    # -----------------------------------------

    # Format: [("category_name", "youtube_url"), ...]
    videos = [
        ("science", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        ("music_video", "https://www.youtube.com/watch?v=9bZkp7q19f0"),
    ]

    playlists = [
        ("math_course", "https://www.youtube.com/playlist?list=PLxxxxxx123123"),
    ]

    audios = [
        ("podcasts", "https://www.youtube.com/watch?v=jNQXAC9IVRw"),
        ("lectures", "https://www.youtube.com/watch?v=aqz-KE-bpKQ"),
    ]

    # -----------------------------------------
    # VIDEO DOWNLOADS
    # -----------------------------------------
    for category, url in videos:
        directory = os.path.join(save_root, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))

        download_video(url, directory)

    # -----------------------------------------
    # PLAYLIST DOWNLOADS
    # -----------------------------------------
    for category, url in playlists:
        directory = os.path.join(save_root, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))

        download_playlist(url, directory)

    # -----------------------------------------
    # AUDIO-ONLY DOWNLOADS (MP3)
    # -----------------------------------------
    for category, url in audios:
        directory = os.path.join(save_root, category)
        try_create_dir(directory)
        create_file_if_inexistant(os.path.join(directory, NOTES_FILE_NAME))

        # auto filename (based on video title)
        download_audio_as_mp3(
            url=url,
            save_path=directory,
            filename=None,
            use_notes=True,
        )

"""
File management service for deletion and file operations
"""

import asyncio
import logging
import mimetypes
import os
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class FileManager:
    """Manages file operations like deletion and preview"""

    async def delete_files(self, file_paths: List[str]) -> List[str]:
        """Delete specified files and return list of successfully deleted files"""
        deleted_files = []

        for file_path in file_paths:
            try:
                path_obj = Path(file_path)
                if path_obj.exists() and path_obj.is_file():
                    # Move to recycle bin on Windows, or delete directly on other systems
                    if os.name == "nt":
                        # On Windows, try to use send2trash for safer deletion
                        try:
                            import send2trash

                            send2trash.send2trash(str(path_obj))
                        except ImportError:
                            # Fallback to direct deletion
                            path_obj.unlink()
                    else:
                        path_obj.unlink()

                    deleted_files.append(file_path)
                    logger.info(f"Deleted file: {file_path}")
                else:
                    logger.warning(f"File not found or not a file: {file_path}")

            except Exception as e:
                logger.error(f"Error deleting file {file_path}: {e}")
                continue

            # Small delay to prevent system overload
            await asyncio.sleep(0.001)

        return deleted_files

    def get_file_info(self, file_path: str) -> Dict[str, Any]:
        """Get detailed file information"""
        try:
            path_obj = Path(file_path)
            if not path_obj.exists():
                return {"error": "File not found"}

            stat = path_obj.stat()
            mime_type, _ = mimetypes.guess_type(file_path)

            return {
                "path": file_path,
                "name": path_obj.name,
                "size": stat.st_size,
                "size_mb": stat.st_size / (1024 * 1024),
                "modified": stat.st_mtime,
                "mime_type": mime_type,
                "extension": path_obj.suffix.lower(),
                "is_image": self._is_image_file(path_obj),
                "is_video": self._is_video_file(path_obj),
                "is_audio": self._is_audio_file(path_obj),
            }

        except Exception as e:
            logger.error(f"Error getting file info for {file_path}: {e}")
            return {"error": str(e)}

    def _is_image_file(self, path: Path) -> bool:
        """Check if file is an image"""
        image_extensions = {
            ".jpg",
            ".jpeg",
            ".png",
            ".gif",
            ".bmp",
            ".webp",
            ".tiff",
            ".svg",
        }
        return path.suffix.lower() in image_extensions

    def _is_video_file(self, path: Path) -> bool:
        """Check if file is a video"""
        video_extensions = {
            ".mp4",
            ".avi",
            ".mkv",
            ".mov",
            ".wmv",
            ".flv",
            ".webm",
            ".m4v",
        }
        return path.suffix.lower() in video_extensions

    def _is_audio_file(self, path: Path) -> bool:
        """Check if file is audio"""
        audio_extensions = {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"}
        return path.suffix.lower() in audio_extensions

    async def open_file(self, file_path: str) -> bool:
        """Open file with default application"""
        try:
            path_obj = Path(file_path)
            if not path_obj.exists():
                logger.warning(f"File not found: {file_path}")
                return False

            if os.name == "nt":  # Windows
                os.startfile(str(path_obj))
            elif os.name == "posix":  # macOS and Linux
                if "darwin" in os.uname().sysname.lower():  # macOS
                    os.system(f'open "{path_obj}"')
                else:  # Linux
                    os.system(f'xdg-open "{path_obj}"')
            else:
                logger.error(f"Unsupported operating system: {os.name}")
                return False

            logger.info(f"Opened file: {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error opening file {file_path}: {e}")
            return False

    async def show_in_folder(self, file_path: str) -> bool:
        """Show file in folder explorer"""
        try:
            path_obj = Path(file_path)
            if not path_obj.exists():
                logger.warning(f"File not found: {file_path}")
                return False

            if os.name == "nt":  # Windows
                os.system(f'explorer /select,"{path_obj}"')
            elif os.name == "posix":  # macOS and Linux
                if "darwin" in os.uname().sysname.lower():  # macOS
                    os.system(f'open -R "{path_obj}"')
                else:  # Linux
                    # Open parent directory (most Linux file managers don't support select)
                    parent_dir = path_obj.parent
                    os.system(f'xdg-open "{parent_dir}"')
            else:
                logger.error(f"Unsupported operating system: {os.name}")
                return False

            logger.info(f"Showed in folder: {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error showing file in folder {file_path}: {e}")
            return False

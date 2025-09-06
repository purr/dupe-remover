"""
File management service for deletion and file operations with concurrent processing
"""

import asyncio
import mimetypes
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List

from app.utils.logger import logger


class FileManager:
    """Manages file operations like deletion and preview with concurrent processing"""

    def __init__(self, max_workers: int = None):
        # Use more workers for file operations (deletion/recycle bin operations)
        self.max_workers = max_workers or min(64, (os.cpu_count() or 1) * 8)

    async def delete_files(
        self, file_paths: List[str], use_recycle_bin: bool = True
    ) -> List[str]:
        """Delete specified files concurrently and return list of successfully deleted files"""
        if not file_paths:
            return []

        # Process files in larger batches for better performance
        batch_size = min(100, len(file_paths))
        deleted_files = []

        logger.info(
            f"Starting deletion of {len(file_paths)} files using {self.max_workers} workers in batches of {batch_size}"
        )

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            for i in range(0, len(file_paths), batch_size):
                batch = file_paths[i : i + batch_size]

                # Process batch concurrently
                tasks = [
                    asyncio.get_event_loop().run_in_executor(
                        executor, self._delete_file_sync, file_path, use_recycle_bin
                    )
                    for file_path in batch
                ]

                # Wait for batch completion
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                for j, result in enumerate(batch_results):
                    if isinstance(result, Exception):
                        logger.error(f"Error deleting file {batch[j]}: {result}")
                        continue

                    if result:  # result is the file path if successful, None if failed
                        deleted_files.append(result)

        success_rate = (len(deleted_files) / len(file_paths)) * 100 if file_paths else 0
        logger.success(
            f"Deletion complete: {len(deleted_files)}/{len(file_paths)} files ({success_rate:.1f}% success rate)"
        )
        return deleted_files

    def _delete_file_sync(self, file_path: str, use_recycle_bin: bool = True) -> str:
        """Delete a single file synchronously (for thread pool execution)"""
        try:
            path_obj = Path(file_path)
            if not path_obj.exists() or not path_obj.is_file():
                logger.warning(f"File not found or not a file: {file_path}")
                return None

            if use_recycle_bin:
                # Try to move to recycle bin/trash
                try:
                    import send2trash

                    send2trash.send2trash(str(path_obj))
                    logger.info(f"Moved to recycle bin: {file_path}")
                except ImportError:
                    logger.warning(
                        "send2trash not available, falling back to permanent deletion"
                    )
                    path_obj.unlink()
                    logger.info(f"Permanently deleted: {file_path}")
                except Exception as e:
                    logger.error(
                        f"Error moving to recycle bin {file_path}: {e}, trying permanent deletion"
                    )
                    path_obj.unlink()
                    logger.info(f"Permanently deleted: {file_path}")
            else:
                # Permanent deletion
                path_obj.unlink()
                logger.info(f"Permanently deleted: {file_path}")

            return file_path

        except Exception as e:
            logger.error(f"Error deleting file {file_path}: {e}")
            return None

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

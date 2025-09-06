"""
File scanning service with dual hash algorithms
"""

import asyncio
import hashlib
import logging
import os
from pathlib import Path
from typing import AsyncGenerator, Dict, List

from app.models.scan_result import FileInfo, ScanProgress

logger = logging.getLogger(__name__)


class FileScanner:
    """Scans folders recursively and hashes files with MD5 and SHA256"""

    def __init__(self):
        self.files: List[FileInfo] = []
        self.supported_extensions = {
            ".jpg",
            ".jpeg",
            ".png",
            ".gif",
            ".bmp",
            ".webp",
            ".tiff",  # Images
            ".mp4",
            ".avi",
            ".mkv",
            ".mov",
            ".wmv",
            ".flv",
            ".webm",  # Videos
            ".mp3",
            ".wav",
            ".flac",
            ".aac",
            ".ogg",
            ".m4a",  # Audio
            ".pdf",
            ".doc",
            ".docx",
            ".txt",
            ".rtf",  # Documents
            ".zip",
            ".rar",
            ".7z",
            ".tar",
            ".gz",  # Archives
        }

    async def scan_folder(self, folder_path: str) -> AsyncGenerator[ScanProgress, None]:
        """Scan folder recursively and yield progress updates"""
        self.files.clear()
        folder = Path(folder_path)

        # First pass: count files
        all_files = []
        for file_path in folder.rglob("*"):
            if file_path.is_file() and not self._should_skip_file(file_path):
                all_files.append(file_path)

        total_files = len(all_files)
        logger.info(f"Found {total_files} files to process")

        # Second pass: process files
        for i, file_path in enumerate(all_files):
            try:
                # Update progress
                progress = ScanProgress(
                    current_file=str(file_path),
                    files_processed=i,
                    total_files=total_files,
                    progress_percent=(i / total_files) * 100 if total_files > 0 else 0,
                    message=f"Processing: {file_path.name}",
                )
                yield progress

                # Hash the file
                md5_hash, sha256_hash = await self._hash_file(file_path)

                # Create file info
                file_info = FileInfo.from_path(file_path, md5_hash, sha256_hash)
                self.files.append(file_info)

                # Small delay to prevent UI blocking
                await asyncio.sleep(0.001)

            except Exception as e:
                logger.warning(f"Error processing {file_path}: {e}")
                continue

        # Final progress
        yield ScanProgress(
            files_processed=total_files,
            total_files=total_files,
            progress_percent=100,
            message=f"Processed {len(self.files)} files successfully",
        )

    def _should_skip_file(self, file_path: Path) -> bool:
        """Check if file should be skipped"""
        # Skip hidden files and system files
        if file_path.name.startswith("."):
            return True

        # Skip very small files (likely not duplicates worth removing)
        try:
            if file_path.stat().st_size < 1024:  # Less than 1KB
                return True
        except OSError:
            return True

        # Skip system directories on Windows
        if os.name == "nt":
            system_dirs = {
                "System32",
                "Windows",
                "Program Files",
                "Program Files (x86)",
            }
            if any(part in system_dirs for part in file_path.parts):
                return True

        return False

    async def _hash_file(self, file_path: Path) -> tuple[str, str]:
        """Calculate MD5 and SHA256 hashes for a file"""
        md5_hasher = hashlib.md5()
        sha256_hasher = hashlib.sha256()

        try:
            with open(file_path, "rb") as f:
                # Read in chunks to handle large files
                while chunk := f.read(8192):
                    md5_hasher.update(chunk)
                    sha256_hasher.update(chunk)
                    # Allow other tasks to run
                    await asyncio.sleep(0)

            return md5_hasher.hexdigest(), sha256_hasher.hexdigest()

        except Exception as e:
            logger.error(f"Error hashing file {file_path}: {e}")
            # Return empty hashes for failed files
            return "", ""

    def get_files(self) -> List[FileInfo]:
        """Get all scanned files"""
        return self.files.copy()

    def get_file_count(self) -> int:
        """Get number of scanned files"""
        return len(self.files)

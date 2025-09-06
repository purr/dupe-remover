"""
File scanning service with dual hash algorithms and concurrent processing
"""

import asyncio
import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import AsyncGenerator, Dict, List

from app.models.scan_result import FileInfo, ScanProgress
from app.utils.logger import logger


class FileScanner:
    """Scans folders recursively and hashes files with MD5 and SHA256 using concurrent processing"""

    def __init__(self, max_workers: int = None):
        self.files: List[FileInfo] = []
        self.max_workers = max_workers or min(32, (os.cpu_count() or 1) + 4)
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
        """Scan folder recursively and yield progress updates with concurrent processing"""
        self.files.clear()
        folder = Path(folder_path)

        # First pass: fast file discovery using os.scandir for better performance
        yield ScanProgress(message="Discovering files...", progress_percent=0)
        all_files = await self._discover_files_fast(folder)
        total_files = len(all_files)
        logger.info(f"Found {total_files} files to process")

        if total_files == 0:
            yield ScanProgress(
                files_processed=0,
                total_files=0,
                progress_percent=100,
                message="No files found to process",
            )
            return

        # Group files by size for pre-filtering (identical files must have same size)
        yield ScanProgress(message="Grouping files by size...", progress_percent=5)
        size_groups = await self._group_files_by_size(all_files)

        # Only process files that have potential duplicates (same size)
        files_to_process = []
        for size, file_list in size_groups.items():
            if len(file_list) > 1:  # Only process if multiple files have same size
                files_to_process.extend(file_list)

        # Add single files back (for completeness, but they won't have duplicates)
        for size, file_list in size_groups.items():
            if len(file_list) == 1:
                files_to_process.extend(file_list)

        actual_files_to_process = len(files_to_process)
        logger.info(f"Processing {actual_files_to_process} files after size filtering")

        # Process files in concurrent batches
        batch_size = min(50, max(10, actual_files_to_process // 10))
        processed_count = 0

        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            for i in range(0, actual_files_to_process, batch_size):
                batch = files_to_process[i : i + batch_size]

                # Process batch concurrently
                tasks = [
                    asyncio.get_event_loop().run_in_executor(
                        executor, self._process_file_sync, file_path
                    )
                    for file_path in batch
                ]

                # Wait for batch completion and update progress
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)

                for j, result in enumerate(batch_results):
                    if isinstance(result, Exception):
                        logger.warning(f"Error processing {batch[j]}: {result}")
                        continue

                    if result:  # result is FileInfo or None
                        self.files.append(result)

                    processed_count += 1

                    # Yield progress every few files to avoid too many updates
                    if (
                        processed_count % 5 == 0
                        or processed_count == actual_files_to_process
                    ):
                        progress_percent = (
                            10 + (processed_count / actual_files_to_process) * 85
                        )
                        yield ScanProgress(
                            current_file=str(batch[j]) if j < len(batch) else "",
                            files_processed=processed_count,
                            total_files=actual_files_to_process,
                            progress_percent=progress_percent,
                            message=f"Processed {processed_count}/{actual_files_to_process} files",
                        )

        # Final progress
        yield ScanProgress(
            files_processed=processed_count,
            total_files=actual_files_to_process,
            progress_percent=100,
            message=f"Successfully processed {len(self.files)} files",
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

    async def _discover_files_fast(self, folder: Path) -> List[Path]:
        """Fast file discovery using os.scandir for better performance"""
        files = []

        def _scan_dir_sync(dir_path: Path):
            """Synchronous directory scanning for thread pool execution"""
            local_files = []
            try:
                with os.scandir(dir_path) as entries:
                    for entry in entries:
                        if entry.is_file(follow_symlinks=False):
                            file_path = Path(entry.path)
                            if not self._should_skip_file(file_path):
                                local_files.append(file_path)
                        elif entry.is_dir(follow_symlinks=False):
                            # Recursively scan subdirectories
                            local_files.extend(_scan_dir_sync(Path(entry.path)))
            except (PermissionError, OSError) as e:
                logger.warning(f"Cannot access directory {dir_path}: {e}")
            return local_files

        # Use thread pool for directory scanning to avoid blocking
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=4) as executor:
            files = await loop.run_in_executor(executor, _scan_dir_sync, folder)

        return files

    async def _group_files_by_size(self, files: List[Path]) -> Dict[int, List[Path]]:
        """Group files by size for pre-filtering"""
        size_groups = {}

        def _get_file_sizes_sync(file_list: List[Path]) -> Dict[int, List[Path]]:
            """Get file sizes synchronously for thread pool execution"""
            groups = {}
            for file_path in file_list:
                try:
                    size = file_path.stat().st_size
                    if size not in groups:
                        groups[size] = []
                    groups[size].append(file_path)
                except OSError:
                    continue
            return groups

        # Use thread pool for stat operations
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=4) as executor:
            size_groups = await loop.run_in_executor(
                executor, _get_file_sizes_sync, files
            )

        return size_groups

    def _process_file_sync(self, file_path: Path) -> FileInfo:
        """Process a single file synchronously (for thread pool execution)"""
        try:
            # Hash the file
            md5_hash, sha256_hash = self._hash_file_sync(file_path)

            if not md5_hash or not sha256_hash:
                return None

            # Create file info
            return FileInfo.from_path(file_path, md5_hash, sha256_hash)

        except Exception as e:
            logger.warning(f"Error processing {file_path}: {e}")
            return None

    def _hash_file_sync(self, file_path: Path) -> tuple[str, str]:
        """Calculate MD5 and SHA256 hashes synchronously with optimized buffer size"""
        md5_hasher = hashlib.md5()
        sha256_hasher = hashlib.sha256()

        try:
            # Use larger buffer for better performance on large files
            buffer_size = 65536  # 64KB buffer
            with open(file_path, "rb") as f:
                while chunk := f.read(buffer_size):
                    md5_hasher.update(chunk)
                    sha256_hasher.update(chunk)

            return md5_hasher.hexdigest(), sha256_hasher.hexdigest()

        except Exception as e:
            logger.error(f"Error hashing file {file_path}: {e}")
            return "", ""

    async def _hash_file(self, file_path: Path) -> tuple[str, str]:
        """Calculate MD5 and SHA256 hashes for a file (async wrapper for sync version)"""
        # Use the optimized sync version in a thread pool
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=1) as executor:
            return await loop.run_in_executor(executor, self._hash_file_sync, file_path)

    def get_files(self) -> List[FileInfo]:
        """Get all scanned files"""
        return self.files.copy()

    def get_file_count(self) -> int:
        """Get number of scanned files"""
        return len(self.files)

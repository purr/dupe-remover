"""
Data models for scan results and progress tracking
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class FileInfo(BaseModel):
    """Information about a file"""

    path: str
    size: int
    modified_time: float
    md5_hash: str
    sha256_hash: str
    file_type: str

    @classmethod
    def from_path(cls, file_path: Path, md5_hash: str, sha256_hash: str):
        """Create FileInfo from a file path"""
        stat = file_path.stat()
        return cls(
            path=str(file_path),
            size=stat.st_size,
            modified_time=stat.st_mtime,
            md5_hash=md5_hash,
            sha256_hash=sha256_hash,
            file_type=file_path.suffix.lower(),
        )

    @property
    def size_mb(self) -> float:
        """File size in MB"""
        return self.size / (1024 * 1024)

    @property
    def modified_date(self) -> str:
        """Formatted modification date"""
        return datetime.fromtimestamp(self.modified_time).strftime("%Y-%m-%d %H:%M:%S")

    def dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "path": self.path,
            "size": self.size,
            "size_mb": self.size_mb,
            "modified_time": self.modified_time,
            "modified_date": self.modified_date,
            "md5_hash": self.md5_hash,
            "sha256_hash": self.sha256_hash,
            "file_type": self.file_type,
        }


class DuplicateGroup(BaseModel):
    """A group of duplicate files"""

    hash_key: str  # Combined hash key (md5_sha256)
    files: List[FileInfo]
    total_size: int

    @property
    def size_mb(self) -> float:
        """Total size in MB"""
        return self.total_size / (1024 * 1024)

    @property
    def wasted_space_mb(self) -> float:
        """Wasted space (all duplicates except one) in MB"""
        if len(self.files) <= 1:
            return 0
        return (self.total_size * (len(self.files) - 1)) / (1024 * 1024)

    def dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "hash_key": self.hash_key,
            "files": [file.dict() for file in self.files],
            "total_size": self.total_size,
            "size_mb": self.size_mb,
            "wasted_space_mb": self.wasted_space_mb,
            "file_count": len(self.files),
        }


class ScanProgress(BaseModel):
    """Progress information during scanning"""

    type: str = "progress"
    current_file: Optional[str] = None
    files_processed: int = 0
    total_files: Optional[int] = None
    progress_percent: float = 0.0
    message: str = ""

    def dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "type": self.type,
            "current_file": self.current_file,
            "files_processed": self.files_processed,
            "total_files": self.total_files,
            "progress_percent": self.progress_percent,
            "message": self.message,
        }

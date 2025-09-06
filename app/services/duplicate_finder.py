"""
Duplicate file finder service
"""

import logging
from collections import defaultdict
from typing import Dict, List

from app.models.scan_result import DuplicateGroup, FileInfo

logger = logging.getLogger(__name__)


class DuplicateFinder:
    """Finds duplicate files based on hash comparisons"""

    def __init__(self):
        self.duplicate_groups: List[DuplicateGroup] = []

    def find_duplicates(self, files: List[FileInfo]) -> List[DuplicateGroup]:
        """Find duplicate files using both MD5 and SHA256 hashes"""
        self.duplicate_groups.clear()

        # Group files by combined hash (MD5 + SHA256 for better accuracy)
        hash_groups = defaultdict(list)

        for file_info in files:
            # Skip files with failed hashing (empty hashes)
            if not file_info.md5_hash or not file_info.sha256_hash:
                continue

            # Use combined hash as key for maximum accuracy
            combined_hash = f"{file_info.md5_hash}_{file_info.sha256_hash}"
            hash_groups[combined_hash].append(file_info)

        # Find groups with more than one file (duplicates)
        for hash_key, file_group in hash_groups.items():
            if len(file_group) > 1:
                # Sort files by modification time (oldest first)
                file_group.sort(key=lambda f: f.modified_time)

                # Calculate total size
                total_size = file_group[0].size  # All files have same size

                duplicate_group = DuplicateGroup(
                    hash_key=hash_key, files=file_group, total_size=total_size
                )
                self.duplicate_groups.append(duplicate_group)

        # Sort by wasted space (largest first)
        self.duplicate_groups.sort(key=lambda g: g.wasted_space_mb, reverse=True)

        logger.info(f"Found {len(self.duplicate_groups)} duplicate groups")
        return self.duplicate_groups

    def get_results(self) -> List[DuplicateGroup]:
        """Get current duplicate groups"""
        return self.duplicate_groups.copy()

    def reset(self):
        """Reset duplicate groups"""
        self.duplicate_groups.clear()

    def get_total_wasted_space(self) -> float:
        """Get total wasted space in MB"""
        return sum(group.wasted_space_mb for group in self.duplicate_groups)

    def get_duplicate_count(self) -> int:
        """Get total number of duplicate files"""
        return sum(len(group.files) - 1 for group in self.duplicate_groups)

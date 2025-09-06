"""
Duplicate file finder service with optimized processing
"""

from collections import defaultdict
from typing import List

from app.models.scan_result import DuplicateGroup, FileInfo
from app.utils.logger import logger


class DuplicateFinder:
    """Finds duplicate files based on hash comparisons"""

    def __init__(self):
        self.duplicate_groups: List[DuplicateGroup] = []

    def find_duplicates(self, files: List[FileInfo]) -> List[DuplicateGroup]:
        """Find duplicate files using both MD5 and SHA256 hashes with optimized processing"""
        self.duplicate_groups.clear()

        if not files:
            logger.info("No files to process for duplicates")
            return self.duplicate_groups

        # Pre-filter: Group files by size first (much faster than hash comparison)
        logger.info(f"Processing {len(files)} files for duplicates")
        size_groups = defaultdict(list)

        for file_info in files:
            # Skip files with failed hashing (empty hashes)
            if not file_info.md5_hash or not file_info.sha256_hash:
                continue
            size_groups[file_info.size].append(file_info)

        # Only process size groups with multiple files
        potential_duplicates = []
        for size, file_list in size_groups.items():
            if len(file_list) > 1:
                potential_duplicates.extend(file_list)

        logger.info(
            f"Found {len(potential_duplicates)} potential duplicates after size filtering"
        )

        # Group potential duplicates by combined hash (MD5 + SHA256 for better accuracy)
        hash_groups = defaultdict(list)

        for file_info in potential_duplicates:
            # Use combined hash as key for maximum accuracy
            combined_hash = f"{file_info.md5_hash}_{file_info.sha256_hash}"
            hash_groups[combined_hash].append(file_info)

        # Find groups with more than one file (actual duplicates)
        duplicate_count = 0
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
                duplicate_count += len(file_group)

        # Sort by wasted space (largest first) for better user experience
        self.duplicate_groups.sort(key=lambda g: g.wasted_space_mb, reverse=True)

        logger.info(
            f"Found {len(self.duplicate_groups)} duplicate groups containing {duplicate_count} files"
        )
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

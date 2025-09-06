// Duplicate File Remover - Frontend JavaScript

class DuplicateRemover {
    constructor() {
        this.websocket = null;
        this.selectedFiles = new Set();
        this.duplicateGroups = [];

        this.initializeElements();
        this.bindEvents();
        this.connectWebSocket();
        this.loadSettings();
    }

    initializeElements() {
        // Form elements
        this.scanForm = document.getElementById('scan-form');
        this.folderPathInput = document.getElementById('folder-path');
        this.browseBtn = document.getElementById('browse-btn');
        this.scanBtn = document.getElementById('scan-btn');

        // Progress elements
        this.progressSection = document.getElementById('progress-section');
        this.progressBar = document.getElementById('progress-bar');
        this.progressText = document.getElementById('progress-text');
        this.progressPercent = document.getElementById('progress-percent');
        this.currentFile = document.getElementById('current-file');

        // Results elements
        this.resultsSection = document.getElementById('results-section');
        this.duplicateGroupsContainer = document.getElementById('duplicate-groups-container');
        this.statusIndicator = document.getElementById('status-indicator');

        // Stats elements
        this.duplicateGroupsCount = document.getElementById('duplicate-groups');
        this.duplicateFilesCount = document.getElementById('duplicate-files');
        this.wastedSpaceCount = document.getElementById('wasted-space');

        // Action buttons
        this.selectNoneBtn = document.getElementById('select-none-btn');
        this.selectDuplicatesBtn = document.getElementById('select-duplicates-btn');
        this.deleteSelectedBtn = document.getElementById('delete-selected-btn');

        // Modals
        this.loadingModal = document.getElementById('loading-modal');
        this.loadingText = document.getElementById('loading-text');
        this.previewModal = document.getElementById('preview-modal');
        this.previewContent = document.getElementById('preview-content');
        this.previewTitle = document.getElementById('preview-title');
        this.closePreviewBtn = document.getElementById('close-preview');

        // Settings modal
        this.settingsModal = document.getElementById('settings-modal');
        this.settingsBtn = document.getElementById('settings-btn');
        this.closeSettingsBtn = document.getElementById('close-settings');
        this.cancelSettingsBtn = document.getElementById('cancel-settings');
        this.saveSettingsBtn = document.getElementById('save-settings');
        this.recycleOption = document.getElementById('recycle-option');
        this.permanentOption = document.getElementById('permanent-option');
    }

    bindEvents() {
        // Form submission
        this.scanForm.addEventListener('submit', (e) => this.handleScan(e));

        // Browse button (Note: File system access is limited in browsers)
        this.browseBtn.addEventListener('click', () => this.showFolderHint());

        // Bulk action buttons
        this.selectNoneBtn.addEventListener('click', () => this.selectNone());
        this.selectDuplicatesBtn.addEventListener('click', () => this.selectAllDuplicates());
        this.deleteSelectedBtn.addEventListener('click', () => this.deleteSelected());

        // Preview modal
        this.closePreviewBtn.addEventListener('click', () => this.closePreview());
        this.previewModal.addEventListener('click', (e) => {
            if (e.target === this.previewModal) this.closePreview();
        });

        // Settings modal
        this.settingsBtn.addEventListener('click', () => this.openSettings());
        this.closeSettingsBtn.addEventListener('click', () => this.closeSettings());
        this.cancelSettingsBtn.addEventListener('click', () => this.closeSettings());
        this.saveSettingsBtn.addEventListener('click', () => this.saveSettings());
        this.settingsModal.addEventListener('click', (e) => {
            if (e.target === this.settingsModal) this.closeSettings();
        });
    }

    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws`;

        this.websocket = new WebSocket(wsUrl);

        this.websocket.onopen = () => {
            console.log('WebSocket connected');
        };

        this.websocket.onmessage = (event) => {
            const data = JSON.parse(event.data);
            this.handleWebSocketMessage(data);
        };

        this.websocket.onclose = () => {
            console.log('WebSocket disconnected');
            // Attempt to reconnect after 3 seconds
            setTimeout(() => this.connectWebSocket(), 3000);
        };

        this.websocket.onerror = (error) => {
            console.error('WebSocket error:', error);
        };
    }

    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'progress':
                this.updateProgress(data);
                break;
            case 'status':
                this.updateStatus(data.message, data.progress || 0);
                break;
            case 'complete':
                this.handleScanComplete(data);
                break;
            case 'error':
                this.handleError(data.message);
                break;
        }
    }

    async handleScan(e) {
        e.preventDefault();

        const folderPath = this.folderPathInput.value.trim();
        if (!folderPath) {
            this.showError('Please enter a folder path');
            return;
        }

        try {
            this.startScan();

            const formData = new FormData();
            formData.append('folder_path', folderPath);

            const response = await fetch('/api/scan', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            console.log('Scan started:', result);

        } catch (error) {
            this.handleError(`Error starting scan: ${error.message}`);
        }
    }

    startScan() {
        this.scanBtn.disabled = true;
        this.scanBtn.innerHTML = '<i class="fas fa-spinner fa-spin mr-2"></i>Scanning...';
        this.progressSection.classList.remove('hidden');
        this.resultsSection.classList.add('hidden');
        this.updateStatus('Scanning...', 0);
        this.selectedFiles.clear();

        // Reset statistics while scanning
        this.duplicateGroupsCount.textContent = '0';
        this.duplicateFilesCount.textContent = '0';
        this.wastedSpaceCount.textContent = '0.0 MB';
    }

    updateProgress(data) {
        const percent = Math.round(data.progress_percent);

        this.progressBar.style.width = `${percent}%`;
        this.progressPercent.textContent = `${percent}%`;
        this.progressText.textContent = data.message || 'Processing...';

        if (data.current_file) {
            this.currentFile.textContent = `Current: ${this.getFileName(data.current_file)}`;
        }
    }

    updateStatus(message, progress) {
        this.statusIndicator.textContent = message;
        this.statusIndicator.className = 'px-3 py-1 rounded-full text-sm status-scanning';

        if (progress) {
            this.updateProgress({ progress_percent: progress, message });
        }
    }

    async handleScanComplete(data) {
        this.scanBtn.disabled = false;
        this.scanBtn.innerHTML = '<i class="fas fa-search mr-2"></i>Start Scan';
        this.updateStatus('Scan Complete', 100);
        this.statusIndicator.className = 'px-3 py-1 rounded-full text-sm status-complete';

        // Load results
        await this.loadResults();
    }

    async loadResults() {
        try {
            const response = await fetch('/api/results');
            const data = await response.json();

            this.duplicateGroups = data.duplicates || [];
            this.displayResults(true); // Auto-select on initial load

        } catch (error) {
            this.handleError(`Error loading results: ${error.message}`);
        }
    }

    displayResults(autoSelect = false) {
        if (this.duplicateGroups.length === 0) {
            this.showNoResults();
            return;
        }

        // Update stats
        const totalFiles = this.duplicateGroups.reduce((sum, group) => sum + group.file_count, 0);
        const totalWastedSpace = this.duplicateGroups.reduce((sum, group) => sum + group.wasted_space_mb, 0);

        this.duplicateGroupsCount.textContent = this.duplicateGroups.length;
        this.duplicateFilesCount.textContent = totalFiles;
        this.wastedSpaceCount.textContent = `${totalWastedSpace.toFixed(1)} MB`;

        // Clean up selection state if not auto-selecting
        if (!autoSelect) {
            this.cleanupSelectionState();
        }

        // Display groups
        this.duplicateGroupsContainer.innerHTML = '';
        this.duplicateGroups.forEach((group, index) => {
            this.createDuplicateGroupElement(group, index);
        });

        // Auto-select duplicates only on initial load
        if (autoSelect) {
            this.autoSelectDuplicates();
        } else {
            // Restore valid selections after DOM regeneration
            this.restoreValidSelections();
        }

        // Initialize selection counts
        this.updateAllGroupSelectionCounts();

        this.resultsSection.classList.remove('hidden');
        this.progressSection.classList.add('hidden');
    }

    createDuplicateGroupElement(group, index) {
        const groupElement = document.createElement('div');
        groupElement.className = 'duplicate-group';
        groupElement.setAttribute('data-group-index', index);

        groupElement.innerHTML = `
            <div class="duplicate-group-header p-4 cursor-pointer" data-group="${index}">
                <div class="flex justify-between items-center">
                    <div class="flex items-center space-x-3">
                        <i class="fas fa-chevron-down group-toggle-icon transition-transform duration-200"></i>
                        <div>
                            <p class="text-gray-300 text-base font-medium">
                                ${group.file_count} files • ${group.size_mb.toFixed(1)} MB each •
                                ${group.wasted_space_mb.toFixed(1)} MB wasted
                                ${group.file_count > 100 ? '<span class="ml-2 px-2 py-1 bg-red-600 text-white text-xs rounded">ALL FILES MODE</span>' : ''}
                            </p>
                            <p class="text-gray-500 text-sm group-selection-count">
                                <span class="selected-count">0</span> of ${group.file_count} selected for deletion
                                ${group.file_count > 100 ? '<span class="ml-2 text-red-400">(>100 files: will select all including original)</span>' : ''}
                            </p>
                        </div>
                    </div>
                    <div class="flex items-center space-x-2">
                        <button class="select-duplicates-group-btn px-3 py-1 bg-yellow-600 hover:bg-yellow-700 rounded text-sm"
                                data-group="${index}" onclick="event.stopPropagation();">
                            ${group.file_count > 100 ? 'Select All Files' : 'Select Duplicates'}
                        </button>
                        <button class="delete-group-selected-btn px-3 py-1 bg-red-600 hover:bg-red-700 rounded text-sm"
                                data-group="${index}" onclick="event.stopPropagation();">
                            <i class="fas fa-trash mr-1"></i>Delete Selected
                        </button>
                    </div>
                </div>
            </div>
            <div class="group-content p-4 file-grid" data-group="${index}">
                ${group.files.map(file => this.createFileCardHTML(file)).join('')}
            </div>
        `;

        this.duplicateGroupsContainer.appendChild(groupElement);

        // Bind events for this group
        this.bindGroupEvents(groupElement, group, index);
    }

    createFileCardHTML(file) {
        const fileName = this.getFileName(file.path);
        const fileExtension = this.getFileExtension(file.path);
        const fileTypeClass = this.getFileTypeClass(fileExtension);
        const fileIcon = this.getFileIcon(fileExtension);

        return `
            <div class="file-card p-4" data-path="${file.path}">
                <div class="flex items-start space-x-3">
                    <input type="checkbox" class="file-checkbox mt-1" data-path="${file.path}">
                    <div class="file-preview-container">
                        ${this.createFilePreviewHTML(file)}
                    </div>
                    <div class="flex-1 min-w-0">
                        <h4 class="font-medium text-white truncate" title="${fileName}">${fileName}</h4>
                        <p class="text-gray-400 text-sm file-path" title="${file.path}">${file.path}</p>
                        <div class="flex items-center space-x-4 mt-2 text-xs text-gray-500">
                            <span class="file-size">${file.size_mb.toFixed(2)} MB</span>
                            <span>${file.modified_date}</span>
                            <span class="${fileTypeClass}">${fileExtension.toUpperCase()}</span>
                        </div>
                    </div>
                    <div class="flex space-x-1">
                        <button class="preview-btn p-2 text-gray-400 hover:text-white"
                                data-path="${file.path}" title="Preview">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="open-file-btn p-2 text-gray-400 hover:text-white"
                                data-path="${file.path}" title="Open with default application">
                            <i class="fas fa-external-link-alt"></i>
                        </button>
                        <button class="show-in-folder-btn p-2 text-gray-400 hover:text-white"
                                data-path="${file.path}" title="Show in folder">
                            <i class="fas fa-folder-open"></i>
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    createFilePreviewHTML(file) {
        const extension = this.getFileExtension(file.path).toLowerCase();

        if (this.isImageFile(extension)) {
            return `<img src="/api/preview/${encodeURIComponent(file.path)}"
                         class="file-preview"
                         onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';"
                         loading="lazy">
                    <div class="file-icon file-type-image" style="display: none;">
                        <i class="fas fa-image"></i>
                    </div>`;
        }

        if (this.isVideoFile(extension)) {
            const mimeType = this.getVideoMimeType(extension);
            return `<div class="file-preview-container relative">
                        <video class="file-preview" muted preload="metadata"
                               onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
                            <source src="/api/preview/${encodeURIComponent(file.path)}#t=1" type="${mimeType}">
                        </video>
                        <div class="file-icon file-type-video" style="display: none;">
                            <i class="fas fa-video"></i>
                        </div>
                        <div class="absolute inset-0 bg-black bg-opacity-30 flex items-center justify-center">
                            <i class="fas fa-play text-white text-2xl opacity-80"></i>
                        </div>
                    </div>`;
        }

        return `<div class="file-icon ${this.getFileTypeClass(extension)}">
                    <i class="${this.getFileIcon(extension)}"></i>
                </div>`;
    }

    bindGroupEvents(groupElement, group, groupIndex) {
        // Group header toggle
        const header = groupElement.querySelector('.duplicate-group-header');
        header.addEventListener('click', () => {
            this.toggleGroup(groupIndex);
        });

        // Select duplicates button
        groupElement.querySelector('.select-duplicates-group-btn').addEventListener('click', () => {
            this.selectDuplicatesInGroup(group);
            this.updateGroupSelectionCount(groupIndex);
        });

        // Delete selected in group button
        groupElement.querySelector('.delete-group-selected-btn').addEventListener('click', () => {
            this.deleteSelectedInGroup(groupIndex);
        });

        // File checkboxes
        groupElement.querySelectorAll('.file-checkbox').forEach(checkbox => {
            checkbox.addEventListener('change', (e) => {
                this.toggleFileSelection(e.target.dataset.path, e.target.checked);
                this.updateGroupSelectionCount(groupIndex);
            });
        });

        // Preview buttons
        groupElement.querySelectorAll('.preview-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                this.previewFile(e.target.closest('[data-path]').dataset.path);
            });
        });

        // Open file buttons
        groupElement.querySelectorAll('.open-file-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                this.openFile(e.target.closest('[data-path]').dataset.path);
            });
        });

        // Show in folder buttons
        groupElement.querySelectorAll('.show-in-folder-btn').forEach(button => {
            button.addEventListener('click', (e) => {
                this.showInFolder(e.target.closest('[data-path]').dataset.path);
            });
        });
    }

    selectDuplicatesInGroup(group) {
        // Clear current selections for this group first
        this.clearGroupSelection(group);

        // If group has more than 100 files, select ALL files (including the "original")
        // Otherwise, select all except the first file (by original order)
        const filesToSelect = group.files.length > 100 ? group.files : group.files.slice(1);

        filesToSelect.forEach(file => {
            this.selectFile(file.path);
        });
    }

    clearGroupSelection(group) {
        group.files.forEach(file => {
            this.unselectFile(file.path);
        });
    }

    selectFile(filePath) {
        this.selectedFiles.add(filePath);
        const checkbox = this.findCheckboxByPath(filePath);
        if (checkbox) {
            checkbox.checked = true;
            const fileCard = checkbox.closest('.file-card');
            if (fileCard) {
                fileCard.classList.add('selected');
            }
        }
    }

    unselectFile(filePath) {
        this.selectedFiles.delete(filePath);
        const checkbox = this.findCheckboxByPath(filePath);
        if (checkbox) {
            checkbox.checked = false;
            const fileCard = checkbox.closest('.file-card');
            if (fileCard) {
                fileCard.classList.remove('selected');
            }
        }
    }

    findCheckboxByPath(filePath) {
        // Use a more reliable method to find checkboxes by iterating through all checkboxes
        const checkboxes = document.querySelectorAll('.file-checkbox');
        for (let checkbox of checkboxes) {
            if (checkbox.dataset.path === filePath) {
                return checkbox;
            }
        }
        return null;
    }

    autoSelectDuplicates() {
        // Auto-select duplicates with smart logic based on group size
        this.duplicateGroups.forEach(group => {
            // If group has more than 100 files, select ALL files (including the "original")
            // Otherwise, select all except the first file (by original order)
            const filesToSelect = group.files.length > 100 ? group.files : group.files.slice(1);

            filesToSelect.forEach(file => {
                this.selectFile(file.path);
            });
        });
    }

    selectNone() {
        this.selectedFiles.clear();
        document.querySelectorAll('.file-checkbox').forEach(checkbox => {
            checkbox.checked = false;
            const fileCard = checkbox.closest('.file-card');
            if (fileCard) {
                fileCard.classList.remove('selected');
            }
        });
        this.updateAllGroupSelectionCounts();
    }

    selectAllDuplicates() {
        this.selectNone();
        this.duplicateGroups.forEach((group, index) => {
            this.selectDuplicatesInGroup(group);
            this.updateGroupSelectionCount(index);
        });
    }

    toggleFileSelection(filePath, selected) {
        if (selected) {
            this.selectFile(filePath);
        } else {
            this.unselectFile(filePath);
        }
    }

    toggleGroup(groupIndex) {
        const groupElement = document.querySelector(`[data-group-index="${groupIndex}"]`);
        if (!groupElement) return;

        const content = groupElement.querySelector('.group-content');
        const icon = groupElement.querySelector('.group-toggle-icon');

        if (content.style.display === 'none') {
            // Expand
            content.style.display = 'block';
            icon.style.transform = 'rotate(0deg)';
        } else {
            // Collapse
            content.style.display = 'none';
            icon.style.transform = 'rotate(-90deg)';
        }
    }

    updateGroupSelectionCount(groupIndex) {
        const group = this.duplicateGroups[groupIndex];
        if (!group) return;

        // Count selected files in this group
        const selectedInGroup = group.files.filter(file =>
            this.selectedFiles.has(file.path)
        ).length;

        // Update the display
        const groupElement = document.querySelector(`[data-group-index="${groupIndex}"]`);
        if (groupElement) {
            const countElement = groupElement.querySelector('.selected-count');
            if (countElement) {
                countElement.textContent = selectedInGroup;
            }
        }
    }

    updateAllGroupSelectionCounts() {
        // Update selection counts for all groups
        this.duplicateGroups.forEach((group, index) => {
            this.updateGroupSelectionCount(index);
        });
    }

    cleanupSelectionState() {
        // Remove any selected files that no longer exist in current duplicate groups
        const currentFilePaths = new Set();
        this.duplicateGroups.forEach(group => {
            group.files.forEach(file => {
                currentFilePaths.add(file.path);
            });
        });

        // Remove selections for files that no longer exist
        const filesToRemove = [];
        this.selectedFiles.forEach(filePath => {
            if (!currentFilePaths.has(filePath)) {
                filesToRemove.push(filePath);
            }
        });

        filesToRemove.forEach(filePath => {
            this.selectedFiles.delete(filePath);
        });
    }

    restoreValidSelections() {
        // Restore visual selection state for files that are still selected
        this.selectedFiles.forEach(filePath => {
            const checkbox = this.findCheckboxByPath(filePath);
            if (checkbox) {
                checkbox.checked = true;
                const fileCard = checkbox.closest('.file-card');
                if (fileCard) {
                    fileCard.classList.add('selected');
                }
            }
        });
    }

    removeDeletedFilesFromData(deletedFilePaths) {
        // Remove deleted files from selected files set
        deletedFilePaths.forEach(filePath => {
            this.selectedFiles.delete(filePath);
        });

        // Update duplicate groups by removing deleted files
        this.duplicateGroups = this.duplicateGroups
            .map(group => {
                // Filter out deleted files from this group
                const remainingFiles = group.files.filter(file =>
                    !deletedFilePaths.includes(file.path)
                );

                // If only one file remains, this is no longer a duplicate group
                if (remainingFiles.length <= 1) {
                    return null; // Mark for removal
                }

                // Update the group with remaining files
                return {
                    ...group,
                    files: remainingFiles,
                    file_count: remainingFiles.length,
                    // Recalculate wasted space (all files except one)
                    wasted_space_mb: (group.size_mb * (remainingFiles.length - 1))
                };
            })
            .filter(group => group !== null); // Remove groups with no duplicates

        // Additional cleanup: ensure selectedFiles only contains valid file paths
        this.cleanupSelectionState();
    }

    async deleteSelected() {
        if (this.selectedFiles.size === 0) {
            this.showError('No files selected for deletion');
            return;
        }

        const fileCount = this.selectedFiles.size;
        if (!confirm(`Are you sure you want to delete ${fileCount} selected files? This action cannot be undone.`)) {
            return;
        }

        try {
            this.showLoading('Deleting files...');

            const response = await fetch('/api/delete', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    file_paths: Array.from(this.selectedFiles),
                    use_recycle_bin: this.getRecycleBinSetting()
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            this.hideLoading();

            // Remove deleted files from internal data structures
            this.removeDeletedFilesFromData(result.deleted);

            // Refresh the display with updated data (don't auto-select after deletion)
            this.displayResults(false);

            this.showSuccess(`Successfully deleted ${result.count} files`);

        } catch (error) {
            this.hideLoading();
            this.handleError(`Error deleting files: ${error.message}`);
        }
    }

    async deleteSelectedInGroup(groupIndex) {
        const group = this.duplicateGroups[groupIndex];
        if (!group) return;

        // Get selected files in this group
        const selectedInGroup = group.files.filter(file =>
            this.selectedFiles.has(file.path)
        );

        if (selectedInGroup.length === 0) {
            this.showError('No files selected in this group');
            return;
        }

        const fileCount = selectedInGroup.length;
        if (!confirm(`Are you sure you want to delete ${fileCount} selected files from this group? This action cannot be undone.`)) {
            return;
        }

        try {
            this.showLoading(`Deleting ${fileCount} files from group...`);

            const filePaths = selectedInGroup.map(file => file.path);
            const response = await fetch('/api/delete', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    file_paths: filePaths,
                    use_recycle_bin: this.getRecycleBinSetting()
                })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            this.hideLoading();

            // Remove deleted files from internal data structures
            this.removeDeletedFilesFromData(result.deleted);

            // Refresh the display with updated data (don't auto-select after deletion)
            this.displayResults(false);

            this.showSuccess(`Successfully deleted ${result.count} files from group`);

        } catch (error) {
            this.hideLoading();
            this.handleError(`Error deleting files: ${error.message}`);
        }
    }

    async previewFile(filePath) {
        try {
            // Stop any currently playing media before loading new content
            this.stopAllMedia();

            this.previewTitle.textContent = this.getFileName(filePath);
            this.previewContent.innerHTML = '<div class="flex justify-center items-center h-64"><div class="spinner"></div></div>';
            this.previewModal.classList.remove('hidden');

            const extension = this.getFileExtension(filePath).toLowerCase();

            if (this.isImageFile(extension)) {
                this.previewContent.innerHTML = `
                    <div class="text-center">
                        <img src="/api/preview/${encodeURIComponent(filePath)}"
                             class="max-w-full max-h-96 mx-auto rounded-lg shadow-lg"
                             onerror="this.style.display='none'; this.nextElementSibling.style.display='block';">
                        <div class="text-red-400 text-center py-8" style="display: none;">
                            <i class="fas fa-exclamation-triangle text-4xl mb-4"></i>
                            <p>Image not available</p>
                            <p class="text-sm text-gray-500 mt-2">File may be corrupted or inaccessible</p>
                        </div>
                        <p class="mt-4 text-gray-400">${filePath}</p>
                    </div>
                `;
            } else if (this.isVideoFile(extension)) {
                const mimeType = this.getVideoMimeType(extension);
                this.previewContent.innerHTML = `
                    <div class="text-center">
                        <video controls class="max-w-full max-h-96 mx-auto rounded-lg shadow-lg"
                               onerror="this.style.display='none'; this.nextElementSibling.style.display='block';">
                            <source src="/api/preview/${encodeURIComponent(filePath)}" type="${mimeType}">
                            Your browser does not support the video tag.
                        </video>
                        <div class="text-red-400 text-center py-8" style="display: none;">
                            <i class="fas fa-exclamation-triangle text-4xl mb-4"></i>
                            <p>Video not available</p>
                            <p class="text-sm text-gray-500 mt-2">File may be corrupted or unsupported format</p>
                        </div>
                        <p class="mt-4 text-gray-400">${filePath}</p>
                    </div>
                `;
            } else if (this.isAudioFile(extension)) {
                this.previewContent.innerHTML = `
                    <div class="text-center">
                        <div class="bg-gray-700 rounded-lg p-8 mb-4">
                            <i class="fas fa-music text-6xl text-purple-400 mb-4"></i>
                            <h3 class="text-xl font-semibold">${this.getFileName(filePath)}</h3>
                        </div>
                        <audio controls class="w-full">
                            <source src="/api/preview/${encodeURIComponent(filePath)}" type="audio/${extension.substring(1)}">
                            Your browser does not support the audio tag.
                        </audio>
                        <p class="mt-4 text-gray-400">${filePath}</p>
                    </div>
                `;
            } else {
                // Get file info for other file types
                const response = await fetch(`/api/preview/${encodeURIComponent(filePath)}`);
                const fileInfo = await response.json();

                this.previewContent.innerHTML = `
                    <div class="bg-gray-700 rounded-lg p-6">
                        <div class="flex items-center mb-4">
                            <div class="file-icon ${this.getFileTypeClass(extension)} mr-4">
                                <i class="${this.getFileIcon(extension)}"></i>
                            </div>
                            <div>
                                <h3 class="text-xl font-semibold">${fileInfo.name || this.getFileName(filePath)}</h3>
                                <p class="text-gray-400">${extension.toUpperCase()} File</p>
                            </div>
                        </div>
                        <div class="grid grid-cols-2 gap-4 text-sm">
                            <div>
                                <span class="text-gray-400">Size:</span>
                                <span class="ml-2">${fileInfo.size_mb ? fileInfo.size_mb.toFixed(2) + ' MB' : 'Unknown'}</span>
                            </div>
                            <div>
                                <span class="text-gray-400">Type:</span>
                                <span class="ml-2">${fileInfo.mime_type || 'Unknown'}</span>
                            </div>
                        </div>
                        <div class="mt-4">
                            <span class="text-gray-400">Path:</span>
                            <p class="text-sm mt-1 break-all">${filePath}</p>
                        </div>
                    </div>
                `;
            }

        } catch (error) {
            this.previewContent.innerHTML = `
                <div class="text-center text-red-400">
                    <i class="fas fa-exclamation-triangle text-4xl mb-4"></i>
                    <p>Error loading preview: ${error.message}</p>
                </div>
            `;
        }
    }

    stopAllMedia() {
        // Stop any playing media (video/audio) in the preview content
        const videos = this.previewContent.querySelectorAll('video');
        const audios = this.previewContent.querySelectorAll('audio');

        videos.forEach(video => {
            video.pause();
            video.currentTime = 0; // Reset to beginning
            // Remove src to fully stop loading
            video.removeAttribute('src');
            video.load(); // Reset the video element
        });

        audios.forEach(audio => {
            audio.pause();
            audio.currentTime = 0; // Reset to beginning
            // Remove src to fully stop loading
            audio.removeAttribute('src');
            audio.load(); // Reset the audio element
        });
    }

    closePreview() {
        // Stop any playing media before closing
        this.stopAllMedia();

        // Clear the content to ensure media is fully stopped
        this.previewContent.innerHTML = '';

        this.previewModal.classList.add('hidden');
    }

    async openFile(filePath) {
        try {
            const response = await fetch('/api/open-file', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ file_path: filePath })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            if (result.success) {
                this.showSuccess('File opened successfully');
            } else {
                this.showError(`Failed to open file: ${result.error}`);
            }
        } catch (error) {
            this.showError(`Error opening file: ${error.message}`);
        }
    }

    async showInFolder(filePath) {
        try {
            const response = await fetch('/api/show-in-folder', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ file_path: filePath })
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const result = await response.json();
            if (result.success) {
                this.showSuccess('Folder opened successfully');
            } else {
                this.showError(`Failed to show in folder: ${result.error}`);
            }
        } catch (error) {
            this.showError(`Error showing in folder: ${error.message}`);
        }
    }

    showNoResults() {
        // Reset statistics to zero
        this.duplicateGroupsCount.textContent = '0';
        this.duplicateFilesCount.textContent = '0';
        this.wastedSpaceCount.textContent = '0.0 MB';

        this.duplicateGroupsContainer.innerHTML = `
            <div class="text-center py-12">
                <i class="fas fa-check-circle text-6xl text-green-400 mb-4"></i>
                <h3 class="text-xl font-semibold mb-2">No Duplicates Found!</h3>
                <p class="text-gray-400">Your folder is clean - no duplicate files were detected.</p>
            </div>
        `;
        this.resultsSection.classList.remove('hidden');
        this.progressSection.classList.add('hidden');
    }

    showFolderHint() {
        alert('Please enter the folder path manually. For example:\\n\\nWindows: C:\\\\Users\\\\YourName\\\\Documents\\nMac/Linux: /home/username/Documents');
    }

    showLoading(message) {
        this.loadingText.textContent = message;
        this.loadingModal.classList.remove('hidden');
    }

    hideLoading() {
        this.loadingModal.classList.add('hidden');
    }

    showError(message) {
        this.statusIndicator.textContent = 'Error';
        this.statusIndicator.className = 'px-3 py-1 rounded-full text-sm status-error';
        alert(`Error: ${message}`);
    }

    showSuccess(message) {
        this.statusIndicator.textContent = 'Success';
        this.statusIndicator.className = 'px-3 py-1 rounded-full text-sm status-complete';
        alert(message);
    }

    handleError(message) {
        this.scanBtn.disabled = false;
        this.scanBtn.innerHTML = '<i class="fas fa-search mr-2"></i>Start Scan';
        this.showError(message);
        this.hideLoading();
    }

    // Utility methods
    getFileName(path) {
        return path.split(/[\\/]/).pop() || path;
    }

    getFileExtension(path) {
        const fileName = this.getFileName(path);
        const lastDot = fileName.lastIndexOf('.');
        return lastDot > 0 ? fileName.substring(lastDot) : '';
    }

    getFileTypeClass(extension) {
        const ext = extension.toLowerCase();
        if (['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'].includes(ext)) return 'file-type-image';
        if (['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm'].includes(ext)) return 'file-type-video';
        if (['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a'].includes(ext)) return 'file-type-audio';
        if (['.pdf', '.doc', '.docx', '.txt', '.rtf'].includes(ext)) return 'file-type-document';
        if (['.zip', '.rar', '.7z', '.tar', '.gz'].includes(ext)) return 'file-type-archive';
        return 'file-type-other';
    }

    getFileIcon(extension) {
        const ext = extension.toLowerCase();
        if (['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'].includes(ext)) return 'fas fa-image';
        if (['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm'].includes(ext)) return 'fas fa-video';
        if (['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a'].includes(ext)) return 'fas fa-music';
        if (['.pdf'].includes(ext)) return 'fas fa-file-pdf';
        if (['.doc', '.docx'].includes(ext)) return 'fas fa-file-word';
        if (['.txt', '.rtf'].includes(ext)) return 'fas fa-file-text';
        if (['.zip', '.rar', '.7z', '.tar', '.gz'].includes(ext)) return 'fas fa-file-archive';
        return 'fas fa-file';
    }

    isImageFile(extension) {
        return ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff'].includes(extension.toLowerCase());
    }

    isVideoFile(extension) {
        return ['.mp4', '.avi', '.mkv', '.mov', '.wmv', '.flv', '.webm', '.m4v'].includes(extension.toLowerCase());
    }

    isAudioFile(extension) {
        return ['.mp3', '.wav', '.flac', '.aac', '.ogg', '.m4a', '.wma'].includes(extension.toLowerCase());
    }

    getVideoMimeType(extension) {
        const ext = extension.toLowerCase();
        const mimeTypes = {
            '.mp4': 'video/mp4',
            '.webm': 'video/webm',
            '.ogg': 'video/ogg',
            '.avi': 'video/x-msvideo',
            '.mov': 'video/quicktime',
            '.wmv': 'video/x-ms-wmv',
            '.flv': 'video/x-flv',
            '.mkv': 'video/x-matroska',
            '.m4v': 'video/mp4'
        };
        return mimeTypes[ext] || 'video/mp4';
    }

    // Settings methods
    loadSettings() {
        const settings = JSON.parse(localStorage.getItem('duplicateRemoverSettings') || '{}');
        const useRecycleBin = settings.useRecycleBin !== false; // Default to true

        if (useRecycleBin) {
            this.recycleOption.checked = true;
        } else {
            this.permanentOption.checked = true;
        }
    }

    saveSettings() {
        const useRecycleBin = this.recycleOption.checked;
        const settings = {
            useRecycleBin: useRecycleBin
        };

        localStorage.setItem('duplicateRemoverSettings', JSON.stringify(settings));
        this.closeSettings();

        const method = useRecycleBin ? 'Recycle Bin' : 'Permanent Deletion';
        this.showSuccess(`Settings saved! Deletion method: ${method}`);
    }

    getRecycleBinSetting() {
        const settings = JSON.parse(localStorage.getItem('duplicateRemoverSettings') || '{}');
        return settings.useRecycleBin !== false; // Default to true
    }

    openSettings() {
        this.loadSettings(); // Refresh settings display
        this.settingsModal.classList.remove('hidden');
    }

    closeSettings() {
        this.settingsModal.classList.add('hidden');
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new DuplicateRemover();
});

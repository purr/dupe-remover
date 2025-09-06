# Duplicate File Remover

A modern, dark-themed web application for finding and removing duplicate files using FastAPI and dual hash algorithms (MD5 + SHA256).

## Features

- 🔍 **Recursive Scanning**: Scans folders and all subfolders
- 🔐 **Dual Hash Verification**: Uses both MD5 and SHA256 for accurate duplicate detection
- 🎨 **Modern Dark UI**: Beautiful, responsive web interface
- 📊 **Real-time Progress**: Live progress updates via WebSocket
- 🖼️ **Media Preview**: Preview images, videos, and audio files
- 🗑️ **Smart Deletion**: Select individual files or use bulk actions
- 📱 **Mobile Friendly**: Works on desktop and mobile devices

## Installation

1. **Clone or download this project**
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the application**:
   ```bash
   python main.py
   ```

4. **Open your browser** and go to: `http://localhost:8000`

## Usage

1. **Enter a folder path** (e.g., `C:\Users\YourName\Documents` on Windows)
2. **Click "Start Scan"** to begin scanning for duplicates
3. **View progress** in real-time as files are processed
4. **Review results** showing duplicate groups with file previews
5. **Select files to delete** using individual checkboxes or bulk actions:
   - **Select All**: Select all duplicate files
   - **Select None**: Clear all selections
   - **Keep Newest Only**: Automatically select older duplicates for deletion
6. **Delete selected files** with the red delete button

## File Types Supported

- **Images**: JPG, PNG, GIF, BMP, WebP, TIFF
- **Videos**: MP4, AVI, MKV, MOV, WMV, FLV, WebM
- **Audio**: MP3, WAV, FLAC, AAC, OGG, M4A
- **Documents**: PDF, DOC, DOCX, TXT, RTF
- **Archives**: ZIP, RAR, 7Z, TAR, GZ
- **Any other file type** (with basic info display)

## Safety Features

- **Dual hash verification** prevents false positives
- **File preview** before deletion
- **Confirmation dialogs** for destructive actions
- **Detailed file information** (size, date, path)
- **Smart filtering** (skips system files and tiny files)

## Technical Details

- **Backend**: FastAPI with async processing
- **Frontend**: Vanilla JavaScript with Tailwind CSS
- **Real-time Updates**: WebSocket communication
- **File Operations**: Safe file deletion with error handling
- **Architecture**: Clean separation of concerns with services layer

## Project Structure

```
remove_dupes/
├── main.py                 # FastAPI application entry point
├── requirements.txt        # Python dependencies
├── app/
│   ├── models/            # Data models (Pydantic)
│   ├── services/          # Business logic services
│   ├── utils/             # Utility functions
│   ├── static/            # Static files (CSS, JS)
│   └── templates/         # HTML templates
```

## API Endpoints

- `GET /` - Main web interface
- `POST /api/scan` - Start duplicate scan
- `GET /api/results` - Get scan results
- `POST /api/delete` - Delete selected files
- `GET /api/preview/{file_path}` - Preview/download file
- `WS /ws` - WebSocket for real-time updates

## Requirements

- Python 3.8+
- Modern web browser with JavaScript enabled
- Sufficient disk space for processing large directories

## License

This project is open source. Feel free to modify and distribute as needed.

## Warning

⚠️ **Always backup important files before using any file deletion tool!** While this application includes safety measures, file deletion is permanent and cannot be undone.

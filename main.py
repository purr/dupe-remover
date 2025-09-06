"""
FastAPI Duplicate File Remover
Modern web interface for finding and removing duplicate files
"""

import asyncio
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import (
    FastAPI,
    Form,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.services.duplicate_finder import DuplicateFinder
from app.services.file_manager import FileManager
from app.services.file_scanner import FileScanner
from app.utils.logger import logger
from app.utils.websocket_manager import WebSocketManager

# Initialize FastAPI app
app = FastAPI(
    title="Duplicate File Remover",
    description="Modern web interface for finding and removing duplicate files",
    version="1.0.0",
)

# Static files and templates
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")

# WebSocket manager
websocket_manager = WebSocketManager()

# Services
file_scanner = FileScanner()
duplicate_finder = DuplicateFinder()
file_manager = FileManager()


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Serve the main page"""
    return templates.TemplateResponse("index.html", {"request": request})


@app.post("/api/scan")
async def start_scan(folder_path: str = Form(...)):
    """Start scanning a folder for duplicates"""
    try:
        folder = Path(folder_path)
        if not folder.exists() or not folder.is_dir():
            raise HTTPException(status_code=400, detail="Invalid folder path")

        # Start scanning in background
        asyncio.create_task(scan_folder_task(str(folder)))

        return {"status": "started", "message": "Scanning started"}
    except Exception as e:
        logger.error(f"Error starting scan: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/results")
async def get_results():
    """Get scan results"""
    try:
        results = duplicate_finder.get_results()
        return {"duplicates": [group.dict() for group in results]}
    except Exception as e:
        logger.error(f"Error getting results: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/delete")
async def delete_files(request: dict):
    """Delete selected files"""
    try:
        file_paths = request.get("file_paths", [])
        use_recycle_bin = request.get("use_recycle_bin", True)  # Default to recycle bin

        if not file_paths:
            raise HTTPException(status_code=400, detail="file_paths is required")

        deleted_files = await file_manager.delete_files(file_paths, use_recycle_bin)
        return {"deleted": deleted_files, "count": len(deleted_files)}
    except Exception as e:
        logger.error(f"Error deleting files: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/open-file")
async def open_file(request: dict):
    """Open file with default application"""
    try:
        file_path = request.get("file_path")
        if not file_path:
            raise HTTPException(status_code=400, detail="file_path is required")

        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise HTTPException(status_code=404, detail="File not found")

        success = await file_manager.open_file(file_path)
        return {
            "success": success,
            "message": "File opened" if success else "Failed to open file",
        }
    except Exception as e:
        logger.error(f"Error opening file: {e}")
        return {"success": False, "error": str(e)}


@app.post("/api/show-in-folder")
async def show_in_folder(request: dict):
    """Show file in folder explorer"""
    try:
        file_path = request.get("file_path")
        if not file_path:
            raise HTTPException(status_code=400, detail="file_path is required")

        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise HTTPException(status_code=404, detail="File not found")

        success = await file_manager.show_in_folder(file_path)
        return {
            "success": success,
            "message": "Folder opened" if success else "Failed to open folder",
        }
    except Exception as e:
        logger.error(f"Error showing in folder: {e}")
        return {"success": False, "error": str(e)}


@app.get("/api/preview/{file_path:path}")
async def preview_file(file_path: str):
    """Get file preview/thumbnail"""
    try:
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise HTTPException(status_code=404, detail="File not found")

        file_extension = file_path_obj.suffix.lower()
        # For images, return the file directly
        if file_extension in [
            ".jpg",
            ".jpeg",
            ".png",
            ".gif",
            ".bmp",
            ".webp",
            ".tiff",
        ]:
            return FileResponse(file_path)

        # For videos, return the file directly with proper headers
        if file_extension in [
            ".mp4",
            ".avi",
            ".mkv",
            ".mov",
            ".wmv",
            ".flv",
            ".webm",
            ".m4v",
        ]:
            return FileResponse(
                file_path,
                headers={
                    "Accept-Ranges": "bytes",
                    "Cache-Control": "public, max-age=3600",
                },
            )

        # For audio files, return the file directly
        if file_extension in [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"]:
            return FileResponse(file_path)

        # For other files, return file info
        return file_manager.get_file_info(file_path)
    except Exception as e:
        logger.error(f"Error previewing file: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time updates"""
    await websocket_manager.connect(websocket)
    try:
        while True:
            # Keep connection alive
            await asyncio.sleep(1)
    except WebSocketDisconnect:
        websocket_manager.disconnect(websocket)


async def scan_folder_task(folder_path: str):
    """Background task to scan folder for duplicates"""
    try:
        # Reset results
        duplicate_finder.reset()

        # Scan files with progress updates
        async for progress in file_scanner.scan_folder(folder_path):
            await websocket_manager.broadcast(progress.dict())

        # Find duplicates
        await websocket_manager.broadcast(
            {"type": "status", "message": "Finding duplicates...", "progress": 90}
        )

        duplicates = duplicate_finder.find_duplicates(file_scanner.get_files())

        await websocket_manager.broadcast(
            {
                "type": "complete",
                "message": "Scan complete",
                "progress": 100,
                "duplicate_count": len(duplicates),
            }
        )

    except Exception as e:
        logger.error(f"Error in scan task: {e}")
        await websocket_manager.broadcast({"type": "error", "message": str(e)})


if __name__ == "__main__":
    # Open browser after a short delay

    port = 8080

    def open_browser():
        webbrowser.open(f"http://127.0.0.1:{port}")

    # Start browser opening in background after 2 seconds
    import threading

    timer = threading.Timer(2.0, open_browser)
    timer.start()

    # Start the server
    uvicorn.run("main:app", host="127.0.0.1", port=port)

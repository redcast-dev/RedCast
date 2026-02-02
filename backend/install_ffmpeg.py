import os
import urllib.request
import zipfile
import shutil

URL = "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
ZIP_FILE = "ffmpeg.zip"
TEMP_DIR = "ffmpeg_temp"
BIN_DIR = "bin"

def install():
    print("Downloading FFmpeg...")
    urllib.request.urlretrieve(URL, ZIP_FILE)
    
    print("Extracting...")
    with zipfile.ZipFile(ZIP_FILE, 'r') as zip_ref:
        zip_ref.extractall(TEMP_DIR)
        
    print("Locating ffmpeg.exe...")
    ffmpeg_path = None
    for root, dirs, files in os.walk(TEMP_DIR):
        if "ffmpeg.exe" in files:
            ffmpeg_path = os.path.join(root, "ffmpeg.exe")
            break
            
    if ffmpeg_path:
        if not os.path.exists(BIN_DIR):
            os.makedirs(BIN_DIR)
        
        dest = os.path.join(BIN_DIR, "ffmpeg.exe")
        if os.path.exists(dest):
            os.remove(dest)
            
        shutil.move(ffmpeg_path, dest)
        print(f"FFmpeg installed to {dest}")
    else:
        print("Could not find ffmpeg.exe in the zip!")

    # Cleanup
    print("Cleaning up...")
    if os.path.exists(ZIP_FILE):
        os.remove(ZIP_FILE)
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR)

if __name__ == "__main__":
    install()

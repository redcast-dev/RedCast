from flask import Flask, render_template, request, jsonify, send_file, Response, stream_with_context
from downloader import download_media, download_playlist, download_subtitles, get_video_info, stream_media
from queue_manager import download_queue
from security import setup_security
import os

app = Flask(__name__, template_folder="../templates", static_folder="../static")
setup_security(app)

progress_store = {}

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

@app.route("/stream_download", methods=["GET"])
def stream_download():
    """
    Stream video/audio directly to client.
    Usage: /stream_download?url=...&quality=...&mode=...
    """
    url = request.args.get("url")
    quality = request.args.get("quality", "1080")
    mode = request.args.get("mode", "video")

    if not url:
        return "URL is required", 400

    try:
        # Get generator, filename, content_type from downloader
        generator, filename, content_type = stream_media(url, quality, mode)
        
        # Create streaming response
        return Response(
            stream_with_context(generator),
            mimetype=content_type,
            headers={
                "Content-Disposition": f"attachment; filename=\"{filename}\"",
                # "Content-Length": ... # difficult to know beforehand
            }
        )
    except Exception as e:
        return str(e), 500

@app.route("/download", methods=["POST"])
def download():
    data = request.json
    url = data["url"]
    quality = data["quality"]
    mode = data["mode"]
    task_id = str(len(progress_store) + 1)

    progress_store[task_id] = "0%"

    def task():
        try:
            file_path = download_media(
                url, quality, mode,
                lambda p: progress_store.update({task_id: p})
            )
            # Encode file path to be safe in URL or just pass it
            # We will use a special separator "|||" to pass the url
            download_url = f"/get_file?path={file_path}"
            progress_store[task_id] = f"100%|||{download_url}"
        except Exception as e:
            progress_store[task_id] = f"error: {str(e)}"

    download_queue.put(task)
    return jsonify({"task_id": task_id})

@app.route("/progress/<task_id>")
def progress(task_id):
    return jsonify({"progress": progress_store.get(task_id, "0%")})

@app.route("/get_file")
def get_file():
    file_path = request.args.get("path")
    if file_path and os.path.exists(file_path):
        return send_file(file_path, as_attachment=True)
    return "File not found", 404


@app.route("/video_info", methods=["POST"])
def video_info():
    """Get video/playlist information"""
    data = request.json
    url = data.get("url")
    
    if not url:
        return jsonify({"error": "URL is required"}), 400
    
    try:
        info = get_video_info(url)
        return jsonify(info)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/download_playlist", methods=["POST"])
def download_playlist_route():
    """Download entire playlist"""
    data = request.json
    url = data["url"]
    quality = data["quality"]
    mode = data["mode"]
    task_id = str(len(progress_store) + 1)

    progress_store[task_id] = "0%"

    def task():
        try:
            folder_path = download_playlist(
                url, quality, mode,
                lambda p: progress_store.update({task_id: p})
            )
            progress_store[task_id] = f"100%|||{folder_path}"
        except Exception as e:
            progress_store[task_id] = f"error: {str(e)}"

    download_queue.put(task)
    return jsonify({"task_id": task_id})


@app.route("/download_subtitles", methods=["POST"])
def download_subtitles_route():
    """Download subtitles"""
    data = request.json
    url = data["url"]
    lang = data.get("lang", "en")
    task_id = str(len(progress_store) + 1)

    progress_store[task_id] = "0%"

    def task():
        try:
            progress_store[task_id] = "50%"
            file_path = download_subtitles(url, lang)
            download_url = f"/get_file?path={file_path}"
            progress_store[task_id] = f"100%|||{download_url}"
        except Exception as e:
            progress_store[task_id] = f"error: {str(e)}"

    download_queue.put(task)
    return jsonify({"task_id": task_id})


@app.route("/bulk_download", methods=["POST"])
def bulk_download():
    """Process multiple URLs"""
    data = request.json
    urls = data.get("urls", [])
    quality = data.get("quality", "1080")
    mode = data.get("mode", "video")
    
    if not urls:
        return jsonify({"error": "No URLs provided"}), 400
    
    task_ids = []
    
    for url in urls:
        task_id = str(len(progress_store) + 1)
        progress_store[task_id] = "0%"
        task_ids.append(task_id)
        
        def task(url=url, task_id=task_id):
            try:
                file_path = download_media(
                    url, quality, mode,
                    lambda p: progress_store.update({task_id: p})
                )
                download_url = f"/get_file?path={file_path}"
                progress_store[task_id] = f"100%|||{download_url}"
            except Exception as e:
                progress_store[task_id] = f"error: {str(e)}"
        
        download_queue.put(task)
    
    return jsonify({"task_ids": task_ids})


if __name__ == "__main__":
    app.run(debug=True)


import yt_dlp
import os
import subprocess
import json

VIDEO_DIR = "downloads/videos"
AUDIO_DIR = "downloads/audio"
SUBTITLE_DIR = "downloads/subtitles"

os.makedirs(VIDEO_DIR, exist_ok=True)
os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(SUBTITLE_DIR, exist_ok=True)

def _get_best_video_format_id(info, target_height):
    """
    Manually analyze formats to find the EXACT resolution requested.
    Returns: explicit format_id string for video
    """
    formats = info.get('formats', [])
    
    # Filter for valid video streams (exclude audio-only)
    video_formats = [
        f for f in formats 
        if f.get('vcodec') != 'none' and f.get('height') is not None
    ]
    
    if not video_formats:
        return None
        
    target_height = int(target_height)
    
    # 1. Exact Match Search
    exact_matches = [f for f in video_formats if f['height'] == target_height]
    
    if exact_matches:
        # Sort exact matches by quality
        # Preference: STRICTLY H.264 (avc1) for compatibility
        def score_format(f):
            score = 0
            vcodec = f.get('vcodec', '')
            
            # Massive preference for H.264/AVC
            if 'avc1' in vcodec or 'h264' in vcodec:
                score += 10000 
            # Penalize VP9/AV1 if we want strict MP4 compatibility
            # (They cause the corruption issues in some players when raw copied)
            elif 'vp9' in vcodec or 'av01' in vcodec:
                score -= 5000
            
            # Add bitrate as tiebreaker
            tbr = f.get('tbr') or 0
            score += tbr
            return score
            
        best = max(exact_matches, key=score_format)
        print(f"[Select] Found EXACT match: {best['height']}p (Codec: {best.get('vcodec')}, ID: {best['format_id']})")
        return best['format_id']
        
    # 2. Smart Fallback (Closest match)
    candidates_below = [f for f in video_formats if f['height'] < target_height]
    
    if candidates_below:
        # Pick the highest resolution, but also prefer H.264
        def score_fallback(f):
            score = (f.get('height') or 0) * 100
            if 'avc1' in f.get('vcodec', '') or 'h264' in f.get('vcodec', ''):
                score += 50000 # Always prefer lower res H.264 over high res VP9 if strict
            return score
            
        best = max(candidates_below, key=score_fallback)
        print(f"[Select] Exact {target_height}p not found. Fallback to: {best['height']}p")
        return best['format_id']
        
    # 3. Last resort
    return 'bestvideo[vcodec^=avc1]' # Try to force AVC


def download_media(url, quality, mode, progress_callback):
    # Hook to capture progress
    def hook(d):
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '0%')
            import re
            ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
            clean_percent = ansi_escape.sub('', percent)
            progress_callback(clean_percent)

    # Use local ffmpeg if available
    base_dir = os.path.dirname(__file__)
    ffmpeg_path = os.path.abspath(os.path.join(base_dir, 'bin', 'ffmpeg.exe'))
    
    ydl_opts_base = {
        'progress_hooks': [hook],
        'noplaylist': True,
        'retries': 5,
        'fragment_retries': 5,
        'socket_timeout': 30,
        'quiet': True 
    }
    
    # Check if FFmpeg is ready
    if not os.path.exists(ffmpeg_path):
        import time
        zip_path = os.path.join(base_dir, 'ffmpeg.zip')
        while not os.path.exists(ffmpeg_path):
            if os.path.exists(zip_path):
                size = os.path.getsize(zip_path)
                percent = min(int((size / 65000000) * 100), 99)
                progress_callback(f"error:Server is initializing (Downloading Component: {percent}%)...")
            else:
                 progress_callback("error:Server is initializing (Waiting for download start)...")
            time.sleep(1)
            if os.path.exists(ffmpeg_path):
                break
        ydl_opts_base['ffmpeg_location'] = ffmpeg_path
    else:
        ydl_opts_base['ffmpeg_location'] = ffmpeg_path

    if mode.startswith("audio"):
        # Audio Mode Logic
        bitrate = '192'
        if '_' in mode:
            bitrate = mode.split('_')[1]

        ydl_opts_base.update({
            'format': 'bestaudio/best',
            'outtmpl': f'{AUDIO_DIR}/%(title)s.%(ext)s',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': bitrate,
            }]
        })
        
        with yt_dlp.YoutubeDL(ydl_opts_base) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info).rsplit('.', 1)[0] + '.mp3'
            
    else:
        # Video Mode - STRICT RESOLUTION HANDLING
        target_height = quality if quality else '1080'
        if not str(target_height).isdigit():
             target_height = '1080'

        print(f"Analyzing available formats for target: {target_height}p...")
        with yt_dlp.YoutubeDL({'quiet': True, 'skip_download': True}) as ydl:
            try:
                info_dict = ydl.extract_info(url, download=False)
            except Exception as e:
                raise Exception(f"Failed to fetch video info: {str(e)}")
            
        limit_video_id = _get_best_video_format_id(info_dict, target_height)
        
        # Determine explicit format string
        # We also want to prioritize AAC audio (m4a) to avoid Opus issues
        if limit_video_id and limit_video_id != 'bestvideo':
            # Try to pair with m4a audio specifically
            fmt_str = f"{limit_video_id}+bestaudio[acodec^=mp4a]/{limit_video_id}+bestaudio/best"
        else:
            fmt_str = f"bestvideo[height<={target_height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/best"

        ydl_opts_base.update({
            'format': fmt_str,
            'outtmpl': f'{VIDEO_DIR}/%(title)s.%(ext)s',
            'merge_output_format': 'mp4',
            'postprocessors': [{
                'key': 'FFmpegVideoConvertor',
                'preferedformat': 'mp4',
            }],
            'prefer_ffmpeg': True,
            'keepvideo': False,
        })

        with yt_dlp.YoutubeDL(ydl_opts_base) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info).rsplit('.', 1)[0] + '.mp4'


def download_playlist(url, quality, mode, progress_callback):
    """Download entire playlist"""
    def hook(d):
        if d['status'] == 'downloading':
            percent = d.get('_percent_str', '0%')
            import re
            ansi_escape = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')
            clean_percent = ansi_escape.sub('', percent)
            playlist_index = d.get('playlist_index', '?')
            playlist_count = d.get('playlist_count', '?')
            progress_callback(f"{clean_percent} (Video {playlist_index}/{playlist_count})")

    base_dir = os.path.dirname(__file__)
    ffmpeg_path = os.path.abspath(os.path.join(base_dir, 'bin', 'ffmpeg.exe'))
    
    ydl_opts = {
        'progress_hooks': [hook],
        'noplaylist': False,
        'retries': 5,
        'fragment_retries': 5,
        'socket_timeout': 30,
    }
    
    if os.path.exists(ffmpeg_path):
        ydl_opts['ffmpeg_location'] = ffmpeg_path

    if mode.startswith("audio"):
        bitrate = '192'
        if '_' in mode:
            bitrate = mode.split('_')[1]
        ydl_opts.update({
            'format': 'bestaudio/best',
            'outtmpl': f'{AUDIO_DIR}/%(playlist_index)s - %(title)s.%(ext)s',
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': bitrate,
            }]
        })
    else:
        target_height = quality if quality else '1080'
        
        # Strict selector for playlist items - Prefer AVC+AAC
        fmt = (
            f'bestvideo[height={target_height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/' 
            f'bestvideo[height={target_height}]+bestaudio[acodec^=mp4a]/'
            f'bestvideo[height<={target_height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/'
            f'best'
        )
        
        ydl_opts.update({
            'format': fmt,
            'outtmpl': f'{VIDEO_DIR}/%(playlist_index)s - %(title)s.%(ext)s',
            'merge_output_format': 'mp4',
            'postprocessors': [{'key': 'FFmpegVideoConvertor', 'preferedformat': 'mp4'}],
            'prefer_ffmpeg': True,
        })

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.extract_info(url, download=True)
        if mode.startswith("audio"):
            return AUDIO_DIR
        return VIDEO_DIR


def download_subtitles(url, lang='en'):
    """Download subtitles in SRT format with improved error handling"""
    import time
    import glob
    
    ydl_opts = {
        'skip_download': True,
        'writesubtitles': True,
        'writeautomaticsub': True,
        'subtitleslangs': [lang],
        'subtitlesformat': 'srt',
        'outtmpl': f'{SUBTITLE_DIR}/%(title)s.%(ext)s',
        'quiet': False,
        'no_warnings': False,
        'sleep_interval': 1,
        'max_sleep_interval': 3,
        'retries': 3,
        'fragment_retries': 3,
    }

    try:
        time.sleep(0.5)
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            title = info.get('title', 'subtitle')
            import re
            clean_title = re.sub(r'[<>:"/\\|?*]', '', title)
            patterns = [
                f'{SUBTITLE_DIR}/{title}.{lang}.srt',
                f'{SUBTITLE_DIR}/{title}.srt',
                f'{SUBTITLE_DIR}/{clean_title}.{lang}.srt',
                f'{SUBTITLE_DIR}/{clean_title}.srt',
                f'{SUBTITLE_DIR}/*{lang}.srt',
                f'{SUBTITLE_DIR}/*.srt',
            ]
            for pattern in patterns:
                if '*' in pattern:
                    matches = glob.glob(pattern)
                    if matches:
                        return max(matches, key=os.path.getctime)
                else:
                    if os.path.exists(pattern):
                        return pattern
            if not info.get('subtitles') and not info.get('automatic_captions'):
                raise Exception("No subtitles available for this video")
            raise Exception(f"Subtitles downloaded but file not found. Check {SUBTITLE_DIR}")
    except Exception as e:
        error_msg = str(e)
        if '429' in error_msg or 'Too Many Requests' in error_msg:
            raise Exception("Rate limit reached. Please wait a few moments and try again.")
        elif 'HTTP Error 403' in error_msg:
            raise Exception("Access denied. The video may be private or restricted.")
        elif 'Video unavailable' in error_msg:
            raise Exception("Video is unavailable or has been removed.")
        else:
            raise Exception(f"Failed to download subtitles: {error_msg}")


def trim_video(input_path, start_time, end_time, progress_callback):
    """Trim video using ffmpeg"""
    base_dir = os.path.dirname(__file__)
    ffmpeg_path = os.path.abspath(os.path.join(base_dir, 'bin', 'ffmpeg.exe'))
    
    if not os.path.exists(ffmpeg_path):
        raise Exception("FFmpeg not found. Please wait for server initialization.")
    
    filename = os.path.basename(input_path)
    name, ext = os.path.splitext(filename)
    output_path = os.path.join(os.path.dirname(input_path), f"{name}_trimmed{ext}")
    
    cmd = [
        ffmpeg_path, '-i', input_path, '-ss', str(start_time), '-to', str(end_time),
        '-c', 'copy', '-y', output_path
    ]
    
    try:
        progress_callback("50%")
        subprocess.run(cmd, check=True, capture_output=True)
        progress_callback("100%")
        return output_path
    except subprocess.CalledProcessError as e:
        raise Exception(f"Trimming failed: {e.stderr.decode()}")


def get_video_info(url):
    ydl_opts = {'skip_download': True, 'quiet': True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        is_playlist = 'entries' in info
        if is_playlist:
            return {
                'type': 'playlist',
                'title': info.get('title', 'Unknown Playlist'),
                'count': len(info['entries']),
                'videos': [{'title': e.get('title', 'Unknown'), 'duration': e.get('duration', 0), 'url': e.get('webpage_url', '')} for e in info['entries'][:10]]
            }
        else:
            return {
                'type': 'video',
                'title': info.get('title', 'Unknown'),
                'duration': info.get('duration', 0),
                'thumbnail': info.get('thumbnail', ''),
                'has_subtitles': bool(info.get('subtitles') or info.get('automatic_captions'))
            }


def stream_media(url, quality, mode):
    """
    Generates a stream of data using ffmpeg - STRICT RESOLUTION + TRANSCODING version.
    """
    base_dir = os.path.dirname(__file__)
    ffmpeg_path = os.path.abspath(os.path.join(base_dir, 'bin', 'ffmpeg.exe'))
    
    # 1. Fetch info 
    ydl_opts_info = {'skip_download': True, 'quiet': True, 'no_warnings': True}
    target_height = quality if quality else '1080'
    ext = "mp4"
    content_type = "video/mp4"

    try:
        with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
            print(f"Fetching metadata for stream: {url}")
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise Exception(f"Failed to fetch video info: {str(e)}")

    video_url = None
    audio_url = None
    selected_video_fmt = None
    
    if mode == "video":
        target_height_int = int(target_height) if str(target_height).isdigit() else 1080
        video_id = _get_best_video_format_id(info, target_height_int)
        formats = info.get('formats', [])
        
        if video_id and video_id != 'bestvideo':
            selected_video_fmt = next((f for f in formats if f['format_id'] == video_id), None)
            
        if not selected_video_fmt:
            candidates = [f for f in formats if f.get('vcodec') != 'none' and f.get('height')]
            if candidates:
                # Prefer H.264 candidates for streaming stability
                def stream_score(f):
                    score = (f.get('height') or 0)
                    if 'avc1' in f.get('vcodec', '') or 'h264' in f.get('vcodec', ''):
                        score += 50000 
                    return score
                selected_video_fmt = max(candidates, key=stream_score) 
            else:
                selected_video_fmt = None
            
        if selected_video_fmt:
            video_url = selected_video_fmt['url']
            print(f"=" * 60)
            print(f"STREAMING SELECTED: {selected_video_fmt.get('width')}x{selected_video_fmt.get('height')}")
            print(f"Format ID: {selected_video_fmt.get('format_id')}, Codec: {selected_video_fmt.get('vcodec')}")
            print(f"=" * 60)
        
        # Audio selection: Prefer M4A (AAC) first, otherwise take best and transcode
        audio_candidates = [f for f in formats if f.get('acodec') != 'none' and f.get('vcodec') == 'none']
        if audio_candidates:
            # Try to find AAC first
            aac_candidates = [f for f in audio_candidates if 'mp4a' in f.get('acodec', '')]
            if aac_candidates:
                 best_audio = max(aac_candidates, key=lambda f: (f.get('tbr') or 0))
            else:
                 best_audio = max(audio_candidates, key=lambda f: (f.get('tbr') or 0))
            audio_url = best_audio['url']
            
    else:
        ext = "mp3"
        content_type = "audio/mpeg"
        audio_candidates = [f for f in info.get('formats', []) if f.get('acodec') != 'none']
        if audio_candidates:
            best_audio = max(audio_candidates, key=lambda f: (f.get('tbr') or 0))
            audio_url = best_audio['url']
            
    # Sanitize title
    title = info.get('title', 'video')
    import re
    safe_title = re.sub(r'[^\w\-_\. ]', '_', title)[:200]
    filename = f"{safe_title}.{ext}"

    ffmpeg_binary = ffmpeg_path if os.path.exists(ffmpeg_path) else "ffmpeg"
    
    input_args = []
    map_args = []
    codec_args = []
    
    network_args = [
        '-reconnect', '1',
        '-reconnect_streamed', '1',
        '-reconnect_delay_max', '5',
        '-multiple_requests', '1',
        '-thread_queue_size', '8192'
    ]
    
    if mode == "video":
        if video_url and audio_url:
             input_args.extend(network_args + ['-i', video_url])
             input_args.extend(network_args + ['-i', audio_url])
             map_args.extend(['-map', '0:v:0', '-map', '1:a:0'])
             
             # VIDEO CODEC: Copy if H.264, else unfortunately we must copy and hope player supports it 
             # Or rely on client player to handle VP9 (most modern browsers do)
             codec_args.extend(['-c:v', 'copy'])
             
             # AUDIO CODEC: ALWAYS TRANSCODE TO AAC for compatibility
             # This fixes "Opus not supported"
             codec_args.extend(['-c:a', 'aac', '-b:a', '192k'])
             
        elif video_url:
             input_args.extend(network_args + ['-i', video_url])
             codec_args = ['-c', 'copy']
        else:
             raise Exception("Could not find suitable video stream")
        
        output_args = [
            '-f', 'mp4',
            '-movflags', 'frag_keyframe+empty_moov+default_base_moof',
            '-bsf:v', 'dump_extra', # Helps with stream format issues
            'pipe:1'
        ]
    else:
        target_url = audio_url if audio_url else video_url
        if not target_url:
            raise Exception("No suitable stream found")
        input_args.extend(network_args + ['-i', target_url])
        bitrate = '192k'
        if '320' in mode: bitrate = '320k'
        elif '128' in mode: bitrate = '128k'
        elif '64' in mode: bitrate = '64k'
        codec_args = ['-vn', '-c:a', 'libmp3lame', '-b:a', bitrate]
        output_args = ['-f', 'mp3', 'pipe:1']
        
    full_cmd = [ffmpeg_binary, '-hide_banner', '-loglevel', 'error'] + input_args + map_args + codec_args + output_args
    
    return (_stream_subprocess(full_cmd), filename, content_type)

def _stream_subprocess(cmd):
    """Yields bytes from a subprocess stdout"""
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, 
        bufsize=1024*1024 
    )
    try:
        while True:
            chunk = process.stdout.read(64 * 1024)
            if not chunk:
                break
            yield chunk
    finally:
        process.stdout.close()
        process.stderr.close()
        process.terminate()

// Tab Switching
function switchTab(tabName) {
    // Hide all tabs
    document.querySelectorAll('.tab-content').forEach(tab => {
        tab.classList.remove('active');
    });

    // Remove active from all buttons
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.classList.remove('active');
    });

    // Show selected tab
    document.getElementById(`${tabName}-tab`).classList.add('active');

    // Add active to clicked button
    event.target.closest('.tab-btn').classList.add('active');

    // Reset progress
    document.getElementById('progress-container').style.display = 'none';
    document.getElementById('bar').style.width = '0%';
}

// Single Download
async function startDownload() {
    const url = document.getElementById("url").value;
    const quality = document.getElementById("quality").value;
    const mode = document.getElementById("mode").value;
    const progressContainer = document.getElementById("progress-container");
    const statusText = document.getElementById("status-text");

    if (!url) {
        alert("Please enter a URL");
        return;
    }

    const button = document.querySelector(".download-btn");
    const originalText = button.innerHTML;
    button.innerHTML = "Starting... <ion-icon name='hourglass'></ion-icon>";
    button.disabled = true;

    progressContainer.style.display = "block";
    statusText.innerText = "Connecting to stream... Download will start shortly.";

    // Construct streaming URL
    const streamUrl = `/stream_download?url=${encodeURIComponent(url)}&quality=${quality}&mode=${mode}`;

    // Trigger download directly
    window.location.href = streamUrl;

    // Reset UI logic
    // Since we cannot detect when the browser actually starts the download from a navigation event,
    // we set a reasonable timeout to reset the button.
    setTimeout(() => {
        button.innerHTML = originalText;
        button.disabled = false;
        statusText.innerText = "Check your browser downloads!";
        // Keep progress container visible for a moment
        setTimeout(() => {
            progressContainer.style.display = "none";
        }, 3000);
    }, 3000);
}


// Check Playlist Info
async function checkPlaylist() {
    const url = document.getElementById("playlist-url").value;

    if (!url) {
        alert("Please enter a playlist URL");
        return;
    }

    const button = event.target;
    const originalText = button.innerHTML;
    button.innerHTML = "Checking... <ion-icon name='hourglass'></ion-icon>";
    button.disabled = true;

    try {
        const res = await fetch("/video_info", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url })
        });

        if (!res.ok) throw new Error("Request failed");

        const data = await res.json();

        if (data.type === 'playlist') {
            document.getElementById('playlist-title').innerText = data.title;
            document.getElementById('playlist-count').innerText = `${data.count} videos`;
            document.getElementById('playlist-info').style.display = 'block';
            document.getElementById('playlist-download-btn').style.display = 'inline-block';
        } else {
            alert("This is not a playlist. Use Single Download tab instead.");
        }
    } catch (e) {
        alert("Error checking playlist: " + e.message);
    } finally {
        button.innerHTML = originalText;
        button.disabled = false;
    }
}

// Download Playlist
async function downloadPlaylist() {
    const url = document.getElementById("playlist-url").value;
    const quality = document.getElementById("playlist-quality").value;
    const mode = document.getElementById("playlist-mode").value;
    const progressContainer = document.getElementById("progress-container");
    const statusText = document.getElementById("status-text");

    const button = event.target;
    const originalText = button.innerHTML;
    button.innerHTML = "Starting... <ion-icon name='hourglass'></ion-icon>";
    button.disabled = true;

    progressContainer.style.display = "block";
    statusText.innerText = "Starting playlist conversion... Files will download in browser when ready.";

    try {
        const res = await fetch("/download_playlist", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, quality, mode })
        });

        if (!res.ok) throw new Error("Request failed");

        const data = await res.json();
        pollProgress(data.task_id, () => {
            button.innerHTML = originalText;
            button.disabled = false;
        });
    } catch (e) {
        alert("Error starting playlist download: " + e.message);
        button.innerHTML = originalText;
        button.disabled = false;
        progressContainer.style.display = "none";
    }
}

// Bulk Download
async function startBulkDownload() {
    const bulkText = document.getElementById("bulk-urls").value;
    const quality = document.getElementById("bulk-quality").value;
    const mode = document.getElementById("bulk-mode").value;

    if (!bulkText.trim()) {
        alert("Please enter at least one URL");
        return;
    }

    const urls = bulkText.split('\n').filter(url => url.trim());

    if (urls.length === 0) {
        alert("No valid URLs found");
        return;
    }

    const button = event.target;
    const originalText = button.innerHTML;
    button.innerHTML = "Starting... <ion-icon name='hourglass'></ion-icon>";
    button.disabled = true;

    try {
        const res = await fetch("/bulk_download", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ urls, quality, mode })
        });

        if (!res.ok) throw new Error("Request failed");

        const data = await res.json();

        // Show bulk progress list
        const progressList = document.getElementById('bulk-progress-list');
        progressList.style.display = 'block';
        progressList.innerHTML = '';

        data.task_ids.forEach((taskId, index) => {
            const progressItem = document.createElement('div');
            progressItem.className = 'bulk-progress-item';
            progressItem.innerHTML = `
                <div class="bulk-item-header">
                    <span>Video ${index + 1}</span>
                    <span id="bulk-status-${taskId}">0%</span>
                </div>
                <div class="progress-bar">
                    <div id="bulk-bar-${taskId}" style="width:0%"></div>
                </div>
            `;
            progressList.appendChild(progressItem);

            // Poll each task
            pollBulkProgress(taskId);
        });

        button.innerHTML = originalText;
        button.disabled = false;
    } catch (e) {
        alert("Error starting bulk download: " + e.message);
        button.innerHTML = originalText;
        button.disabled = false;
    }
}

// Download Subtitles
async function downloadSubtitles() {
    const url = document.getElementById("subtitle-url").value;
    const lang = document.getElementById("subtitle-lang").value;
    const progressContainer = document.getElementById("progress-container");
    const statusText = document.getElementById("status-text");

    if (!url) {
        alert("Please enter a URL");
        return;
    }

    const button = event.target;
    const originalText = button.innerHTML;
    button.innerHTML = "Downloading... <ion-icon name='hourglass'></ion-icon>";
    button.disabled = true;

    progressContainer.style.display = "block";
    statusText.innerText = "Downloading subtitles...";

    try {
        const res = await fetch("/download_subtitles", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ url, lang })
        });

        if (!res.ok) throw new Error("Request failed");

        const data = await res.json();
        pollProgress(data.task_id, () => {
            button.innerHTML = originalText;
            button.disabled = false;
        });
    } catch (e) {
        alert("Error downloading subtitles: " + e.message);
        button.innerHTML = originalText;
        button.disabled = false;
        progressContainer.style.display = "none";
    }
}

// Poll Progress (Enhanced)
function pollProgress(id, callback) {
    const statusText = document.getElementById("status-text");
    const progressContainer = document.getElementById("progress-container");
    const bar = document.getElementById("bar");

    const interval = setInterval(async () => {
        try {
            const res = await fetch(`/progress/${id}`);
            if (res.status === 429) {
                console.warn("Rate limited... stopping polling.");
                clearInterval(interval);
                statusText.innerText = "Server busy (Rate Limit). Try again later.";
                if (callback) callback();
                return;
            }
            const data = await res.json();

            if (data.progress.startsWith("error:")) {
                let errorMsg = data.progress.substring(6).replace(/\x1b\[[0-9;]*m/g, '');

                if (errorMsg.includes("Server is initializing")) {
                    statusText.innerText = errorMsg;
                    const match = errorMsg.match(/(\d+)%/);
                    if (match) {
                        bar.style.width = match[1] + "%";
                        bar.style.backgroundColor = "#ffa500";
                    }
                    return;
                }

                clearInterval(interval);
                alert("Download Error: " + errorMsg);
                resetDownloadButton();
                if (callback) callback();
                return;
            }

            let progress_str = data.progress;
            let downloadUrl = null;

            if (progress_str.includes("|||")) {
                const parts = progress_str.split("|||");
                progress_str = parts[0];
                downloadUrl = parts[1];
            }

            // Hide progress bar once download starts (after 1%)
            if (progress_str !== "0%" && progress_str !== "Initializing...") {
                progressContainer.style.display = "none";
                statusText.innerText = "Processing on server... Your download will start automatically.";
            } else {
                bar.style.width = progress_str;
                statusText.innerText = "Initializing download...";
            }

            if (progress_str === "100%" || downloadUrl) {
                clearInterval(interval);
                progressContainer.style.display = "none";

                if (downloadUrl) {
                    // Trigger browser download
                    const a = document.createElement('a');
                    a.href = downloadUrl;
                    a.download = '';
                    document.body.appendChild(a);
                    a.click();
                    document.body.removeChild(a);
                }

                setTimeout(() => {
                    resetDownloadButton();
                    if (callback) callback();
                }, 1000);
            }
        } catch (e) {
            console.error("Polling error:", e);
        }
    }, 1000);
}


// Poll Bulk Progress
function pollBulkProgress(taskId) {
    const interval = setInterval(async () => {
        try {
            const res = await fetch(`/progress/${taskId}`);
            const data = await res.json();

            const statusEl = document.getElementById(`bulk-status-${taskId}`);
            const barEl = document.getElementById(`bulk-bar-${taskId}`);

            if (data.progress.startsWith("error:")) {
                clearInterval(interval);
                statusEl.innerText = "Error";
                barEl.style.backgroundColor = "#e74c3c";
                return;
            }

            let progress_str = data.progress;
            let downloadUrl = null;

            if (progress_str.includes("|||")) {
                const parts = progress_str.split("|||");
                progress_str = parts[0];
                downloadUrl = parts[1];
            }

            statusEl.innerText = progress_str;
            barEl.style.width = progress_str;

            if (progress_str === "100%" || downloadUrl) {
                clearInterval(interval);
                statusEl.innerText = "Complete";
                barEl.style.backgroundColor = "#27ae60";

                if (downloadUrl) {
                    // Trigger download
                    setTimeout(() => {
                        window.location.href = downloadUrl;
                    }, 500 * parseInt(taskId)); // Stagger downloads
                }
            }
        } catch (e) {
            console.error("Bulk polling error:", e);
        }
    }, 1000);
}

// Helper Functions
function resetDownloadButton() {
    const buttons = document.querySelectorAll(".download-btn");
    buttons.forEach(btn => {
        if (btn.disabled) {
            btn.innerHTML = btn.innerHTML.includes("Download All")
                ? "Download All <ion-icon name='cloud-download'></ion-icon>"
                : "Start Download <ion-icon name='arrow-forward'></ion-icon>";
            btn.disabled = false;
        }
    });

    document.getElementById("bar").style.width = "0%";
    document.getElementById("bar").style.backgroundColor = "";
    document.getElementById("progress-container").style.display = "none";
}

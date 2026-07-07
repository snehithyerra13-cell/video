import { apiRequest, showToast, isLoggedIn } from './app.js';

document.addEventListener('DOMContentLoaded', () => {
    if (!isLoggedIn()) {
        window.location.href = 'login.html';
        return;
    }

    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const uploadForm = document.getElementById('upload-form');
    const uploadSection = document.getElementById('upload-section');
    const detailsSection = document.getElementById('details-section');
    const progressSection = document.getElementById('progress-section');
    
    let selectedFile = null;
    let pollInterval = null;

    // Drag and Drop triggers
    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropZone.classList.add('drag-active');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, (e) => {
            e.preventDefault();
            dropZone.classList.remove('drag-active');
        }, false);
    });

    dropZone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleFileSelection(files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (fileInput.files.length > 0) {
            handleFileSelection(fileInput.files[0]);
        }
    });

    function handleFileSelection(file) {
        // Validate file type is video
        if (!file.type.startsWith('video/')) {
            showToast('Please select a valid video file (MP4, MKV, AVI, etc.)', 'error');
            return;
        }
        
        selectedFile = file;
        
        // Show details form, hide dropzone
        uploadSection.classList.add('hidden');
        detailsSection.classList.remove('hidden');
        
        // Populate default title from filename
        const nameWithoutExt = file.name.substring(0, file.name.lastIndexOf('.')) || file.name;
        document.getElementById('title-input').value = nameWithoutExt;
    }

    // Submit details and start uploading
    uploadForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        if (!selectedFile) return;

        const title = document.getElementById('title-input').value.trim();
        const description = document.getElementById('desc-input').value.trim();

        if (!title) {
            showToast('Title is required', 'error');
            return;
        }

        // Hide form, show progress section
        detailsSection.classList.add('hidden');
        progressSection.classList.remove('hidden');
        
        const progressTitle = document.getElementById('progress-title');
        const progressBar = document.getElementById('progress-bar');
        const progressPercent = document.getElementById('progress-percent');
        const progressStatusText = document.getElementById('progress-status-text');

        try {
            // Step 1: Get presigned S3 upload URL
            progressStatusText.innerText = 'Requesting secure upload authorization...';
            const uploadAuth = await apiRequest('/api/videos/upload-url', {
                method: 'POST',
                body: JSON.stringify({
                    filename: selectedFile.name,
                    content_type: selectedFile.type
                })
            });

            const { upload_url, object_key } = uploadAuth;

            // Step 2: Upload file directly to S3 using XHR (for progress reporting)
            progressStatusText.innerText = 'Uploading video file to secure server...';
            await uploadFileToS3(upload_url, selectedFile, (percent) => {
                progressBar.style.width = `${percent}%`;
                progressPercent.innerText = `${percent}%`;
            });

            // Step 3: Register video in Database and trigger Celery task
            progressStatusText.innerText = 'Registering metadata and initiating transcoding...';
            const videoRecord = await apiRequest('/api/videos', {
                method: 'POST',
                body: JSON.stringify({
                    title,
                    description,
                    raw_file_key: object_key
                })
            });

            const videoId = videoRecord.id;
            
            // Step 4: Poll transcoding status
            pollTranscodingStatus(videoId);

        } catch (err) {
            showToast(err.message || 'Upload failed.', 'error');
            progressStatusText.innerText = 'Upload failed. Please try again.';
            progressStatusText.className += ' text-rose-500';
        }
    });

    function uploadFileToS3(url, file, progressCallback) {
        return new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('PUT', url);
            xhr.setRequestHeader('Content-Type', file.type);

            xhr.upload.onprogress = (event) => {
                if (event.lengthComputable) {
                    const percentComplete = Math.round((event.loaded / event.total) * 100);
                    progressCallback(percentComplete);
                }
            };

            xhr.onload = () => {
                if (xhr.status === 200) {
                    resolve();
                } else {
                    reject(new Error(`S3 upload error: Status ${xhr.status}`));
                }
            };

            xhr.onerror = () => {
                reject(new Error('Network error uploading file.'));
            };

            xhr.send(file);
        });
    }

    function pollTranscodingStatus(videoId) {
        const progressBar = document.getElementById('progress-bar');
        const progressPercent = document.getElementById('progress-percent');
        const progressStatusText = document.getElementById('progress-status-text');
        const transcodeProgressSection = document.getElementById('transcode-progress-section');
        const viewVideoBtn = document.getElementById('view-video-btn');
        const viewLink = document.getElementById('view-video-link');
        
        progressStatusText.innerText = 'Video uploaded successfully. Transcoding started...';
        transcodeProgressSection.classList.remove('hidden');

        // Poll status every 3 seconds
        pollInterval = setInterval(async () => {
            try {
                const statusData = await apiRequest(`/api/videos/${videoId}/status`);
                const { status, progress } = statusData;

                progressBar.style.width = `${progress}%`;
                progressPercent.innerText = `${progress}%`;

                if (status === 'processing') {
                    progressStatusText.innerText = `Generating HLS streams (${progress}% complete)...`;
                } else if (status === 'ready') {
                    clearInterval(pollInterval);
                    progressStatusText.innerText = 'Transcoding complete! Video is ready for streaming.';
                    progressStatusText.className = 'text-emerald-400 font-bold';
                    progressBar.classList.remove('bg-purple-600');
                    progressBar.classList.add('bg-emerald-500');
                    
                    // Show link to view video
                    viewLink.href = `video.html?id=${videoId}`;
                    viewVideoBtn.classList.remove('hidden');
                    showToast('Video processed successfully!', 'success');
                } else if (status === 'failed') {
                    clearInterval(pollInterval);
                    progressStatusText.innerText = 'Processing failed during transcoding. Check file compatibility.';
                    progressStatusText.className = 'text-rose-400 font-bold';
                    showToast('Transcoding pipeline failed.', 'error');
                }
            } catch (err) {
                console.error('Error polling video status:', err);
            }
        }, 3000);
    }
});

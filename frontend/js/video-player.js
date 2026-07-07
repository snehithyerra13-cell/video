import { apiRequest, showToast, formatViews, formatDate, formatDuration } from './app.js';

document.addEventListener('DOMContentLoaded', () => {
    const urlParams = new URLSearchParams(window.location.search);
    const videoId = urlParams.get('id');

    if (!videoId) {
        window.location.href = 'index.html';
        return;
    }

    const videoPlayer = document.getElementById('video-player');
    const videoTitle = document.getElementById('video-title');
    const videoViewsDate = document.getElementById('video-views-date');
    const videoDescription = document.getElementById('video-description');
    const uploaderName = document.getElementById('uploader-name');
    const likeBtn = document.getElementById('like-btn');
    const likeCountText = document.getElementById('like-count');
    const shareBtn = document.getElementById('share-btn');
    const commentsList = document.getElementById('comments-list');
    const commentForm = document.getElementById('comment-form');
    const relatedVideosContainer = document.getElementById('related-videos-container');
    const qualitySelector = document.getElementById('quality-selector');

    let hls = null;
    let isLiked = false;

    // Load Video Data
    async function loadVideoDetails() {
        try {
            // Fetch metadata
            const video = await apiRequest(`/api/videos/${videoId}`);
            
            // Populate basic details
            videoTitle.innerText = video.title;
            videoDescription.innerText = video.description || 'No description provided.';
            uploaderName.innerText = video.uploader_username || 'Creator';
            videoViewsDate.innerText = `${formatViews(video.views_count)} • ${formatDate(video.created_at)}`;
            
            // Set up HLS Video Player
            setupHLSPlayer(video.playlist_url);

            // Record a watch view
            recordWatchView();
            
            // Fetch related videos
            loadRelatedVideos();

            // Fetch comments
            loadComments();

            // Set up like state
            setupLikeState();
        } catch (err) {
            showToast(err.message || 'Error loading video.', 'error');
        }
    }

    function setupHLSPlayer(playlistUrl) {
        if (!playlistUrl) return;

        if (Hls.isSupported()) {
            hls = new Hls();
            hls.loadSource(playlistUrl);
            hls.attachMedia(videoPlayer);
            
            hls.on(Hls.Events.MANIFEST_PARSED, () => {
                // Populate quality selector
                populateQualityLevels();
                videoPlayer.play().catch(() => {
                    // Autoplay prevented, wait for user click
                });
            });

            hls.on(Hls.Events.ERROR, (event, data) => {
                if (data.fatal) {
                    switch (data.type) {
                        case Hls.ErrorTypes.NETWORK_ERROR:
                            hls.startLoad();
                            break;
                        case Hls.ErrorTypes.MEDIA_ERROR:
                            hls.recoverMediaError();
                            break;
                        default:
                            destroyHLS();
                            break;
                    }
                }
            });
        } else if (videoPlayer.canPlayType('application/vnd.apple.mpegurl')) {
            // Safari native support
            videoPlayer.src = playlistUrl;
            qualitySelector.classList.add('hidden'); // Native Safari player doesn't allow level selections via hls.js
        }
    }

    function populateQualityLevels() {
        if (!hls) return;
        
        const levels = hls.levels;
        qualitySelector.innerHTML = '<option value="-1">Auto</option>';
        
        levels.forEach((level, index) => {
            const height = level.height || (index === 0 ? 360 : index === 1 ? 720 : 1080);
            qualitySelector.innerHTML += `<option value="${index}">${height}p</option>`;
        });

        qualitySelector.addEventListener('change', (e) => {
            const levelIndex = parseInt(e.target.value);
            hls.currentLevel = levelIndex;
            showToast(`Quality set to: ${e.target.options[e.target.selectedIndex].text}`, 'info');
        });
    }

    function destroyHLS() {
        if (hls) {
            hls.destroy();
            hls = null;
        }
    }

    async function recordWatchView() {
        try {
            await apiRequest(`/api/videos/${videoId}/watch`, { method: 'POST' });
        } catch (err) {
            console.error('Failed to log watch event:', err);
        }
    }

    async function setupLikeState() {
        try {
            // Check if user is logged in, and if so, query liked videos list to verify if liked
            const loggedInUser = localStorage.getItem('sf_token');
            if (!loggedInUser) {
                likeBtn.disabled = true;
                likeBtn.title = 'Log in to like this video';
                return;
            }
            
            const likedVideos = await apiRequest('/api/users/me/likes');
            isLiked = likedVideos.some(v => v.id === videoId);
            updateLikeUI();
        } catch (err) {
            console.error('Error fetching liked videos list:', err);
        }
    }

    function updateLikeUI() {
        const likeIcon = document.getElementById('like-icon');
        if (isLiked) {
            likeIcon.setAttribute('fill', 'currentColor');
            likeBtn.classList.remove('text-slate-400');
            likeBtn.classList.add('text-purple-500');
        } else {
            likeIcon.setAttribute('fill', 'none');
            likeBtn.classList.remove('text-purple-500');
            likeBtn.classList.add('text-slate-400');
        }
    }

    likeBtn.addEventListener('click', async () => {
        try {
            const method = isLiked ? 'DELETE' : 'POST';
            await apiRequest(`/api/videos/${videoId}/like`, { method });
            isLiked = !isLiked;
            updateLikeUI();
            showToast(isLiked ? 'Added to liked videos' : 'Removed from liked videos', 'success');
        } catch (err) {
            showToast(err.message || 'Error handling like request', 'error');
        }
    });

    shareBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(window.location.href);
        showToast('Link copied to clipboard!', 'success');
    });

    // Comments Handlers
    async function loadComments() {
        try {
            const comments = await apiRequest(`/api/videos/${videoId}/comments`);
            if (comments.length === 0) {
                commentsList.innerHTML = '<p class="text-sm text-slate-500 py-4">No comments yet. Be the first to share your thoughts!</p>';
                return;
            }

            commentsList.innerHTML = comments.map(c => `
                <div class="flex gap-4 py-4 border-b border-slate-900/60 fade-in">
                    <div class="w-10 h-10 rounded-full bg-slate-800 border border-slate-700 text-white font-bold flex items-center justify-center text-sm flex-shrink-0">
                        ${c.username.substring(0, 2).toUpperCase()}
                    </div>
                    <div class="flex-1">
                        <div class="flex items-center gap-2 mb-1">
                            <span class="text-sm font-bold text-white">${c.username}</span>
                            <span class="text-xs text-slate-400">${formatDate(c.created_at)}</span>
                        </div>
                        <p class="text-sm text-slate-300">${c.content}</p>
                    </div>
                </div>
            `).join('');
        } catch (err) {
            commentsList.innerHTML = '<p class="text-sm text-rose-400">Failed to load comments.</p>';
        }
    }

    commentForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const contentInput = document.getElementById('comment-input');
        const content = contentInput.value.trim();

        if (!content) return;

        try {
            await apiRequest(`/api/videos/${videoId}/comments`, {
                method: 'POST',
                body: JSON.stringify({ content })
            });

            contentInput.value = '';
            showToast('Comment posted!', 'success');
            loadComments(); // Refresh comments list
        } catch (err) {
            showToast(err.message || 'Failed to post comment. Ensure you are logged in.', 'error');
        }
    });

    // Related Videos Sidebar
    async function loadRelatedVideos() {
        try {
            const videos = await apiRequest('/api/videos');
            const filtered = videos.filter(v => v.id !== videoId);

            if (filtered.length === 0) {
                relatedVideosContainer.innerHTML = '<p class="text-xs text-slate-500">No other videos available.</p>';
                return;
            }

            relatedVideosContainer.innerHTML = filtered.map(v => `
                <a href="video.html?id=${v.id}" class="flex gap-3 hover:bg-slate-900/50 p-2 rounded-xl transition-all">
                    <!-- Thumbnail -->
                    <div class="relative w-32 aspect-video bg-slate-900 rounded-lg overflow-hidden flex-shrink-0">
                        <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400&q=80'}" alt="${v.title}" class="w-full h-full object-cover">
                        <span class="absolute bottom-1 right-1 bg-black/85 text-[10px] font-bold px-1.5 py-0.5 rounded">${formatDuration(v.duration)}</span>
                    </div>
                    <!-- Details -->
                    <div class="flex-1 min-w-0">
                        <h4 class="text-sm font-bold text-white truncate line-clamp-2">${v.title}</h4>
                        <p class="text-xs text-slate-400 mt-1 truncate">${v.uploader_username}</p>
                        <p class="text-[10px] text-slate-500 mt-0.5">${formatViews(v.views_count)}</p>
                    </div>
                </a>
            `).join('');
        } catch (err) {
            relatedVideosContainer.innerHTML = '<p class="text-xs text-rose-400">Failed to load recommendations.</p>';
        }
    }

    loadVideoDetails();
});

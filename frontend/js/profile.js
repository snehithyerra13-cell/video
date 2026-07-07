import { apiRequest, showToast, formatViews, formatDuration, formatDate, isLoggedIn } from './app.js';

document.addEventListener('DOMContentLoaded', () => {
    if (!isLoggedIn()) {
        window.location.href = 'login.html';
        return;
    }

    const usernameHeader = document.getElementById('username-header');
    const emailHeader = document.getElementById('email-header');
    const tabButtons = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');
    
    const videosGrid = document.getElementById('my-videos-grid');
    const historyGrid = document.getElementById('watch-history-grid');
    const likesGrid = document.getElementById('liked-videos-grid');

    // Populate user profile info
    const user = JSON.parse(localStorage.getItem('sf_user'));
    if (user) {
        usernameHeader.innerText = user.username;
        emailHeader.innerText = user.email;
    }

    // Switch Tabs
    tabButtons.forEach(button => {
        button.addEventListener('click', () => {
            const targetTab = button.dataset.tab;
            
            // Toggle buttons
            tabButtons.forEach(btn => {
                btn.classList.remove('border-purple-500', 'text-purple-500');
                btn.classList.add('border-transparent', 'text-slate-400');
            });
            button.classList.add('border-purple-500', 'text-purple-500');
            button.classList.remove('border-transparent', 'text-slate-400');

            // Toggle grids
            tabContents.forEach(content => {
                content.classList.add('hidden');
            });
            document.getElementById(`${targetTab}-tab`).classList.remove('hidden');

            // Trigger content loading
            if (targetTab === 'my-videos') loadMyVideos();
            if (targetTab === 'watch-history') loadWatchHistory();
            if (targetTab === 'liked-videos') loadLikedVideos();
        });
    });

    // 1. Fetch & Load Uploaded Videos
    async function loadMyVideos() {
        videosGrid.innerHTML = '<div class="col-span-full text-center py-8 text-slate-400">Loading your videos...</div>';
        try {
            const videos = await apiRequest('/api/users/me/videos');
            if (videos.length === 0) {
                videosGrid.innerHTML = `
                    <div class="col-span-full text-center py-12 bg-slate-950/40 rounded-2xl border border-slate-900">
                        <p class="text-slate-400 mb-4">You haven't uploaded any videos yet.</p>
                        <a href="upload.html" class="bg-gradient-accent text-white px-5 py-2.5 rounded-full font-semibold shadow-md hover:opacity-90 inline-block text-sm">Upload Now</a>
                    </div>
                `;
                return;
            }

            videosGrid.innerHTML = videos.map(v => `
                <div class="glass-panel rounded-2xl overflow-hidden card-hover relative flex flex-col h-full fade-in" id="video-card-${v.id}">
                    <!-- Video Link -->
                    <a href="${v.status === 'ready' ? `video.html?id=${v.id}` : '#'}" class="block relative aspect-video bg-slate-950">
                        <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400&q=80'}" alt="${v.title}" class="w-full h-full object-cover">
                        ${v.status === 'ready' ? `<span class="absolute bottom-2 right-2 bg-black/85 text-xs font-bold px-2 py-0.5 rounded">${formatDuration(v.duration)}</span>` : ''}
                        
                        <!-- Transcode Status Overlay -->
                        ${v.status !== 'ready' ? `
                            <div class="absolute inset-0 bg-black/75 flex flex-col items-center justify-center p-4 text-center">
                                <span class="text-xs font-semibold px-2.5 py-0.5 rounded-full ${v.status === 'failed' ? 'bg-rose-900/80 text-rose-300 border border-rose-700' : 'bg-yellow-900/80 text-yellow-300 border border-yellow-700'}">
                                    ${v.status.toUpperCase()}
                                </span>
                                <p class="text-[10px] text-slate-400 mt-2">Click to check upload page or refresh status</p>
                            </div>
                        ` : ''}
                    </a>
                    <!-- Card Details -->
                    <div class="p-4 flex-1 flex flex-col justify-between">
                        <div>
                            <h3 class="font-bold text-white text-base line-clamp-1 mb-1">${v.title}</h3>
                            <p class="text-xs text-slate-400 line-clamp-2 mb-3">${v.description || 'No description.'}</p>
                        </div>
                        <div class="flex items-center justify-between border-t border-slate-900 pt-3 mt-auto">
                            <span class="text-[11px] text-slate-500">${formatViews(v.views_count)} • ${formatDate(v.created_at)}</span>
                            <button class="delete-btn text-rose-500 hover:text-rose-400 text-xs font-bold px-2 py-1 rounded hover:bg-rose-950/20" data-id="${v.id}">Delete</button>
                        </div>
                    </div>
                </div>
            `).join('');

            // Attach delete button listeners
            document.querySelectorAll('.delete-btn').forEach(btn => {
                btn.onclick = async (e) => {
                    const vid = e.target.dataset.id;
                    if (confirm('Are you sure you want to delete this video? This will permanently delete the database record, transcoding tracks, and raw files.')) {
                        try {
                            await apiRequest(`/api/videos/${vid}`, { method: 'DELETE' });
                            showToast('Video deleted successfully', 'success');
                            const card = document.getElementById(`video-card-${vid}`);
                            if (card) card.remove();
                        } catch (err) {
                            showToast(err.message || 'Failed to delete video.', 'error');
                        }
                    }
                };
            });
        } catch (err) {
            videosGrid.innerHTML = '<div class="col-span-full text-center py-8 text-rose-400">Failed to load uploaded videos.</div>';
        }
    }

    // 2. Fetch & Load Watch History
    async function loadWatchHistory() {
        historyGrid.innerHTML = '<div class="col-span-full text-center py-8 text-slate-400">Loading history...</div>';
        try {
            const videos = await apiRequest('/api/users/me/history');
            if (videos.length === 0) {
                historyGrid.innerHTML = '<div class="col-span-full text-center py-12 text-slate-400">Your watch history is clean. Let\'s explore some videos!</div>';
                return;
            }

            historyGrid.innerHTML = videos.map(v => `
                <div class="glass-panel rounded-2xl overflow-hidden card-hover flex flex-col h-full fade-in">
                    <a href="video.html?id=${v.id}" class="block relative aspect-video bg-slate-950">
                        <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400&q=80'}" alt="${v.title}" class="w-full h-full object-cover">
                        <span class="absolute bottom-2 right-2 bg-black/85 text-xs font-bold px-2 py-0.5 rounded">${formatDuration(v.duration)}</span>
                    </a>
                    <div class="p-4 flex-1 flex flex-col justify-between">
                        <div>
                            <h3 class="font-bold text-white text-base line-clamp-1 mb-1">${v.title}</h3>
                            <p class="text-xs text-slate-400 mb-2">By ${v.uploader_username}</p>
                        </div>
                        <span class="text-[11px] text-slate-500">${formatViews(v.views_count)}</span>
                    </div>
                </div>
            `).join('');
        } catch (err) {
            historyGrid.innerHTML = '<div class="col-span-full text-center py-8 text-rose-400">Failed to load watch history.</div>';
        }
    }

    // 3. Fetch & Load Liked Videos
    async function loadLikedVideos() {
        likesGrid.innerHTML = '<div class="col-span-full text-center py-8 text-slate-400">Loading liked videos...</div>';
        try {
            const videos = await apiRequest('/api/users/me/likes');
            if (videos.length === 0) {
                likesGrid.innerHTML = '<div class="col-span-full text-center py-12 text-slate-400">No liked videos yet.</div>';
                return;
            }

            likesGrid.innerHTML = videos.map(v => `
                <div class="glass-panel rounded-2xl overflow-hidden card-hover flex flex-col h-full fade-in">
                    <a href="video.html?id=${v.id}" class="block relative aspect-video bg-slate-950">
                        <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=400&q=80'}" alt="${v.title}" class="w-full h-full object-cover">
                        <span class="absolute bottom-2 right-2 bg-black/85 text-xs font-bold px-2 py-0.5 rounded">${formatDuration(v.duration)}</span>
                    </a>
                    <div class="p-4 flex-1 flex flex-col justify-between">
                        <div>
                            <h3 class="font-bold text-white text-base line-clamp-1 mb-1">${v.title}</h3>
                            <p class="text-xs text-slate-400 mb-2">By ${v.uploader_username}</p>
                        </div>
                        <span class="text-[11px] text-slate-500">${formatViews(v.views_count)}</span>
                    </div>
                </div>
            `).join('');
        } catch (err) {
            likesGrid.innerHTML = '<div class="col-span-full text-center py-8 text-rose-400">Failed to load liked videos.</div>';
        }
    }

    // Load initial tab
    loadMyVideos();
});

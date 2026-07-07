import { apiRequest, renderLayout, renderVideoSkeletons, formatViews, formatDate, formatDuration } from './app.js';

document.addEventListener('DOMContentLoaded', () => {
    // Render shared header/sidebar
    renderLayout();

    const videoGrid = document.getElementById('video-grid');
    const pageTitle = document.getElementById('page-title');
    const trigger = document.getElementById('load-more-trigger');

    let limit = 8;
    let offset = 0;
    let isLoading = false;
    let hasMore = true;

    // Parse URL params
    const urlParams = new URLSearchParams(window.location.search);
    const searchQuery = urlParams.get('search');
    const isTrending = urlParams.get('trending') === 'true';

    // Update Title based on Route
    if (searchQuery) {
        pageTitle.innerText = `Search Results for "${searchQuery}"`;
    } else if (isTrending) {
        pageTitle.innerText = 'Trending Videos';
        trigger.classList.add('hidden'); // Disable infinite scroll on trending
        hasMore = false;
    } else {
        pageTitle.innerText = 'Latest Uploads';
    }

    async function fetchVideos() {
        if (isLoading || !hasMore) return;
        isLoading = true;

        // Render skeleton loaders on first load
        if (offset === 0) {
            renderVideoSkeletons(videoGrid, limit);
        }

        try {
            let endpoint = '';
            if (isTrending) {
                endpoint = '/api/videos/trending';
            } else {
                endpoint = `/api/videos?limit=${limit}&offset=${offset}`;
                if (searchQuery) {
                    endpoint += `&search=${encodeURIComponent(searchQuery)}`;
                }
            }

            const videos = await apiRequest(endpoint);

            // Clear skeletons on first load
            if (offset === 0) {
                videoGrid.innerHTML = '';
            }

            if (videos.length === 0) {
                if (offset === 0) {
                    videoGrid.innerHTML = `
                        <div class="col-span-full text-center py-20 text-slate-400">
                            <p class="text-lg font-bold mb-2">No videos found</p>
                            <p class="text-sm">Try checking your search terms or upload a new stream.</p>
                        </div>
                    `;
                }
                hasMore = false;
                trigger.classList.add('hidden');
                isLoading = false;
                return;
            }

            // Append Video Cards
            const cardsHtml = videos.map(v => `
                <a href="video.html?id=${v.id}" class="flex flex-col gap-3 group fade-in">
                    <!-- Thumbnail -->
                    <div class="relative w-full aspect-video bg-slate-900 rounded-2xl overflow-hidden shadow-lg border border-slate-900/60 card-hover">
                        <img src="${v.thumbnail_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=600&q=80'}" alt="${v.title}" class="w-full h-full object-cover">
                        <span class="absolute bottom-2.5 right-2.5 bg-black/85 text-xs font-bold px-2 py-0.5 rounded">${formatDuration(v.duration)}</span>
                    </div>
                    <!-- Details -->
                    <div class="flex gap-3 px-1">
                        <!-- Creator Initial Circle -->
                        <div class="w-9 h-9 rounded-full bg-slate-800 border border-slate-700 text-white font-bold flex items-center justify-center text-xs flex-shrink-0">
                            ${v.uploader_username ? v.uploader_username.substring(0, 2).toUpperCase() : 'C'}
                        </div>
                        <div class="flex-1 min-w-0">
                            <h3 class="font-bold text-white text-sm leading-snug group-hover:text-purple-400 transition-colors line-clamp-2">${v.title}</h3>
                            <p class="text-xs text-slate-400 mt-1 truncate">${v.uploader_username || 'Creator'}</p>
                            <p class="text-[11px] text-slate-500 mt-0.5">${formatViews(v.views_count)} • ${formatDate(v.created_at)}</p>
                        </div>
                    </div>
                </a>
            `).join('');

            videoGrid.insertAdjacentHTML('beforeend', cardsHtml);
            
            // Advance offset
            offset += limit;

            // If we got back fewer than the requested limit, we're at the end
            if (videos.length < limit || isTrending) {
                hasMore = false;
                trigger.classList.add('hidden');
            }
        } catch (err) {
            console.error('Error fetching videos:', err);
            if (offset === 0) {
                videoGrid.innerHTML = '<div class="col-span-full text-center text-rose-400 py-10">Failed to load videos feed.</div>';
            }
            trigger.classList.add('hidden');
        } finally {
            isLoading = false;
        }
    }

    // Set up Infinite Scroll Intersection Observer
    if (!isTrending) {
        const observer = new IntersectionObserver((entries) => {
            if (entries[0].isIntersecting && !isLoading && hasMore) {
                fetchVideos();
            }
        }, {
            rootMargin: '100px'
        });
        observer.observe(trigger);
    } else {
        fetchVideos(); // Fetch once for trending
    }
});

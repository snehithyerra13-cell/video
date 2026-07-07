import { apiRequest, renderLayout, showToast, getUser, isLoggedIn } from './app.js';

document.addEventListener('DOMContentLoaded', async () => {
    // 1. Guard check
    if (!isLoggedIn()) {
        window.location.href = 'login.html';
        return;
    }
    const user = getUser();
    if (!user || !user.is_admin) {
        showToast('Access Denied. Administrator permissions required.', 'error');
        setTimeout(() => {
            window.location.href = 'index.html';
        }, 1500);
        return;
    }

    // Render shared header/sidebar
    renderLayout();

    const totalUsersText = document.getElementById('total-users');
    const totalVideosText = document.getElementById('total-videos');
    const processingVideosText = document.getElementById('processing-videos');
    const failedVideosText = document.getElementById('failed-videos');
    const readyVideosText = document.getElementById('ready-videos');

    async function loadStats() {
        try {
            const stats = await apiRequest('/api/users/admin/stats');
            
            totalUsersText.innerText = stats.total_users;
            totalVideosText.innerText = stats.total_videos;
            processingVideosText.innerText = stats.processing_videos;
            failedVideosText.innerText = stats.failed_videos;
            readyVideosText.innerText = stats.ready_videos;
        } catch (err) {
            showToast(err.message || 'Failed to load admin stats.', 'error');
        }
    }

    loadStats();
});

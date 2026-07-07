// Global Application Utilities & API Config

export const API_BASE_URL = window.location.origin.includes('http') 
    ? window.location.origin 
    : 'http://localhost:8000';

// Auth State Helpers
export function getToken() {
    return localStorage.getItem('sf_token');
}

export function saveToken(token) {
    localStorage.setItem('sf_token', token);
}

export function removeToken() {
    localStorage.removeItem('sf_token');
    localStorage.removeItem('sf_user');
}

export function saveUser(user) {
    localStorage.setItem('sf_user', JSON.stringify(user));
}

export function getUser() {
    const user = localStorage.getItem('sf_user');
    return user ? JSON.parse(user) : null;
}

export function isLoggedIn() {
    return !!getToken();
}

export function logout() {
    removeToken();
    showToast('Logged out successfully', 'info');
    setTimeout(() => {
        window.location.href = 'login.html';
    }, 1000);
}

// Fetch API Wrapper
export async function apiRequest(endpoint, options = {}) {
    const token = getToken();
    const headers = {
        'Content-Type': 'application/json',
        ...(options.headers || {})
    };

    if (token) {
        headers['Authorization'] = `Bearer ${token}`;
    }

    const config = {
        ...options,
        headers
    };

    try {
        const response = await fetch(`${API_BASE_URL}${endpoint}`, config);
        
        // Handle unauthorized token expiry
        if (response.status === 401 && !endpoint.includes('/auth/login')) {
            removeToken();
            window.location.href = 'login.html';
            throw new Error('Session expired. Please log in again.');
        }

        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.detail || 'Something went wrong');
        }
        return data;
    } catch (error) {
        loggerError(error.message);
        throw error;
    }
}

function loggerError(msg) {
    console.error(`[API Error]: ${msg}`);
}

// Global Toast Notifications
export function showToast(message, type = 'info') {
    let container = document.getElementById('toast-container');
    if (!container) {
        container = document.createElement('div');
        container.id = 'toast-container';
        container.className = 'fixed bottom-5 right-5 z-50 flex flex-col gap-2 pointer-events-none max-w-sm';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = 'fade-in pointer-events-auto p-4 rounded-xl shadow-lg border text-sm font-medium flex items-center gap-3 transition-all duration-300 transform translate-y-0';
    
    // Theme styling
    if (type === 'success') {
        toast.className += ' bg-emerald-950/90 text-emerald-400 border-emerald-800';
    } else if (type === 'error') {
        toast.className += ' bg-rose-950/90 text-rose-400 border-rose-800';
    } else {
        toast.className += ' bg-slate-900/95 text-slate-200 border-slate-800';
    }

    toast.innerHTML = `
        <span class="flex-1">${message}</span>
        <button class="hover:text-white focus:outline-none ml-2">&times;</button>
    `;

    // Dismiss button handler
    toast.querySelector('button').onclick = () => {
        toast.remove();
    };

    container.appendChild(toast);

    // Auto-remove after 4 seconds
    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateY(10px)';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// Render Header & Sidebar Layout Dynamically
export function renderLayout() {
    const user = getUser();
    const currentPage = window.location.pathname.split('/').pop() || 'index.html';
    
    // Header HTML
    const headerPlaceholder = document.getElementById('header-placeholder');
    if (headerPlaceholder) {
        headerPlaceholder.className = 'sticky top-0 z-40 w-full border-b border-slate-900 glass-panel px-4 py-3 flex items-center justify-between gap-4';
        headerPlaceholder.innerHTML = `
            <!-- Logo -->
            <a href="index.html" class="flex items-center gap-2">
                <div class="h-9 w-9 bg-gradient-accent rounded-lg flex items-center justify-center font-bold text-white shadow-lg text-lg">SF</div>
                <span class="text-xl font-extrabold tracking-tight text-white hidden sm:block">Stream<span class="text-gradient-accent">Forge</span></span>
            </a>

            <!-- Search Bar -->
            <form id="search-form" class="flex-1 max-w-lg hidden md:block">
                <div class="relative">
                    <input type="text" id="search-input" placeholder="Search videos, creators..." class="w-full bg-slate-950 border border-slate-800 rounded-full px-5 py-2 pl-11 text-sm focus:outline-none focus:border-purple-600 focus:ring-1 focus:ring-purple-600 text-white transition-all">
                    <svg class="w-4 h-4 text-slate-400 absolute left-4 top-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"></path></svg>
                </div>
            </form>

            <!-- User Auth Buttons -->
            <div class="flex items-center gap-3">
                ${isLoggedIn() ? `
                    <a href="upload.html" class="bg-gradient-accent hover:opacity-90 text-white text-xs sm:text-sm font-semibold py-2 px-4 rounded-full flex items-center gap-2 shadow-md transition-all">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"></path></svg>
                        <span>Upload</span>
                    </a>
                    
                    <!-- Profile Menu Dropdown -->
                    <div class="relative group">
                        <button class="h-9 w-9 rounded-full bg-purple-900 border border-purple-600 text-white font-bold flex items-center justify-center text-sm shadow-md">
                            ${user?.username?.substring(0, 2).toUpperCase() || 'U'}
                        </button>
                        <div class="absolute right-0 mt-2 w-48 bg-slate-950 border border-slate-900 rounded-xl shadow-xl py-2 hidden group-hover:block hover:block">
                            <div class="px-4 py-2 border-b border-slate-900">
                                <p class="text-xs text-slate-400">Signed in as</p>
                                <p class="text-sm font-bold text-white truncate">${user?.username || 'User'}</p>
                            </div>
                            <a href="profile.html" class="block px-4 py-2 text-sm text-slate-300 hover:bg-slate-900 hover:text-white">My Profile</a>
                            ${user?.is_admin ? `<a href="admin.html" class="block px-4 py-2 text-sm text-purple-400 hover:bg-slate-900 hover:text-white">Admin Panel</a>` : ''}
                            <button id="logout-btn" class="w-full text-left block px-4 py-2 text-sm text-rose-400 hover:bg-slate-900 hover:text-white">Log Out</button>
                        </div>
                    </div>
                ` : `
                    <a href="login.html" class="text-slate-300 hover:text-white text-sm font-semibold px-4 py-2">Log In</a>
                    <a href="signup.html" class="bg-gradient-accent hover:opacity-90 text-white text-sm font-semibold py-2 px-5 rounded-full shadow-md transition-all">Sign Up</a>
                `}
            </div>
        `;

        // Attach search form listener
        const searchForm = document.getElementById('search-form');
        if (searchForm) {
            searchForm.onsubmit = (e) => {
                e.preventDefault();
                const query = document.getElementById('search-input').value.trim();
                window.location.href = `index.html?search=${encodeURIComponent(query)}`;
            };
        }

        // Attach logout event
        const logoutBtn = document.getElementById('logout-btn');
        if (logoutBtn) {
            logoutBtn.onclick = logout;
        }
    }

    // Sidebar HTML
    const sidebarPlaceholder = document.getElementById('sidebar-placeholder');
    if (sidebarPlaceholder) {
        sidebarPlaceholder.className = 'w-16 md:w-60 border-r border-slate-950 flex flex-col gap-1 py-4 px-2 min-h-screen bg-slate-950/60';
        sidebarPlaceholder.innerHTML = `
            <!-- Navigation Items -->
            <a href="index.html" class="flex items-center gap-4 py-3 px-3 rounded-xl hover:bg-slate-900/50 hover:text-white text-slate-400 transition-all ${currentPage === 'index.html' && !window.location.search.includes('trending') ? 'nav-active text-white' : ''}">
                <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"></path></svg>
                <span class="text-sm font-semibold hidden md:block">Home</span>
            </a>
            <a href="index.html?trending=true" class="flex items-center gap-4 py-3 px-3 rounded-xl hover:bg-slate-900/50 hover:text-white text-slate-400 transition-all ${window.location.search.includes('trending') ? 'nav-active text-white' : ''}">
                <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path></svg>
                <span class="text-sm font-semibold hidden md:block">Trending</span>
            </a>
            ${isLoggedIn() ? `
                <a href="upload.html" class="flex items-center gap-4 py-3 px-3 rounded-xl hover:bg-slate-900/50 hover:text-white text-slate-400 transition-all ${currentPage === 'upload.html' ? 'nav-active text-white' : ''}">
                    <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12"></path></svg>
                    <span class="text-sm font-semibold hidden md:block">Upload Video</span>
                </a>
                <a href="profile.html" class="flex items-center gap-4 py-3 px-3 rounded-xl hover:bg-slate-900/50 hover:text-white text-slate-400 transition-all ${currentPage === 'profile.html' ? 'nav-active text-white' : ''}">
                    <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"></path></svg>
                    <span class="text-sm font-semibold hidden md:block">My Profile</span>
                </a>
                ${user?.is_admin ? `
                    <div class="h-px bg-slate-900 my-4"></div>
                    <a href="admin.html" class="flex items-center gap-4 py-3 px-3 rounded-xl hover:bg-slate-900/50 text-purple-400 hover:text-purple-300 transition-all ${currentPage === 'admin.html' ? 'nav-active text-purple-300' : ''}">
                        <svg class="w-6 h-6 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 002 2h2a2 2 0 002-2z"></path></svg>
                        <span class="text-sm font-semibold hidden md:block">Admin Stats</span>
                    </a>
                ` : ''}
            ` : ''}
        `;
    }
}

// Skeletons
export function renderVideoSkeletons(container, count = 8) {
    let html = '';
    for (let i = 0; i < count; i++) {
        html += `
            <div class="flex flex-col gap-3">
                <div class="w-full aspect-video skeleton rounded-xl"></div>
                <div class="flex gap-3">
                    <div class="w-10 h-10 rounded-full skeleton flex-shrink-0"></div>
                    <div class="flex-1 flex flex-col gap-2">
                        <div class="h-4 w-4/5 skeleton rounded"></div>
                        <div class="h-3 w-3/5 skeleton rounded"></div>
                        <div class="h-3 w-2/5 skeleton rounded"></div>
                    </div>
                </div>
            </div>
        `;
    }
    container.innerHTML = html;
}

export function renderCommentSkeletons(container, count = 3) {
    let html = '';
    for (let i = 0; i < count; i++) {
        html += `
            <div class="flex gap-3 py-3 border-b border-slate-900">
                <div class="w-10 h-10 rounded-full skeleton flex-shrink-0"></div>
                <div class="flex-1 flex flex-col gap-2">
                    <div class="h-3 w-1/4 skeleton rounded"></div>
                    <div class="h-4 w-full skeleton rounded"></div>
                </div>
            </div>
        `;
    }
    container.innerHTML = html;
}

// Formatters
export function formatViews(count) {
    if (count >= 1000000) return (count / 1000000).toFixed(1) + 'M views';
    if (count >= 1000) return (count / 1000).toFixed(1) + 'K views';
    return count + ' views';
}

export function formatDuration(seconds) {
    if (!seconds) return '0:00';
    const mins = Math.floor(seconds / 60);
    const secs = seconds % 60;
    return `${mins}:${secs.toString().padStart(2, '0')}`;
}

export function formatDate(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const diff = Math.floor((now - date) / 1000);
    
    if (diff < 60) return 'Just now';
    if (diff < 3600) return Math.floor(diff / 60) + ' minutes ago';
    if (diff < 86400) return Math.floor(diff / 3600) + ' hours ago';
    if (diff < 2592000) return Math.floor(diff / 86400) + ' days ago';
    return date.toLocaleDateString();
}

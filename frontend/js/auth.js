import { apiRequest, saveToken, saveUser, showToast, isLoggedIn } from './app.js';

document.addEventListener('DOMContentLoaded', () => {
    // Redirect if already logged in
    if (isLoggedIn() && (window.location.pathname.includes('login.html') || window.location.pathname.includes('signup.html'))) {
        window.location.href = 'index.html';
        return;
    }

    // Login Form Handler
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const username = loginForm.username.value.trim();
            const password = loginForm.password.value;

            if (!username || !password) {
                showToast('Please fill in all fields', 'error');
                return;
            }

            // Show loading state
            const submitBtn = loginForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerText;
            submitBtn.disabled = true;
            submitBtn.innerText = 'Logging in...';

            try {
                // Request token
                const tokenData = await apiRequest('/api/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });

                saveToken(tokenData.access_token);
                
                // Fetch logged-in user details to save
                const userData = await apiRequest('/api/users/me', {
                    headers: { 'Authorization': `Bearer ${tokenData.access_token}` }
                });
                
                saveUser(userData);
                showToast('Logged in successfully!', 'success');
                
                setTimeout(() => {
                    window.location.href = 'index.html';
                }, 800);
            } catch (err) {
                showToast(err.message || 'Login failed. Please check credentials.', 'error');
                submitBtn.disabled = false;
                submitBtn.innerText = originalText;
            }
        });
    }

    // Signup Form Handler
    const signupForm = document.getElementById('signup-form');
    if (signupForm) {
        signupForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const username = signupForm.username.value.trim();
            const email = signupForm.email.value.trim();
            const password = signupForm.password.value;
            const confirmPassword = signupForm.confirm_password.value;

            // Basic checks
            if (!username || !email || !password || !confirmPassword) {
                showToast('Please fill in all fields', 'error');
                return;
            }
            if (password.length < 6) {
                showToast('Password must be at least 6 characters long', 'error');
                return;
            }
            if (password !== confirmPassword) {
                showToast('Passwords do not match', 'error');
                return;
            }

            const submitBtn = signupForm.querySelector('button[type="submit"]');
            const originalText = submitBtn.innerText;
            submitBtn.disabled = true;
            submitBtn.innerText = 'Creating account...';

            try {
                // 1. Sign up
                await apiRequest('/api/auth/signup', {
                    method: 'POST',
                    body: JSON.stringify({ username, email, password })
                });

                showToast('Account created! Logging in...', 'success');

                // 2. Perform auto login
                const tokenData = await apiRequest('/api/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });

                saveToken(tokenData.access_token);

                const userData = await apiRequest('/api/users/me', {
                    headers: { 'Authorization': `Bearer ${tokenData.access_token}` }
                });

                saveUser(userData);
                
                setTimeout(() => {
                    window.location.href = 'index.html';
                }, 1000);
            } catch (err) {
                showToast(err.message || 'Signup failed.', 'error');
                submitBtn.disabled = false;
                submitBtn.innerText = originalText;
            }
        });
    }
});

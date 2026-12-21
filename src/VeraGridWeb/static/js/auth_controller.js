/**
 * VeraGrid Web - Authentication & Organization Controller
 * Pure Vanilla JavaScript ES Module (Zero Framework)
 */

export class AuthController {
    constructor() {
        this.currentUser = null;
        this.currentOrg = null;
        this.googleClientId = null;

        this.initDomReferences();
        this.initEventListeners();
        this.loadConfigAndCheckAuth();
    }

    initDomReferences() {
        this.authContainer = document.getElementById('auth-container');
        this.btnLoginModal = document.getElementById('btn-login-modal');
        this.authLabel = document.getElementById('auth-label');
        this.userMenu = document.getElementById('user-menu');
        this.userMenuName = document.getElementById('user-menu-name');
        this.userMenuEmail = document.getElementById('user-menu-email');
        this.userMenuOrg = document.getElementById('user-menu-org');
        this.btnLogout = document.getElementById('btn-logout');

        this.modalAuth = document.getElementById('modal-auth');
        this.btnAuthClose = document.getElementById('btn-auth-close');
        this.tabLogin = document.getElementById('tab-login');
        this.tabRegister = document.getElementById('tab-register');
        this.authModalTitle = document.getElementById('auth-modal-title');

        this.btnGoogleSignIn = document.getElementById('btn-google-signin');

        this.formLogin = document.getElementById('form-login');
        this.loginEmailInput = document.getElementById('login-email');
        this.loginPasswordInput = document.getElementById('login-password');
        this.loginErrorEl = document.getElementById('login-error');

        this.formRegister = document.getElementById('form-register');
        this.regNameInput = document.getElementById('reg-name');
        this.regEmailInput = document.getElementById('reg-email');
        this.regOrgInput = document.getElementById('reg-org');
        this.regPasswordInput = document.getElementById('reg-password');
        this.regErrorEl = document.getElementById('reg-error');
    }

    initEventListeners() {
        // Toggle user menu or open login modal
        if (this.btnLoginModal) {
            this.btnLoginModal.addEventListener('click', (e) => {
                e.stopPropagation();
                if (this.currentUser) {
                    this.toggleUserMenu();
                } else {
                    this.openModal('login');
                }
            });
        }

        // Close user menu when clicking outside
        document.addEventListener('click', () => {
            if (this.userMenu && !this.userMenu.classList.contains('hidden')) {
                this.userMenu.classList.add('hidden');
            }
        });

        // Close modal
        if (this.btnAuthClose) {
            this.btnAuthClose.addEventListener('click', () => this.closeModal());
        }

        if (this.modalAuth) {
            this.modalAuth.addEventListener('click', (e) => {
                if (e.target === this.modalAuth) {
                    this.closeModal();
                }
            });
        }

        window.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.modalAuth && !this.modalAuth.classList.contains('hidden')) {
                this.closeModal();
            }
        });

        // Tabs
        if (this.tabLogin) {
            this.tabLogin.addEventListener('click', () => this.switchTab('login'));
        }
        if (this.tabRegister) {
            this.tabRegister.addEventListener('click', () => this.switchTab('register'));
        }

        // Form submissions
        if (this.formLogin) {
            this.formLogin.addEventListener('submit', (e) => this.onLoginSubmit(e));
        }
        if (this.formRegister) {
            this.formRegister.addEventListener('submit', (e) => this.onRegisterSubmit(e));
        }

        // Logout
        if (this.btnLogout) {
            this.btnLogout.addEventListener('click', () => this.onLogoutClick());
        }

        // Google Sign-In button
        if (this.btnGoogleSignIn) {
            this.btnGoogleSignIn.addEventListener('click', () => this.triggerGoogleSignIn());
        }
    }

    async loadConfigAndCheckAuth() {
        try {
            const configRes = await fetch('/api/auth/config');
            if (configRes.ok) {
                const cfg = await configRes.json();
                this.googleClientId = cfg.google_client_id;
                if (this.googleClientId) {
                    this.loadGoogleScript();
                }
            }
        } catch (err) {
            console.warn('Could not load auth config:', err);
        }

        await this.checkAuthStatus();
    }

    loadGoogleScript() {
        if (document.getElementById('google-gsi-script')) return;
        const script = document.createElement('script');
        script.id = 'google-gsi-script';
        script.src = 'https://accounts.google.com/gsi/client';
        script.async = true;
        script.defer = true;
        script.onload = () => {
            if (window.google && this.googleClientId) {
                window.google.accounts.id.initialize({
                    client_id: this.googleClientId,
                    callback: (resp) => this.handleGoogleCredentialResponse(resp),
                });
            }
        };
        document.head.appendChild(script);
    }

    async checkAuthStatus() {
        try {
            const res = await fetch('/api/auth/me');
            if (res.ok) {
                const data = await res.json();
                if (data.authenticated && data.user) {
                    this.currentUser = data.user;
                    this.currentOrg = data.organization;
                    this.updateUiLoggedIn();
                    return;
                }
            }
        } catch (err) {
            console.warn('Check auth status failed:', err);
        }

        this.currentUser = null;
        this.currentOrg = null;
        this.updateUiLoggedOut();
    }

    updateUiLoggedIn() {
        if (!this.btnLoginModal || !this.authLabel) return;

        this.btnLoginModal.classList.add('logged-in');
        const orgName = this.currentOrg ? this.currentOrg.name : 'Org';
        const userName = this.currentUser ? this.currentUser.name : 'User';
        this.authLabel.textContent = `${userName} (${orgName})`;

        if (this.userMenuName) this.userMenuName.textContent = userName;
        if (this.userMenuEmail) this.userMenuEmail.textContent = this.currentUser.email;
        if (this.userMenuOrg) this.userMenuOrg.textContent = orgName;
    }

    updateUiLoggedOut() {
        if (!this.btnLoginModal || !this.authLabel) return;

        this.btnLoginModal.classList.remove('logged-in');
        this.authLabel.textContent = 'Sign In';

        if (this.userMenu) {
            this.userMenu.classList.add('hidden');
        }
    }

    toggleUserMenu() {
        if (!this.userMenu) return;
        this.userMenu.classList.toggle('hidden');
    }

    openModal(tab = 'login') {
        if (!this.modalAuth) return;
        this.clearErrors();
        this.switchTab(tab);
        this.modalAuth.classList.remove('hidden');
    }

    closeModal() {
        if (!this.modalAuth) return;
        this.modalAuth.classList.add('hidden');
        this.clearErrors();
    }

    switchTab(tab) {
        if (tab === 'login') {
            this.tabLogin?.classList.add('active');
            this.tabRegister?.classList.remove('active');
            this.formLogin?.classList.remove('hidden');
            this.formRegister?.classList.add('hidden');
            if (this.authModalTitle) this.authModalTitle.textContent = 'Sign In to VeraGrid';
        } else {
            this.tabRegister?.classList.add('active');
            this.tabLogin?.classList.remove('active');
            this.formRegister?.classList.remove('hidden');
            this.formLogin?.classList.add('hidden');
            if (this.authModalTitle) this.authModalTitle.textContent = 'Create VeraGrid Account';
        }
        this.clearErrors();
    }

    clearErrors() {
        if (this.loginErrorEl) {
            this.loginErrorEl.classList.add('hidden');
            this.loginErrorEl.textContent = '';
        }
        if (this.regErrorEl) {
            this.regErrorEl.classList.add('hidden');
            this.regErrorEl.textContent = '';
        }
    }

    async onLoginSubmit(e) {
        e.preventDefault();
        this.clearErrors();

        const email = this.loginEmailInput?.value.trim();
        const password = this.loginPasswordInput?.value;

        if (!email || !password) return;

        try {
            const res = await fetch('/api/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ email: email, password: password }),
            });

            if (res.ok) {
                const data = await res.json();
                this.currentUser = data.user;
                this.currentOrg = data.organization;
                this.updateUiLoggedIn();
                this.closeModal();
            } else {
                const err = await res.json();
                this.showLoginError(err.detail || 'Login failed.');
            }
        } catch (err) {
            this.showLoginError('Network connection error during login.');
        }
    }

    async onRegisterSubmit(e) {
        e.preventDefault();
        this.clearErrors();

        const name = this.regNameInput?.value.trim();
        const email = this.regEmailInput?.value.trim();
        const orgName = this.regOrgInput?.value.trim();
        const password = this.regPasswordInput?.value;

        if (!email || !password) return;

        try {
            const res = await fetch('/api/auth/register', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: name,
                    email: email,
                    organization_name: orgName,
                    password: password,
                }),
            });

            if (res.ok) {
                const data = await res.json();
                this.currentUser = data.user;
                this.currentOrg = data.organization;
                this.updateUiLoggedIn();
                this.closeModal();
            } else {
                const err = await res.json();
                this.showRegisterError(err.detail || 'Registration failed.');
            }
        } catch (err) {
            this.showRegisterError('Network connection error during registration.');
        }
    }

    triggerGoogleSignIn() {
        if (window.google && this.googleClientId) {
            window.google.accounts.id.prompt();
        } else {
            // Prompt user for demo/test Google login or client ID note
            const emailPrompt = prompt(
                'Google Client ID is not configured on this server.\nEnter a work email to simulate Google Sign-In with auto-provisioned organization:',
                'engineer@gridpower.com'
            );
            if (emailPrompt) {
                const testToken = `test-google-token:${emailPrompt.trim()}:${emailPrompt.split('@')[0]}`;
                this.handleGoogleCredentialResponse({ credential: testToken });
            }
        }
    }

    async handleGoogleCredentialResponse(response) {
        if (!response || !response.credential) return;

        try {
            const res = await fetch('/api/auth/google', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ id_token: response.credential }),
            });

            if (res.ok) {
                const data = await res.json();
                this.currentUser = data.user;
                this.currentOrg = data.organization;
                this.updateUiLoggedIn();
                this.closeModal();
            } else {
                const err = await res.json();
                alert(`Google Sign-In failed: ${err.detail || 'Invalid token'}`);
            }
        } catch (err) {
            console.error('Error during Google auth:', err);
        }
    }

    async onLogoutClick() {
        try {
            await fetch('/api/auth/logout', { method: 'POST' });
        } catch (err) {
            console.warn('Logout error:', err);
        }
        this.currentUser = null;
        this.currentOrg = null;
        this.updateUiLoggedOut();
    }

    showLoginError(msg) {
        if (this.loginErrorEl) {
            this.loginErrorEl.textContent = msg;
            this.loginErrorEl.classList.remove('hidden');
        }
    }

    showRegisterError(msg) {
        if (this.regErrorEl) {
            this.regErrorEl.textContent = msg;
            this.regErrorEl.classList.remove('hidden');
        }
    }
}

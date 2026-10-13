/**
 * VeraGrid Web - Simulation Controller & WebSocket Telemetry Monitor
 * Zero Frameworks / Plain ES Module
 */

export class SimulationPanelController {
    constructor(elements, sldRenderer, onResultsReceived) {
        this.runBtn = elements.runBtn;
        this.cancelBtn = elements.cancelBtn;
        this.typeSelect = elements.typeSelect;
        this.progressEl = elements.progressEl;
        this.progressTextEl = elements.progressTextEl;
        this.statusTextEl = elements.statusTextEl;
        this.statusDotEl = elements.statusDotEl;
        this.circuitBadgeEl = elements.circuitBadgeEl;
        this.logConsoleEl = elements.logConsoleEl;

        this.resStatusIndicator = elements.resStatusIndicator;
        this.resElapsed = elements.resElapsed;
        this.resMaxV = elements.resMaxV;
        this.resMinV = elements.resMinV;
        this.resMaxLoading = elements.resMaxLoading;

        this.sldRenderer = sldRenderer;
        this.onResultsReceived = onResultsReceived;

        this.currentSessionId = null;
        this.websocket = null;
        this.isRunning = false;

        this.initEventListeners();
    }

    initEventListeners() {
        this.runBtn.addEventListener('click', () => this.startSimulation());
        this.cancelBtn.addEventListener('click', () => this.cancelSimulation());
    }

    setSessionId(sessionId) {
        this.currentSessionId = sessionId;
        this.runBtn.disabled = !sessionId;
        this.connectTelemetryWebSocket(sessionId);
    }

    connectTelemetryWebSocket(sessionId) {
        if (this.websocket) {
            this.websocket.close();
            this.websocket = null;
        }

        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host}/ws/telemetry/${sessionId}`;

        this.websocket = new WebSocket(wsUrl);

        this.websocket.onopen = () => {
            this.appendLog(`[System] Telemetry stream connected for session ${sessionId.substring(0, 8)}...`);
        };

        this.websocket.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                this.handleTelemetryEvent(data);
            } catch (e) {
                // Ignore parse errors for raw heartbeats
            }
        };

        this.websocket.onclose = () => {
            this.appendLog('[System] Telemetry stream closed.');
        };
    }

    async startSimulation() {
        if (!this.currentSessionId || this.isRunning) return;

        const simType = this.typeSelect.value;
        this.setRunningState(true);
        this.appendLog(`[Sim] Launching ${simType}...`);

        try {
            const response = await fetch(`/api/calculations/${this.currentSessionId}/run`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ simulation_type: simType }),
            });

            if (!response.ok) {
                const err = await response.json();
                this.appendLog(`[Error] Failed to start simulation: ${err.detail || response.statusText}`);
                this.setRunningState(false);
                return;
            }

            // Start polling as backup in case WebSocket is blocked
            this.pollStatusUntilComplete();
        } catch (exc) {
            this.appendLog(`[Error] Network error starting simulation: ${exc.message}`);
            this.setRunningState(false);
        }
    }

    async cancelSimulation() {
        if (!this.currentSessionId || !this.isRunning) return;
        this.appendLog('[Sim] Requesting simulation cancellation...');

        try {
            await fetch(`/api/calculations/${this.currentSessionId}/cancel`, { method: 'POST' });
        } catch (exc) {
            this.appendLog(`[Error] Cancel request failed: ${exc.message}`);
        }
    }

    handleTelemetryEvent(data) {
        if (data.type === 'heartbeat') return;

        if (data.progress !== undefined) {
            const pct = Math.round(data.progress);
            this.progressEl.value = pct;
            this.progressTextEl.textContent = `${pct}%`;
        }

        if (data.message) {
            this.statusTextEl.textContent = data.message;
            this.appendLog(`[Sim] ${data.message}`);
        }

        if (data.status) {
            this.updateStatusBadge(data.status);
            if (data.status === 'COMPLETED') {
                this.setRunningState(false);
                this.fetchResults();
            } else if (data.status === 'FAILED' || data.status === 'CANCELLED') {
                this.setRunningState(false);
            }
        }
    }

    async pollStatusUntilComplete() {
        const intervalId = setInterval(async () => {
            if (!this.isRunning) {
                clearInterval(intervalId);
                return;
            }

            try {
                const res = await fetch(`/api/calculations/${this.currentSessionId}/status`);
                if (res.ok) {
                    const statusData = await res.json();
                    if (statusData.status === 'COMPLETED') {
                        clearInterval(intervalId);
                        this.setRunningState(false);
                        this.updateStatusBadge('COMPLETED');
                        this.fetchResults();
                    } else if (statusData.status === 'FAILED' || statusData.status === 'CANCELLED') {
                        clearInterval(intervalId);
                        this.setRunningState(false);
                        this.updateStatusBadge(statusData.status);
                    }
                }
            } catch (e) {
                // Ignore transient polling errors
            }
        }, 800);
    }

    async fetchResults() {
        try {
            const response = await fetch(`/api/calculations/${this.currentSessionId}/results`);
            if (!response.ok) return;

            const data = await response.json();
            const results = data.results || {};

            this.appendLog(`[Results] Solved in ${data.elapsed.toFixed(4)}s. Converged: ${data.converged}`);

            // Update Results Tab metrics
            this.resStatusIndicator.textContent = data.converged ? 'CONVERGED' : 'DID NOT CONVERGE';
            this.resStatusIndicator.style.color = data.converged ? '#10b981' : '#ef4444';
            this.resElapsed.textContent = `${data.elapsed.toFixed(4)} s`;

            if (results.voltage && results.voltage.real) {
                const reals = results.voltage.real;
                const imags = results.voltage.imag || [];
                let maxV = 0, minV = Infinity;

                for (let i = 0; i < reals.length; i++) {
                    const vm = Math.sqrt(reals[i] * reals[i] + (imags[i] || 0) * (imags[i] || 0));
                    if (vm > maxV) maxV = vm;
                    if (vm < minV) minV = vm;
                }
                this.resMaxV.textContent = `${maxV.toFixed(4)} p.u.`;
                this.resMinV.textContent = `${minV.toFixed(4)} p.u.`;
            }

            if (results.loading) {
                let loadVals = [];
                if (Array.isArray(results.loading.real)) {
                    const imags = results.loading.imag || [];
                    for (let i = 0; i < results.loading.real.length; i++) {
                        const re = results.loading.real[i] || 0;
                        const im = imags[i] || 0;
                        loadVals.push(Math.sqrt(re * re + im * im));
                    }
                } else if (Array.isArray(results.loading)) {
                    loadVals = results.loading.map(v => Math.abs(v));
                }
                if (loadVals.length > 0) {
                    const rawMax = Math.max(...loadVals);
                    const pct = (rawMax > 0 && rawMax <= 2.5) ? (rawMax * 100) : rawMax;
                    this.resMaxLoading.textContent = `${pct.toFixed(2)} %`;
                }
            }

            // Forward to SLD canvas to trigger heatmap colors
            if (this.sldRenderer) {
                this.sldRenderer.setResults(results);
            }
            if (this.onResultsReceived) {
                this.onResultsReceived(data);
            }
        } catch (exc) {
            this.appendLog(`[Error] Failed to fetch simulation results: ${exc.message}`);
        }
    }

    setRunningState(running) {
        this.isRunning = running;
        this.runBtn.style.display = running ? 'none' : 'inline-flex';
        this.cancelBtn.style.display = running ? 'inline-flex' : 'none';
        this.typeSelect.disabled = running;

        if (running) {
            this.statusDotEl.className = 'status-dot dot-running';
            this.circuitBadgeEl.className = 'pill pill-running';
            this.circuitBadgeEl.textContent = 'Running';
        }
    }

    updateStatusBadge(status) {
        if (status === 'COMPLETED') {
            this.statusDotEl.className = 'status-dot dot-done';
            this.circuitBadgeEl.className = 'pill pill-completed';
            this.circuitBadgeEl.textContent = 'Completed';
            this.progressEl.value = 100;
            this.progressTextEl.textContent = '100%';
        } else if (status === 'FAILED') {
            this.statusDotEl.className = 'status-dot dot-error';
            this.circuitBadgeEl.className = 'pill pill-failed';
            this.circuitBadgeEl.textContent = 'Failed';
        } else if (status === 'CANCELLED') {
            this.statusDotEl.className = 'status-dot dot-idle';
            this.circuitBadgeEl.className = 'pill pill-idle';
            this.circuitBadgeEl.textContent = 'Cancelled';
        }
    }

    appendLog(line) {
        const timestamp = new Date().toLocaleTimeString();
        this.logConsoleEl.textContent += `[${timestamp}] ${line}\n`;
        this.logConsoleEl.scrollTop = this.logConsoleEl.scrollHeight;
    }
}

/**
 * VeraGrid Web - Application Main Coordinator
 * Zero Frameworks / Pure Vanilla JavaScript ES Module
 */

import { SldCanvasRenderer } from './sld_canvas.js';
import { EquipmentTableController } from './equipment_table.js';
import { SimulationPanelController } from './simulation_panel.js';
import { GisMapController } from './gis_map.js';
import { ClusterPanelController } from './cluster_panel.js';
import { AuthController } from './auth_controller.js';

class VeraGridApp {
    constructor() {
        this.sessionId = null;
        this.circuitSummary = null;

        this.initDomReferences();
        this.initControllers();
        this.initEventListeners();
        this.checkExistingSessions();
    }

    initDomReferences() {
        // Top Header
        this.circuitNameEl = document.getElementById('circuit-name');
        this.circuitBadgeEl = document.getElementById('circuit-badge');
        this.btnNew = document.getElementById('btn-new');
        this.btnOpen = document.getElementById('btn-open');
        this.btnExport = document.getElementById('btn-export');
        this.fileInput = document.getElementById('file-input');

        // Simulation
        this.simTypeSelect = document.getElementById('sim-type-select');
        this.btnRunSim = document.getElementById('btn-run-sim');
        this.btnCancelSim = document.getElementById('btn-cancel-sim');

        // Navigation & Views
        this.navTabs = document.querySelectorAll('.nav-tab');
        this.viewPanels = document.querySelectorAll('.view-panel');
        this.subTabs = document.querySelectorAll('.sub-tab');

        // Canvas & Toolbar
        this.canvasEl = document.getElementById('sld-canvas');
        this.tooltipEl = document.getElementById('sld-tooltip');
        this.btnZoomIn = document.getElementById('btn-zoom-in');
        this.btnZoomOut = document.getElementById('btn-zoom-out');
        this.btnZoomFit = document.getElementById('btn-zoom-fit');
        this.chkLabels = document.getElementById('chk-show-labels');
        this.chkHeatmap = document.getElementById('chk-show-heatmap');

        // Equipment Table
        this.tableHeadEl = document.getElementById('device-table-head');
        this.tableBodyEl = document.getElementById('device-table-body');
        this.tableSearchInput = document.getElementById('table-search');

        // Results View
        this.resStatusIndicator = document.getElementById('res-status-indicator');
        this.resElapsed = document.getElementById('res-elapsed');
        this.resMaxV = document.getElementById('res-max-v');
        this.resMinV = document.getElementById('res-min-v');
        this.resMaxLoading = document.getElementById('res-max-loading');
        this.logConsoleEl = document.getElementById('log-console');

        // Status Bar
        this.statusIndicatorEl = document.getElementById('status-indicator');
        this.statusTextEl = document.getElementById('status-text');
        this.simProgressEl = document.getElementById('sim-progress');
        this.simProgressTextEl = document.getElementById('sim-progress-text');
        this.statBuses = document.getElementById('stat-buses');
        this.statBranches = document.getElementById('stat-branches');
        this.statGens = document.getElementById('stat-gens');
    }

    initControllers() {
        // Initialize SLD Canvas Renderer
        this.sld = new SldCanvasRenderer(this.canvasEl, this.tooltipEl);

        // Initialize GIS Map Controller (MapLibre / Mapbox)
        this.gisMap = new GisMapController('gis-map', {
            onLoadDemoRequested: (demoName) => this.loadDemoCircuit(demoName),
        });

        // Initialize Table Controller
        this.tableCtrl = new EquipmentTableController(
            this.tableHeadEl,
            this.tableBodyEl,
            this.tableSearchInput,
        );

        // Initialize Simulation Controller
        this.simCtrl = new SimulationPanelController(
            {
                runBtn: this.btnRunSim,
                cancelBtn: this.btnCancelSim,
                typeSelect: this.simTypeSelect,
                progressEl: this.simProgressEl,
                progressTextEl: this.simProgressTextEl,
                statusTextEl: this.statusTextEl,
                statusDotEl: this.statusIndicatorEl,
                circuitBadgeEl: this.circuitBadgeEl,
                logConsoleEl: this.logConsoleEl,
                resStatusIndicator: this.resStatusIndicator,
                resElapsed: this.resElapsed,
                resMaxV: this.resMaxV,
                resMinV: this.resMinV,
                resMaxLoading: this.resMaxLoading,
            },
            this.sld,
            (results) => this.onResultsReceived(results),
        );

        // Initialize Cluster Management Panel Controller
        this.clusterCtrl = new ClusterPanelController();

        // Initialize Authentication & Organization Controller
        this.authCtrl = new AuthController();
    }

    initEventListeners() {
        // Navigation View Tabs
        this.navTabs.forEach((tab) => {
            tab.addEventListener('click', () => {
                const targetView = tab.getAttribute('data-view');
                this.switchView(targetView);
            });
        });

        // Equipment Sub-tabs
        this.subTabs.forEach((tab) => {
            tab.addEventListener('click', () => {
                this.subTabs.forEach((t) => t.classList.remove('active'));
                tab.classList.add('active');
                const devType = tab.getAttribute('data-device');
                this.tableCtrl.loadTable(devType);
            });
        });

        // Canvas Toolbar
        this.btnZoomIn.addEventListener('click', () => {
            this.sld.scale = Math.min(this.sld.scale * 1.25, 10.0);
            this.sld.render();
        });
        this.btnZoomOut.addEventListener('click', () => {
            this.sld.scale = Math.max(this.sld.scale * 0.8, 0.05);
            this.sld.render();
        });
        this.btnZoomFit.addEventListener('click', () => this.sld.fitToView());
        this.chkLabels.addEventListener('change', (e) => {
            this.sld.showLabels = e.target.checked;
            this.sld.render();
        });
        this.chkHeatmap.addEventListener('change', (e) => {
            this.sld.showHeatmap = e.target.checked;
            this.sld.render();
        });

        // File Actions
        this.btnNew.addEventListener('click', () => this.createBlankCircuit());
        this.btnOpen.addEventListener('click', () => this.fileInput.click());
        this.fileInput.addEventListener('change', (e) => this.handleFileUpload(e));
        this.btnExport.addEventListener('click', () => this.exportCurrentCircuit());
    }

    switchView(viewName) {
        this.navTabs.forEach((t) => {
            if (t.getAttribute('data-view') === viewName) {
                t.classList.add('active');
            } else {
                t.classList.remove('active');
            }
        });

        this.viewPanels.forEach((panel) => {
            if (panel.id === `view-${viewName}`) {
                panel.classList.add('active');
            } else {
                panel.classList.remove('active');
            }
        });

        if (viewName === 'schematic') {
            requestAnimationFrame(() => this.sld.resize());
        } else if (viewName === 'map') {
            requestAnimationFrame(() => {
                this.gisMap.resize();
                this.fetchAndRenderGisMap();
            });
        }
    }

    async checkExistingSessions() {
        try {
            const response = await fetch('/api/circuits');
            if (response.ok) {
                const list = await response.json();
                if (list.length > 0) {
                    const latest = list[list.length - 1];
                    this.loadSession(latest.session_id);
                } else {
                    // Load default Honduras geo demonstration session
                    this.loadDemoCircuit("honduras");
                }
            }
        } catch (e) {
            console.error("Failed to check sessions:", e);
        }
    }

    async createBlankCircuit(name = "New Grid") {
        try {
            const response = await fetch('/api/circuits/new', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name }),
            });
            if (response.ok) {
                const data = await response.json();
                this.loadSession(data.session_id);
            }
        } catch (e) {
            alert(`Failed to create grid: ${e.message}`);
        }
    }

    async handleFileUpload(event) {
        const file = event.target.files[0];
        if (!file) return;

        const formData = new FormData();
        formData.append('file', file);

        this.statusTextEl.textContent = `Uploading ${file.name}...`;

        try {
            const response = await fetch('/api/circuits/upload', {
                method: 'POST',
                body: formData,
            });

            if (!response.ok) {
                const err = await response.json();
                alert(`Upload failed: ${err.detail || response.statusText}`);
                return;
            }

            const data = await response.json();
            this.loadSession(data.session_id);
        } catch (e) {
            alert(`Error uploading file: ${e.message}`);
        } finally {
            this.fileInput.value = '';
        }
    }

    async loadSession(sessionId) {
        this.sessionId = sessionId;

        // Fetch summary
        const summaryRes = await fetch(`/api/circuits/${sessionId}/summary`);
        if (!summaryRes.ok) return;

        this.circuitSummary = await summaryRes.json();
        this.updateHeaderAndStats(this.circuitSummary);

        // Fetch schematic diagram data
        const diagramRes = await fetch(`/api/circuits/${sessionId}/diagrams/schematic`);
        if (diagramRes.ok) {
            const diagramData = await diagramRes.json();
            this.sld.setData(diagramData);
        }

        // Configure sub-controllers
        this.tableCtrl.setSessionId(sessionId);
        this.simCtrl.setSessionId(sessionId);
        this.btnExport.disabled = false;
        if (this.gisMap) {
            this.gisMap.clearResults();
        }

        this.fetchAndRenderGisMap();
    }

    updateHeaderAndStats(summary) {
        this.circuitNameEl.textContent = summary.name || summary.file_name || "Active Grid";
        this.statBuses.textContent = `Buses: ${summary.buses_count}`;
        this.statBranches.textContent = `Branches: ${summary.branches_count}`;
        this.statGens.textContent = `Generators: ${summary.generators_count}`;
    }

    async fetchAndRenderGisMap() {
        if (!this.sessionId) return;

        try {
            const res = await fetch(`/api/circuits/${this.sessionId}/diagrams/map`);
            if (!res.ok) return;
            const geojson = await res.json();
            this.gisMap.setData(geojson);
        } catch (e) {
            console.error("Failed to load GIS map data:", e);
        }
    }

    async loadDemoCircuit(demoName = "honduras") {
        try {
            this.statusTextEl.textContent = `Loading demo grid (${demoName})...`;
            const res = await fetch(`/api/circuits/demo/${demoName}`, {
                method: 'POST'
            });

            if (!res.ok) {
                const err = await res.json();
                alert(`Failed to load demo: ${err.detail || res.statusText}`);
                return;
            }

            const data = await res.json();
            await this.loadSession(data.session_id);
            this.switchView('map');
            this.statusTextEl.textContent = `Loaded demo grid: ${data.name || data.file_name}`;
        } catch (e) {
            alert(`Error loading demo circuit: ${e.message}`);
        }
    }

    onResultsReceived(data) {
        this.statusTextEl.textContent = `Solved in ${data.elapsed.toFixed(4)}s.`;
        if (this.gisMap && data.results) {
            this.gisMap.setResults(data.results);
        }
    }

    exportCurrentCircuit() {
        if (!this.sessionId) return;
        window.location.href = `/api/circuits/${this.sessionId}/export`;
    }
}

// Bootstrap on DOM loaded
window.addEventListener('DOMContentLoaded', () => {
    window.__app = new VeraGridApp();
});

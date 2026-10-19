/**
 * VeraGrid Web - Application Main Coordinator
 * Zero Frameworks / Pure Vanilla JavaScript ES Module
 */

import { SchematicEditor } from './sld_canvas.js';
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
        this.subTabs = document.querySelectorAll('[data-device]');

        // Canvas & Toolbar
        this.canvasEl = document.getElementById('sld-canvas');
        this.tooltipEl = document.getElementById('sld-tooltip');
        this.btnZoomIn = document.getElementById('btn-zoom-in');
        this.btnZoomOut = document.getElementById('btn-zoom-out');
        this.btnZoomFit = document.getElementById('btn-zoom-fit');
        this.chkLabels = document.getElementById('chk-show-labels');
        this.chkHeatmap = document.getElementById('chk-show-heatmap');

        // Equipment Table
        this.tableElement = document.getElementById('device-table');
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
        this.sld = new SchematicEditor(this.canvasEl, this.tooltipEl);
        this.sld.onNodeMoved = node => this.savePosition(node.idtag, node.x, node.y, false);
        this.sld.onDeviceSelected = (deviceType, idtag) => this.showDevice(deviceType, idtag);
        this.sld.onCreateDevice = payload => this.createSchematicDevice(payload);
        this.sld.onRouteChanged = (idtag, vertices) => this.savePosition(idtag, 0, 0, false, vertices);

        // Initialize GIS Map Controller (MapLibre / Mapbox)
        this.gisMap = new GisMapController('gis-map', {
            onBusMoved: (idtag, longitude, latitude) => this.savePosition(idtag, longitude, latitude, true),
            onDeviceSelected: (deviceType, idtag) => this.showDevice(deviceType, idtag),
            onLoadDemoRequested: (demoName) => this.loadDemoCircuit(demoName),
        });

        // Initialize Table Controller
        this.tableCtrl = new EquipmentTableController(
            this.tableElement,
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

        this.tableElement.addEventListener('circuit-edited', event => {
            if (event.detail.sessionId === this.sessionId) this.refreshEditedCircuit();
        });

        // Canvas Toolbar
        this.btnZoomIn.addEventListener('click', () => {
            this.sld.zoom(1.25);
        });
        this.btnZoomOut.addEventListener('click', () => {
            this.sld.zoom(0.8);
        });
        this.btnZoomFit.addEventListener('click', () => this.sld.fitToView());
        document.getElementById('schematic-export-svg').addEventListener('click', () => this.sld.exportSvg());
        this.chkLabels.addEventListener('change', (e) => {
            this.sld.showLabels = e.target.checked;
            this.sld.render();
        });
        this.chkHeatmap.addEventListener('change', (e) => {
            this.sld.showHeatmap = e.target.checked;
            this.sld.render();
        });
        document.getElementById('schematic-select').addEventListener('change', event => {
            this.diagramId = event.target.value;
            this.sld.setTool('select');
            this.loadSchematic(true).catch(error => { this.statusTextEl.textContent = error.message; });
        });
        document.getElementById('schematic-new').addEventListener('click', () => this.createSchematic(false));
        document.getElementById('schematic-from-grid').addEventListener('click', () => this.createSchematic(true));
        document.querySelectorAll('[data-schematic-tool]').forEach(button => {
            button.addEventListener('click', () => this.sld.setTool(button.dataset.schematicTool));
        });
        this.canvasEl.addEventListener('schematic-tool', event => {
            document.querySelectorAll('[data-schematic-tool]').forEach(button => {
                button.setAttribute('aria-pressed', String(button.dataset.schematicTool === event.detail));
            });
            document.getElementById('schematic-hint').textContent = event.detail === 'select'
                ? 'Drag to pan · Scroll to zoom · Double-click equipment to edit'
                : 'Click the sheet to place a bus, or select buses to connect equipment. Esc to cancel.';
        });
        this.canvasEl.addEventListener('schematic-hint', event => {
            document.getElementById('schematic-hint').textContent = event.detail;
        });

        document.getElementById('btn-server-models').addEventListener('click', () => this.openServerModels());
        document.getElementById('btn-load-server-model').addEventListener('click', () => this.loadServerModel());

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
        } else if (viewName === 'tables') {
            requestAnimationFrame(() => this.tableCtrl.table.redraw(true));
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
        this.diagramId = null;
        await this.loadSchematics();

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

    async fetchAndRenderGisMap(fit = true) {
        if (!this.sessionId) return;

        const sessionId = this.sessionId;
        try {
            const res = await fetch(`/api/circuits/${sessionId}/diagrams/map`);
            if (!res.ok) return;
            const geojson = await res.json();
            if (sessionId !== this.sessionId) return;
            this.gisMap.setData(geojson, fit);
            this.mapRevision = geojson.revision;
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

    async openServerModels() {
        const dialog = document.getElementById('server-model-dialog');
        const select = document.getElementById('server-model-select');
        const status = document.getElementById('server-model-status');
        select.replaceChildren();
        dialog.showModal();
        status.textContent = 'Loading stored models…';
        try {
            const response = await fetch('/api/db/files');
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Cannot list stored models');
            for (const file of payload) {
                for (const model of file.models) {
                    const option = document.createElement('option');
                    option.value = file.idtag;
                    option.dataset.modelId = model.idtag;
                    option.textContent = `${file.name} / ${model.name}`;
                    select.append(option);
                }
            }
            if (select.options.length) select.selectedIndex = 0;
            status.textContent = select.options.length ? 'Choose a model to edit.' : 'No stored models found.';
        } catch (error) {
            status.textContent = error.message;
        }
    }

    async loadServerModel() {
        const option = document.getElementById('server-model-select').selectedOptions[0];
        if (!option) return;
        const status = document.getElementById('server-model-status');
        status.textContent = 'Opening model on server…';
        try {
            const response = await fetch(`/api/circuits/database/${encodeURIComponent(option.value)}?model_idtag=${encodeURIComponent(option.dataset.modelId)}`, {method: 'POST'});
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Cannot open model');
            document.getElementById('server-model-dialog').close();
            await this.loadSession(payload.session_id);
        } catch (error) {
            status.textContent = error.message;
        }
    }

    async showDevice(deviceType, idtag) {
        this.switchView('tables');
        await this.tableCtrl.showDevice(deviceType, idtag);
    }

    async loadSchematics() {
        const sessionId = this.sessionId;
        const response = await fetch(`/api/circuits/${sessionId}/schematics`);
        if (!response.ok || sessionId !== this.sessionId) return;
        const data = await response.json();
        if (sessionId !== this.sessionId) return;
        this.schematicRevision = data.revision;
        const select = document.getElementById('schematic-select');
        select.replaceChildren(...data.diagrams.map(diagram => new Option(diagram.name, diagram.idtag)));
        if (!data.diagrams.length) {
            await this.createSchematic(true);
        } else {
            this.diagramId = data.diagrams.some(diagram => diagram.idtag === this.diagramId)
                ? this.diagramId : data.diagrams[0].idtag;
            select.value = this.diagramId;
            await this.loadSchematic(true);
        }
    }

    async loadSchematic(fit = false) {
        const sessionId = this.sessionId;
        const diagramId = this.diagramId;
        if (!diagramId) return;
        const response = await fetch(`/api/circuits/${sessionId}/diagrams/schematic?diagram_id=${encodeURIComponent(diagramId)}`);
        if (!response.ok) throw new Error('Cannot load schematic');
        const data = await response.json();
        if (sessionId === this.sessionId && diagramId === this.diagramId) {
            this.schematicRevision = data.revision;
            this.sld.setData(data, fit);
        }
    }

    async createSchematic(includeExisting) {
        if (!this.sessionId || this.schematicSaving) return;
        const sessionId = this.sessionId;
        this.schematicSaving = true;
        try {
            const response = await fetch(`/api/circuits/${sessionId}/schematics`, {method: 'POST',
                headers: {'Content-Type': 'application/json'}, body: JSON.stringify({revision: this.schematicRevision,
                    name: `Schematic ${document.getElementById('schematic-select').options.length + 1}`,
                    include_existing: includeExisting})});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'Cannot create schematic');
            if (sessionId !== this.sessionId) return;
            this.diagramId = data.created_id;
            await this.loadSchematics();
        } catch (error) {
            await this.loadSchematic();
            this.statusTextEl.textContent = error.message;
        } finally {
            this.schematicSaving = false;
        }
    }

    async createSchematicDevice(payload) {
        if (!this.sessionId || !this.diagramId || this.schematicSaving) return;
        const sessionId = this.sessionId;
        this.schematicSaving = true;
        try {
            const response = await fetch(`/api/circuits/${sessionId}/schematics/${this.diagramId}/devices`, {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({...payload, revision: this.schematicRevision})});
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || 'Cannot create equipment');
            if (sessionId !== this.sessionId) return;
            this.schematicRevision = data.revision;
            await this.refreshEditedCircuit();
            await this.tableCtrl.loadTable(this.tableCtrl.currentDeviceType);
        } catch (error) {
            await this.loadSchematic();
            this.statusTextEl.textContent = error.message;
        } finally {
            this.schematicSaving = false;
        }
    }

    async savePosition(idtag, x, y, geographic, vertices = null) {
        const sessionId = this.sessionId;
        try {
            const revision = geographic ? this.mapRevision : this.schematicRevision;
            const url = geographic ? `/api/circuits/${sessionId}/objects/BusDevice`
                : `/api/circuits/${sessionId}/diagrams/schematic/${idtag}`;
            const payload = geographic ? {revision, edits: [
                {idtag, property: 'longitude', value: x}, {idtag, property: 'latitude', value: y}
            ]} : {revision, x, y, diagram_id: this.diagramId, ...(vertices ? {vertices} : {})};
            const response = await fetch(url, {method: 'PATCH',
                headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || 'Position not saved');
            if (sessionId === this.sessionId) {
                this.schematicRevision = result.revision;
                if (geographic) await this.refreshEditedCircuit();
                await this.tableCtrl.loadTable(this.tableCtrl.currentDeviceType);
                this.statusTextEl.textContent = 'Position saved on server.';
            }
        } catch (error) {
            if (sessionId === this.sessionId) {
                await this.loadSchematic();
                this.statusTextEl.textContent = error.message;
            }
        }
    }

    async refreshEditedCircuit() {
        const sessionId = this.sessionId;
        this.sld.setResults(null);
        this.gisMap.currentResults = null;
        this.resStatusIndicator.textContent = 'Model edited — run again';
        this.resElapsed.textContent = '—';
        this.resMaxV.textContent = '—';
        this.resMinV.textContent = '—';
        this.resMaxLoading.textContent = '—';
        try {
            await this.loadSchematic();
            if (sessionId === this.sessionId) {
                await this.fetchAndRenderGisMap(false);
                const summaryResponse = await fetch(`/api/circuits/${sessionId}/summary`);
                if (summaryResponse.ok && sessionId === this.sessionId) {
                    this.circuitSummary = await summaryResponse.json();
                    this.updateHeaderAndStats(this.circuitSummary);
                }
                this.statusTextEl.textContent = 'Model updated on server. Previous results cleared.';
            }
        } catch (error) {
            this.statusTextEl.textContent = error.message;
        }
    }

    onResultsReceived(data) {
        this.statusTextEl.textContent = `Solved in ${data.elapsed.toFixed(4)}s.`;
        if (this.gisMap && data.results) {
            this.sld.setResults(data.results);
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

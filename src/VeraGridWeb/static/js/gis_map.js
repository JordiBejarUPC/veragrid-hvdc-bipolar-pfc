/**
 * VeraGrid Web - Interactive GIS Map Controller
 * Powered by MapLibre GL / Mapbox GL (Zero Build Step / Pure Vanilla JS ES Module)
 */

import { escapeHtml } from './html.js';

export class GisMapController {
    constructor(containerId, options = {}) {
        this.containerId = containerId;
        this.containerEl = document.getElementById(containerId);
        this.overlayEl = document.getElementById('map-overlay');
        this.legendEl = document.getElementById('map-legend');
        this.statusTitleEl = document.getElementById('gis-status-title');
        this.statusMsgEl = document.getElementById('gis-status-msg');
        this.basemapSelect = document.getElementById('basemap-select');
        this.btnFit = document.getElementById('btn-map-fit');
        this.coordInfoEl = document.getElementById('map-coord-info');

        this.onLoadDemoRequested = options.onLoadDemoRequested || null;
        this.onDeviceSelected = options.onDeviceSelected || null;
        this.onBusMoved = options.onBusMoved || null;
        this.onCircuitUpdated = options.onCircuitUpdated || null;

        this.map = null;
        this.mapReady = false;
        this.currentGeoJson = null;
        this.currentResults = null;
        this.popup = null;
        // Default to OpenFreeMap Dark: 100% free, zero API key required, zero watermark
        this.currentBasemap = 'openfreemap-dark';

        this.initMap();
        this.initControls();
    }

    getMapApi() {
        return window.maplibregl || window.mapboxgl || null;
    }

    getBasemapStyle(styleKey) {
        if (styleKey === 'openfreemap-dark') {
            // Free vector dark style (OpenFreeMap): no API key, no watermark
            return 'https://tiles.openfreemap.org/styles/dark';
        } else if (styleKey === 'openfreemap-bright') {
            // Free vector bright style (OpenFreeMap): no API key, no watermark
            return 'https://tiles.openfreemap.org/styles/bright';
        } else if (styleKey === 'osm') {
            // Standard OpenStreetMap raster tiles (free, no API key)
            return {
                version: 8,
                glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
                sources: {
                    'osm-tiles': {
                        type: 'raster',
                        tiles: [
                            'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
                        ],
                        tileSize: 256,
                        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                    }
                },
                layers: [
                    {
                        id: 'osm-layer',
                        type: 'raster',
                        source: 'osm-tiles',
                        minzoom: 0,
                        maxzoom: 19
                    }
                ]
            };
        } else {
            // Fallback default
            return 'https://tiles.openfreemap.org/styles/dark';
        }
    }

    initMap() {
        const mapApi = this.getMapApi();
        if (!mapApi) {
            console.warn("Neither MapLibre GL nor Mapbox GL is loaded. GIS map will be disabled.");
            if (this.statusTitleEl) this.statusTitleEl.textContent = "Map Library Not Available";
            if (this.statusMsgEl) this.statusMsgEl.textContent = "Could not initialize MapLibre GL / Mapbox GL.";
            if (this.overlayEl) this.overlayEl.style.display = 'flex';
            return;
        }

        try {
            this.map = new mapApi.Map({
                container: this.containerId,
                style: this.getBasemapStyle(this.currentBasemap),
                center: [-87.86, 15.04], // Initial default center
                zoom: 7,
                attributionControl: true
            });

            this.map.addControl(new mapApi.NavigationControl(), 'top-right');
            this.popup = new mapApi.Popup({ closeButton: true, closeOnClick: false });

            this.map.on('load', () => {
                this.mapReady = true;
                this.setupMapLayers();
                if (this.currentGeoJson) {
                    this.renderGeoJson(this.currentGeoJson);
                }
            });

            this.map.on('error', (e) => {
                console.error("GIS Map error:", e);
            });
        } catch (err) {
            console.error("Failed to construct Map instance:", err);
            if (this.statusTitleEl) this.statusTitleEl.textContent = "WebGL / Map Initialization Error";
            if (this.statusMsgEl) this.statusMsgEl.textContent = err.message || String(err);
            if (this.overlayEl) this.overlayEl.style.display = 'flex';
        }
    }

    setupMapLayers() {
        if (!this.map || !this.map.isStyleLoaded()) return;

        const emptyGeoJson = { type: 'FeatureCollection', features: [] };

        // 1. Grid network source (lines and bus circles - NO symbol fonts required, 100% resilient)
        if (!this.map.getSource('grid-network')) {
            this.map.addSource('grid-network', {
                type: 'geojson',
                data: emptyGeoJson
            });
        }

        // 2. Dedicated source for text labels so font loading cannot block geometry
        if (!this.map.getSource('grid-labels')) {
            this.map.addSource('grid-labels', {
                type: 'geojson',
                data: emptyGeoJson
            });
        }

        // Branch corridors (lines & transformers)
        if (!this.map.getLayer('grid-lines')) {
            this.map.addLayer({
                id: 'grid-lines',
                type: 'line',
                source: 'grid-network',
                filter: ['==', ['geometry-type'], 'LineString'],
                layout: {
                    'line-join': 'round',
                    'line-cap': 'round'
                },
                paint: {
                    'line-color': [
                        'case',
                        ['has', 'color'], ['get', 'color'],
                        ['==', ['get', 'type'], 'Transformer2W'], '#a78bfa',
                        '#3b82f6'
                    ],
                    'line-width': [
                        'case',
                        ['>', ['coalesce', ['get', 'loading_pct'], -1], 100], 4.5,
                        ['>', ['coalesce', ['get', 'loading_pct'], -1], 80], 4.0,
                        3.5
                    ],
                    'line-opacity': 0.88
                }
            });
        }

        // Substations / Buses points
        if (!this.map.getLayer('grid-buses')) {
            this.map.addLayer({
                id: 'grid-buses',
                type: 'circle',
                source: 'grid-network',
                filter: ['==', ['geometry-type'], 'Point'],
                paint: {
                    'circle-radius': [
                        'case',
                        ['has', 'color'], 8,
                        7
                    ],
                    'circle-color': [
                        'case',
                        ['has', 'color'], ['get', 'color'],
                        ['get', 'is_slack'], '#f59e0b',
                        '#10b981'
                    ],
                    'circle-stroke-width': 2,
                    'circle-stroke-color': '#ffffff'
                }
            });
        }

        // Substation text labels (isolated on grid-labels source so glyph loading never affects lines/buses)
        if (!this.map.getLayer('grid-bus-labels')) {
            this.map.addLayer({
                id: 'grid-bus-labels',
                type: 'symbol',
                source: 'grid-labels',
                filter: ['==', ['geometry-type'], 'Point'],
                layout: {
                    'text-field': ['get', 'name'],
                    'text-font': ['Noto Sans Regular'],
                    'text-size': 11,
                    'text-offset': [0, 1.4],
                    'text-anchor': 'top',
                    'text-allow-overlap': false
                },
                paint: {
                    'text-color': '#f3f4f6',
                    'text-halo-color': '#111827',
                    'text-halo-width': 1.5
                }
            });
        }

        // Hover & click handlers on buses
        if (!this.layerListenersAttached) {
            this.layerListenersAttached = true;
            this.map.on('dblclick', 'grid-buses', event => {
                event.preventDefault();
                if (this.onDeviceSelected && event.features.length) {
                    this.onDeviceSelected('BusDevice', event.features[0].properties.idtag);
                }
            });
            // Shift-drag edits a bus position without changing normal map navigation.
            this.map.on('mousedown', 'grid-buses', event => {
                if (!event.originalEvent.shiftKey || !this.onBusMoved || !event.features.length) return;
                event.preventDefault();
                const idtag = event.features[0].properties.idtag;
                this.map.dragPan.disable();
                document.addEventListener('mouseup', end => {
                    this.map.dragPan.enable();
                    const bounds = this.map.getCanvas().getBoundingClientRect();
                    const x = end.clientX - bounds.left;
                    const y = end.clientY - bounds.top;
                    if (x >= 0 && y >= 0 && x <= bounds.width && y <= bounds.height) {
                        const coordinate = this.map.unproject([x, y]);
                        this.onBusMoved(idtag, coordinate.lng, coordinate.lat);
                    }
                }, {once: true});
            });


            this.map.on('mouseenter', 'grid-buses', (e) => {
                this.map.getCanvas().style.cursor = 'pointer';
                this.showBusPopup(e);
            });

            this.map.on('mouseleave', 'grid-buses', () => {
                this.map.getCanvas().style.cursor = '';
                if (this.popup) this.popup.remove();
            });

            // Hover & click handlers on lines
            this.map.on('mouseenter', 'grid-lines', (e) => {
                this.map.getCanvas().style.cursor = 'pointer';
                this.showLinePopup(e);
            });

            this.map.on('mouseleave', 'grid-lines', () => {
                this.map.getCanvas().style.cursor = '';
                if (this.popup) this.popup.remove();
            });
        }
    }

    showBusPopup(e) {
        if (!e.features || e.features.length === 0) return;
        const feat = e.features[0];
        const props = feat.properties || {};
        const coords = feat.geometry.coordinates.slice();

        let resultsHtml = '';
        if (props.v_pu !== undefined && props.v_pu !== null) {
            const vPu = Number(props.v_pu);
            let statusColor = '#10b981';
            let statusLabel = 'Healthy';
            if (vPu < 0.90 || vPu > 1.10) {
                statusColor = '#ef4444';
                statusLabel = 'Violation';
            } else if (vPu < 0.95 || vPu > 1.05) {
                statusColor = '#f59e0b';
                statusLabel = 'Warning';
            }

            const kvStr = (props.v_kv !== undefined && props.v_kv !== null) ? ` (${Number(props.v_kv).toFixed(1)} kV)` : '';
            resultsHtml = `
                <hr style="margin: 6px 0; border: none; border-top: 1px solid #e5e7eb;">
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
                    <span>Voltage:</span>
                    <strong style="color: ${statusColor}; font-size: 13px;">${vPu.toFixed(4)} p.u.${kvStr}</strong>
                </div>
            `;
        }

        const html = `
            <div style="font-size: 12px; line-height: 1.45; color: #111827; min-width: 170px;">
                <strong style="font-size: 13px; color: #0f172a;">Substation: ${escapeHtml(props.name)}</strong><br>
                <span style="color: #64748b;">Nominal: <strong style="color: #334155;">${escapeHtml(props.vnom)} kV</strong></span><br>
                <span style="color: #64748b;">Type: <strong style="color: #334155;">${props.is_slack ? 'Slack Bus' : 'Standard Bus'}</strong></span><br>
                <span style="font-size: 10px; color: #94a3b8;">GPS: [${coords[1].toFixed(4)}, ${coords[0].toFixed(4)}]</span>
                ${resultsHtml}
            </div>
        `;

        this.popup.setLngLat(coords).setHTML(html).addTo(this.map);
    }

    showLinePopup(e) {
        if (!e.features || e.features.length === 0) return;
        const feat = e.features[0];
        const props = feat.properties || {};

        let resultsHtml = '';
        if (props.loading_pct !== undefined && props.loading_pct !== null) {
            const pct = Number(props.loading_pct);
            let statusLabel = 'Normal';
            let statusColor = '#10b981';
            if (pct > 100) {
                statusLabel = 'OVERLOAD';
                statusColor = '#ef4444';
            } else if (pct > 80) {
                statusLabel = 'Warning';
                statusColor = '#f59e0b';
            } else if (pct <= 30 && pct > 0) {
                statusColor = '#06b6d4';
            }

            let flowRow = '';
            if (props.flow_mva !== undefined && props.flow_mva !== null) {
                flowRow = `
                    <div style="display: flex; justify-content: space-between; gap: 8px;">
                        <span>Flow:</span>
                        <strong>${Number(props.flow_mva).toFixed(1)} MVA</strong>
                    </div>
                `;
            }

            resultsHtml = `
                <hr style="margin: 6px 0; border: none; border-top: 1px solid #e5e7eb;">
                <div style="display: flex; justify-content: space-between; align-items: center; gap: 8px;">
                    <span>Loading:</span>
                    <strong style="color: ${statusColor}; font-size: 13px;">${pct.toFixed(1)}% (${statusLabel})</strong>
                </div>
                ${flowRow}
            `;
        }

        const html = `
            <div style="font-size: 12px; line-height: 1.45; color: #111827; min-width: 170px;">
                <strong style="font-size: 13px; color: #0f172a;">${escapeHtml(props.type || 'Branch')}: ${escapeHtml(props.name)}</strong><br>
                <span style="color: #64748b;">From: <strong style="color: #334155;">${escapeHtml(props.from_bus)}</strong></span><br>
                <span style="color: #64748b;">To: <strong style="color: #334155;">${escapeHtml(props.to_bus)}</strong></span><br>
                <span style="color: #64748b;">Rating: <strong style="color: #334155;">${escapeHtml(props.rate)} MVA</strong></span>
                ${resultsHtml}
            </div>
        `;

        this.popup.setLngLat(e.lngLat).setHTML(html).addTo(this.map);
    }

    initControls() {
        if (this.basemapSelect) {
            this.basemapSelect.addEventListener('change', (e) => {
                this.setBasemap(e.target.value);
            });
        }

        if (this.btnFit) {
            this.btnFit.addEventListener('click', () => {
                this.fitNetworkToView();
            });
        }
    }

    setBasemap(styleKey) {
        this.currentBasemap = styleKey;
        if (!this.map) return;

        this.layerListenersAttached = false;
        this.map.setStyle(this.getBasemapStyle(styleKey));

        this.map.once('idle', () => {
            this.setupMapLayers();
            if (this.currentGeoJson) {
                this.renderGeoJson(this.currentGeoJson);
            }
        });
    }

    setResults(results) {
        this.currentResults = results;
        if (this.currentGeoJson) {
            this.enrichFeaturesWithResults(this.currentGeoJson, results);
            const netSrc = (this.map && this.mapReady) ? this.map.getSource('grid-network') : null;
            if (netSrc) {
                netSrc.setData(this.currentGeoJson);
            }
            const labSrc = (this.map && this.mapReady) ? this.map.getSource('grid-labels') : null;
            if (labSrc) {
                labSrc.setData(this.currentGeoJson);
            }
        }
    }

    clearResults() {
        this.currentResults = null;
        if (this.currentGeoJson && this.currentGeoJson.features) {
            for (const feat of this.currentGeoJson.features) {
                if (feat.properties) {
                    delete feat.properties.color;
                    delete feat.properties.loading_pct;
                    delete feat.properties.flow_mva;
                    delete feat.properties.v_pu;
                    delete feat.properties.v_kv;
                }
            }
            const netSrc = (this.map && this.mapReady) ? this.map.getSource('grid-network') : null;
            if (netSrc) {
                netSrc.setData(this.currentGeoJson);
            }
            const labSrc = (this.map && this.mapReady) ? this.map.getSource('grid-labels') : null;
            if (labSrc) {
                labSrc.setData(this.currentGeoJson);
            }
        }
    }

    enrichFeaturesWithResults(geoJson, results) {
        if (!geoJson || !geoJson.features || !results) return;

        const branchNames = results.branch_names || [];
        const busNames = results.bus_names || [];

        // Build lookup map for branches
        const branchResultsMap = new Map();
        for (let i = 0; i < branchNames.length; i++) {
            const bName = branchNames[i];
            let rawLoad = 0;
            if (results.loading) {
                if (Array.isArray(results.loading.real)) {
                    const re = results.loading.real[i] || 0;
                    const im = (results.loading.imag && results.loading.imag[i]) || 0;
                    rawLoad = Math.sqrt(re * re + im * im);
                } else if (Array.isArray(results.loading)) {
                    rawLoad = Math.abs(results.loading[i] || 0);
                }
            }

            // Ratio (0.745) vs Percentage (74.5%)
            const loadPct = (rawLoad > 0 && rawLoad <= 2.5) ? (rawLoad * 100) : rawLoad;

            let flowMva = null;
            if (results.Sf && Array.isArray(results.Sf.real)) {
                const re = results.Sf.real[i] || 0;
                const im = (results.Sf.imag && results.Sf.imag[i]) || 0;
                flowMva = Math.sqrt(re * re + im * im);
            }

            let color = '#10b981'; // Green / Normal (<= 80%)
            if (loadPct > 100) {
                color = '#ef4444'; // Red / Overload (> 100%)
            } else if (loadPct > 80) {
                color = '#f59e0b'; // Amber / Warning (80-100%)
            } else if (loadPct <= 30 && loadPct > 0) {
                color = '#06b6d4'; // Cyan / Light load (<= 30%)
            }

            branchResultsMap.set(bName, { loadPct, flowMva, color });
        }

        // Build lookup map for buses
        const busResultsMap = new Map();
        for (let i = 0; i < busNames.length; i++) {
            const busName = busNames[i];
            let vPu = null;
            if (results.voltage && Array.isArray(results.voltage.real)) {
                const re = results.voltage.real[i] || 0;
                const im = (results.voltage.imag && results.voltage.imag[i]) || 0;
                vPu = Math.sqrt(re * re + im * im);
            }

            let busColor = null;
            if (vPu !== null) {
                if (vPu < 0.90 || vPu > 1.10) {
                    busColor = '#ef4444'; // Red / Severe violation
                } else if (vPu < 0.95 || vPu > 1.05) {
                    busColor = '#f59e0b'; // Amber / Warning
                } else {
                    busColor = '#10b981'; // Green / Healthy
                }
            }

            busResultsMap.set(busName, { vPu, busColor });
        }

        // Apply results to feature properties
        for (const feat of geoJson.features) {
            const props = feat.properties || {};
            if (feat.geometry.type === 'LineString') {
                const bInfo = branchResultsMap.get(props.name);
                if (bInfo) {
                    props.loading_pct = bInfo.loadPct;
                    props.flow_mva = bInfo.flowMva;
                    props.color = bInfo.color;
                }
            } else if (feat.geometry.type === 'Point') {
                const busInfo = busResultsMap.get(props.name);
                if (busInfo && busInfo.vPu !== null) {
                    props.v_pu = busInfo.vPu;
                    props.v_kv = busInfo.vPu * (props.vnom || 0);
                    if (props.is_slack) {
                        props.color = '#f59e0b';
                    } else {
                        props.color = busInfo.busColor;
                    }
                }
            }
        }
    }

    setData(geoJson, fit = true) {
        this.fitAfterUpdate = fit;
        this.currentGeoJson = geoJson;
        if (this.mapReady) {
            this.renderGeoJson(geoJson);
        }
    }

    renderGeoJson(geoJson) {
        if (!this.map || !this.mapReady) return;

        // Ensure layers and sources are created
        if (!this.map.getSource('grid-network')) {
            this.setupMapLayers();
        }

        // Enrich with simulation results if available
        if (this.currentResults) {
            this.enrichFeaturesWithResults(geoJson, this.currentResults);
        }

        const features = (geoJson && geoJson.features) ? geoJson.features : [];
        const busFeaturesWithCoords = features.filter(
            f => f.geometry.type === 'Point' && f.properties && f.properties.has_coordinates
        );

        if (busFeaturesWithCoords.length === 0) {
            // No GPS coordinates in network
            if (this.overlayEl) this.overlayEl.style.display = 'flex';
            if (this.legendEl) this.legendEl.style.display = 'none';
            if (this.coordInfoEl) this.coordInfoEl.textContent = 'No GPS coordinates';

            const netSrc = this.map.getSource('grid-network');
            if (netSrc) netSrc.setData({ type: 'FeatureCollection', features: [] });
            const labSrc = this.map.getSource('grid-labels');
            if (labSrc) labSrc.setData({ type: 'FeatureCollection', features: [] });
            return;
        }

        // Coordinates exist!
        if (this.overlayEl) this.overlayEl.style.display = 'none';
        if (this.legendEl) this.legendEl.style.display = 'block';
        if (this.coordInfoEl) {
            this.coordInfoEl.textContent = `${busFeaturesWithCoords.length} geo substations`;
        }

        const netSrc = this.map.getSource('grid-network');
        if (netSrc) {
            netSrc.setData(geoJson);
        }
        const labSrc = this.map.getSource('grid-labels');
        if (labSrc) {
            labSrc.setData(geoJson);
        }

        if (this.fitAfterUpdate !== false) this.fitNetworkToView();
    }

    fitNetworkToView() {
        if (!this.map || !this.currentGeoJson) return;

        const mapApi = this.getMapApi();
        if (!mapApi) return;

        const container = this.map.getContainer();
        if (!container || container.offsetWidth === 0 || container.offsetHeight === 0) {
            return;
        }

        const features = this.currentGeoJson.features || [];
        const coordPoints = features.filter(
            f => f.geometry.type === 'Point' && f.properties && f.properties.has_coordinates
        );

        if (coordPoints.length === 0) return;

        const bounds = new mapApi.LngLatBounds();
        for (const pt of coordPoints) {
            bounds.extend(pt.geometry.coordinates);
        }

        this.map.fitBounds(bounds, {
            padding: 60,
            maxZoom: 14,
            duration: 800
        });
    }

    resize() {
        if (this.map) {
            this.map.resize();
        }
    }
}

/**
 * VeraGrid Web - Pure HTML5 Canvas 2D Single-Line Diagram (SLD) Renderer
 * Zero Frameworks / Plain ES Module
 */

export class SldCanvasRenderer {
    constructor(canvasElement, tooltipElement) {
        this.canvas = canvasElement;
        this.ctx = canvasElement.getContext('2d');
        this.tooltip = tooltipElement;

        // Viewport Transform
        this.scale = 1.0;
        this.panX = 0;
        this.panY = 0;

        // Interaction State
        this.isDragging = false;
        this.draggedNode = null;
        this.lastMouseX = 0;
        this.lastMouseY = 0;
        this.hoveredItem = null;
        this.selectedItem = null;

        // Display Options
        this.showLabels = true;
        this.showHeatmap = true;

        // Data Storage
        this.nodes = [];
        this.branches = [];
        this.injections = [];
        this.results = null;

        // Node lookup map
        this.nodeMap = new Map();

        this.initEventListeners();
        this.resize();
    }

    setData(diagramData) {
        this.nodes = diagramData.nodes || [];
        this.branches = diagramData.branches || [];
        this.injections = diagramData.injections || [];

        this.nodeMap.clear();
        for (const node of this.nodes) {
            this.nodeMap.set(node.idtag, node);
        }

        this.fitToView();
        this.render();
    }

    setResults(resultsPayload) {
        this.results = resultsPayload;
        this.render();
    }

    resize() {
        const rect = this.canvas.parentElement.getBoundingClientRect();
        this.canvas.width = rect.width * window.devicePixelRatio;
        this.canvas.height = rect.height * window.devicePixelRatio;
        this.ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
        this.logicalWidth = rect.width;
        this.logicalHeight = rect.height;
        this.render();
    }

    initEventListeners() {
        window.addEventListener('resize', () => this.resize());

        this.canvas.addEventListener('mousedown', (e) => this.onMouseDown(e));
        this.canvas.addEventListener('mousemove', (e) => this.onMouseMove(e));
        this.canvas.addEventListener('mouseup', () => this.onMouseUp());
        this.canvas.addEventListener('mouseleave', () => this.onMouseUp());
        this.canvas.addEventListener('wheel', (e) => this.onWheel(e), { passive: false });
    }

    screenToWorld(sx, sy) {
        return {
            x: (sx - this.panX) / this.scale,
            y: (sy - this.panY) / this.scale,
        };
    }

    worldToScreen(wx, wy) {
        return {
            x: wx * this.scale + this.panX,
            y: wy * this.scale + this.panY,
        };
    }

    onMouseDown(e) {
        this.lastMouseX = e.clientX;
        this.lastMouseY = e.clientY;

        const rect = this.canvas.getBoundingClientRect();
        const mouseWorld = this.screenToWorld(e.clientX - rect.left, e.clientY - rect.top);

        // Check if a node was clicked
        const clickedNode = this.findNodeAt(mouseWorld.x, mouseWorld.y);
        this.selectedItem = clickedNode;
        if (clickedNode) {
            this.draggedNode = clickedNode;
        } else {
            this.draggedNode = null;
        }

        this.isDragging = true;
        this.render();
    }

    onMouseMove(e) {
        const rect = this.canvas.getBoundingClientRect();
        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;

        if (this.isDragging) {
            const dx = e.clientX - this.lastMouseX;
            const dy = e.clientY - this.lastMouseY;

            if (this.draggedNode) {
                this.draggedNode.x += dx / this.scale;
                this.draggedNode.y += dy / this.scale;
            } else {
                this.panX += dx;
                this.panY += dy;
            }

            this.lastMouseX = e.clientX;
            this.lastMouseY = e.clientY;
            this.render();
        } else {
            // Check for hovered node
            const mouseWorld = this.screenToWorld(mouseX, mouseY);
            const foundNode = this.findNodeAt(mouseWorld.x, mouseWorld.y);

            if (foundNode !== this.hoveredItem) {
                this.hoveredItem = foundNode;
                this.updateTooltip(e.clientX, e.clientY);
                this.render();
            }
        }
    }

    onMouseUp() {
        this.isDragging = false;
        this.draggedNode = null;
    }

    onWheel(e) {
        e.preventDefault();
        const rect = this.canvas.getBoundingClientRect();
        const mouseX = e.clientX - rect.left;
        const mouseY = e.clientY - rect.top;

        const zoomFactor = e.deltaY < 0 ? 1.15 : 0.85;
        const newScale = Math.min(Math.max(this.scale * zoomFactor, 0.05), 10.0);

        // Zoom relative to mouse cursor
        this.panX = mouseX - (mouseX - this.panX) * (newScale / this.scale);
        this.panY = mouseY - (mouseY - this.panY) * (newScale / this.scale);
        this.scale = newScale;

        this.render();
    }

    findNodeAt(wx, wy) {
        for (let i = this.nodes.length - 1; i >= 0; i--) {
            const node = this.nodes[i];
            const halfW = node.width / 2;
            const halfH = node.height / 2;
            if (
                wx >= node.x - halfW &&
                wx <= node.x + halfW &&
                wy >= node.y - halfH &&
                wy <= node.y + halfH
            ) {
                return node;
            }
        }
        return null;
    }

    updateTooltip(clientX, clientY) {
        if (!this.hoveredItem) {
            this.tooltip.classList.add('hidden');
            return;
        }

        const node = this.hoveredItem;
        let voltageInfo = '';

        if (this.results && this.results.voltage) {
            // Find bus index
            const busNames = this.results.bus_names || [];
            const idx = busNames.indexOf(node.name);
            if (idx !== -1 && this.results.voltage.real) {
                const re = this.results.voltage.real[idx];
                const im = this.results.voltage.imag ? this.results.voltage.imag[idx] : 0;
                const vm = Math.sqrt(re * re + im * im).toFixed(4);
                voltageInfo = `<div>Voltage: <strong>${vm} p.u.</strong></div>`;
            }
        }

        this.tooltip.innerHTML = `
            <strong>Bus: ${node.name}</strong>
            <div>Nominal: ${node.vnom} kV</div>
            <div>Type: ${node.is_slack ? 'Slack' : node.is_dc ? 'DC' : 'PQ/PV'}</div>
            ${voltageInfo}
        `;
        this.tooltip.style.left = `${clientX + 15}px`;
        this.tooltip.style.top = `${clientY + 15}px`;
        this.tooltip.classList.remove('hidden');
    }

    fitToView() {
        if (this.nodes.length === 0) {
            this.panX = this.logicalWidth / 2;
            this.panY = this.logicalHeight / 2;
            this.scale = 1.0;
            return;
        }

        let minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
        for (const n of this.nodes) {
            minX = Math.min(minX, n.x - n.width / 2);
            maxX = Math.max(maxX, n.x + n.width / 2);
            minY = Math.min(minY, n.y - n.height / 2);
            maxY = Math.max(maxY, n.y + n.height / 2);
        }

        const padding = 80;
        const width = (maxX - minX) || 500;
        const height = (maxY - minY) || 500;

        const scaleX = (this.logicalWidth - padding * 2) / width;
        const scaleY = (this.logicalHeight - padding * 2) / height;
        this.scale = Math.min(Math.max(Math.min(scaleX, scaleY), 0.1), 3.0);

        const centerX = (minX + maxX) / 2;
        const centerY = (minY + maxY) / 2;
        this.panX = this.logicalWidth / 2 - centerX * this.scale;
        this.panY = this.logicalHeight / 2 - centerY * this.scale;
    }

    render() {
        const ctx = this.ctx;
        ctx.save();
        ctx.clearRect(0, 0, this.logicalWidth, this.logicalHeight);

        // Draw grid dots
        this.renderGrid(ctx);

        // Apply viewport translation & scale
        ctx.translate(this.panX, this.panY);
        ctx.scale(this.scale, this.scale);

        // 1. Draw Branches (Transmission Lines & Transformers)
        this.renderBranches(ctx);

        // 2. Draw Injections (Generators, Loads)
        this.renderInjections(ctx);

        // 3. Draw Buses
        this.renderBuses(ctx);

        ctx.restore();
    }

    renderGrid(ctx) {
        const gridSize = 40 * this.scale;
        const startX = this.panX % gridSize;
        const startY = this.panY % gridSize;

        ctx.fillStyle = '#222731';
        for (let x = startX; x < this.logicalWidth; x += gridSize) {
            for (let y = startY; y < this.logicalHeight; y += gridSize) {
                ctx.beginPath();
                ctx.arc(x, y, 1, 0, Math.PI * 2);
                ctx.fill();
            }
        }
    }

    renderBranches(ctx) {
        ctx.lineWidth = 2.5;

        for (const branch of this.branches) {
            const fromNode = this.nodeMap.get(branch.from_bus);
            const toNode = this.nodeMap.get(branch.to_bus);
            if (!fromNode || !toNode) continue;

            let strokeColor = branch.type === 'Transformer2W' ? '#a78bfa' : '#60a5fa';

            // Loading heatmap overlay if available
            if (this.showHeatmap && this.results && this.results.loading) {
                const branchNames = this.results.branch_names || [];
                const bIdx = branchNames.indexOf(branch.name);
                if (bIdx !== -1) {
                    let rawLoad = 0;
                    if (Array.isArray(this.results.loading.real)) {
                        const re = this.results.loading.real[bIdx] || 0;
                        const im = (this.results.loading.imag && this.results.loading.imag[bIdx]) || 0;
                        rawLoad = Math.sqrt(re * re + im * im);
                    } else if (Array.isArray(this.results.loading)) {
                        rawLoad = Math.abs(this.results.loading[bIdx] || 0);
                    }
                    const loadPct = (rawLoad > 0 && rawLoad <= 2.5) ? (rawLoad * 100) : rawLoad;
                    if (loadPct > 100) strokeColor = '#ef4444';      // Overload (Red)
                    else if (loadPct > 80) strokeColor = '#f59e0b'; // Warning (Amber)
                    else strokeColor = '#10b981';                  // Normal (Green)
                }
            }

            ctx.strokeStyle = strokeColor;
            ctx.beginPath();
            ctx.moveTo(fromNode.x, fromNode.y);

            if (branch.type === 'Transformer2W') {
                // Draw 2-winding transformer circles at midpoint
                const midX = (fromNode.x + toNode.x) / 2;
                const midY = (fromNode.y + toNode.y) / 2;
                ctx.lineTo(fromNode.x, fromNode.y);
                ctx.lineTo(toNode.x, toNode.y);
                ctx.stroke();

                ctx.save();
                ctx.fillStyle = '#1e1e24';
                ctx.strokeStyle = '#c084fc';
                ctx.lineWidth = 2;
                const r = 8;
                ctx.beginPath();
                ctx.arc(midX - 4, midY, r, 0, Math.PI * 2);
                ctx.fill();
                ctx.stroke();

                ctx.beginPath();
                ctx.arc(midX + 4, midY, r, 0, Math.PI * 2);
                ctx.fill();
                ctx.stroke();
                ctx.restore();
            } else {
                ctx.lineTo(toNode.x, toNode.y);
                ctx.stroke();
            }
        }
    }

    renderBuses(ctx) {
        for (const node of this.nodes) {
            const isHovered = this.hoveredItem === node;
            const isSelected = this.selectedItem === node;

            const halfW = node.width / 2;
            const halfH = node.height / 2;
            const x = node.x - halfW;
            const y = node.y - halfH;

            // Fill color
            let busFill = '#2563eb';
            if (node.is_slack) busFill = '#d97706'; // Slack bus in gold/amber
            if (node.is_dc) busFill = '#059669';    // DC bus in emerald

            // Voltage deviation heatmap color
            if (this.showHeatmap && this.results && this.results.voltage) {
                const busNames = this.results.bus_names || [];
                const idx = busNames.indexOf(node.name);
                if (idx !== -1 && this.results.voltage.real) {
                    const re = this.results.voltage.real[idx];
                    const im = this.results.voltage.imag ? this.results.voltage.imag[idx] : 0;
                    const vm = Math.sqrt(re * re + im * im);
                    if (vm < 0.90 || vm > 1.10) busFill = '#dc2626';     // Severe violation (Red)
                    else if (vm < 0.95 || vm > 1.05) busFill = '#ea580c';// Minor violation (Orange)
                    else busFill = '#16a34a';                           // Healthy voltage (Green)
                }
            }

            ctx.fillStyle = busFill;
            ctx.beginPath();
            ctx.roundRect(x, y, node.width, node.height, 4);
            ctx.fill();

            // Border
            ctx.strokeStyle = isSelected ? '#fbbf24' : isHovered ? '#ffffff' : '#1e3a8a';
            ctx.lineWidth = isSelected ? 3 : 1.5;
            ctx.stroke();

            // Labels
            if (this.showLabels) {
                ctx.fillStyle = '#ffffff';
                ctx.font = 'bold 11px sans-serif';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(node.name, node.x, node.y);

                ctx.fillStyle = '#94a3b8';
                ctx.font = '9px sans-serif';
                ctx.fillText(`${node.vnom} kV`, node.x, node.y + halfH + 12);
            }
        }
    }

    renderInjections(ctx) {
        for (const inj of this.injections) {
            const bus = this.nodeMap.get(inj.bus);
            if (!bus) continue;

            const injX = bus.x;
            const injY = bus.y - 35;

            ctx.beginPath();
            ctx.strokeStyle = '#64748b';
            ctx.lineWidth = 1.5;
            ctx.moveTo(bus.x, bus.y - bus.height / 2);
            ctx.lineTo(injX, injY);
            ctx.stroke();

            if (inj.type === 'Generator') {
                // Generator symbol: circle with sine wave
                ctx.fillStyle = '#10b981';
                ctx.beginPath();
                ctx.arc(injX, injY, 10, 0, Math.PI * 2);
                ctx.fill();

                ctx.fillStyle = '#ffffff';
                ctx.font = 'bold 10px sans-serif';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText('G', injX, injY);
            } else if (inj.type === 'Load') {
                // Load symbol: downward arrow / triangle
                ctx.fillStyle = '#f97316';
                ctx.beginPath();
                ctx.moveTo(injX, injY + 8);
                ctx.lineTo(injX - 8, injY - 6);
                ctx.lineTo(injX + 8, injY - 6);
                ctx.closePath();
                ctx.fill();
            } else if (inj.type === 'Battery') {
                // Battery symbol: rounded rect with 'B'
                ctx.fillStyle = '#06b6d4';
                ctx.beginPath();
                ctx.roundRect(injX - 9, injY - 9, 18, 18, 3);
                ctx.fill();

                ctx.fillStyle = '#ffffff';
                ctx.font = 'bold 10px sans-serif';
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText('B', injX, injY);
            }
        }
    }
}

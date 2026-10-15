/** JointJS SVG schematic editing; electrical identity always comes from VeraGridServer. */
import joint from '../vendor/joint/joint-core.mjs';

export class SchematicEditor {
    constructor(element, tooltip) {
        this.element = element;
        this.tooltip = tooltip;
        this.scale = 1;
        this.panX = 0;
        this.panY = 0;
        this.showLabels = true;
        this.showHeatmap = true;
        this.results = null;
        this.nodes = [];
        this.branches = [];
        this.injections = [];
        this.onNodeMoved = null;
        this.onDeviceSelected = null;
        this.onCreateDevice = null;
        this.onRouteChanged = null;
        this.selected = null;
        this.tool = 'select';
        this.firstBus = null;
        this.graph = new joint.dia.Graph({}, {cellNamespace: joint.shapes});
        this.paper = new joint.dia.Paper({
            el: element, model: this.graph, cellViewNamespace: joint.shapes,
            width: '100%', height: '100%', gridSize: 10, drawGrid: {name: 'dot', args: {color: '#334155'}},
            background: {color: '#111923'}, async: true, autoFreeze: true,
            sorting: joint.dia.Paper.sorting.APPROX,
            cellVisibility: (cell, mounted, paper) => cell.getBBox().inflate(150).intersect(paper.getArea()) !== null,
            interactive: view => this.tool === 'select' && view.model.get('deviceType')
                ? {elementMove: true, arrowheadMove: false, labelMove: false, linkMove: false} : false,
            // The model's bus references are edited on the server, never by a dangling SVG wire.
            linkPinning: false, defaultConnectionPoint: {name: 'anchor'},
            validateMagnet: () => false,
        });
        this.initEvents();
        this.observer = new ResizeObserver(() => this.resize());
        this.observer.observe(element);
    }

    initEvents() {
        this.paper.on('blank:pointerdown', (event, x, y) => {
            this.select(null);
            if (this.tool === 'BusDevice') this.onCreateDevice?.({device_type: this.tool, x, y});
            else if (this.tool === 'select') {
                this.panStart = {x: event.clientX, y: event.clientY, panX: this.panX, panY: this.panY};
            }
        });
        this.paper.on('blank:pointermove', event => {
            if (this.panStart) {
                this.panX = this.panStart.panX + event.clientX - this.panStart.x;
                this.panY = this.panStart.panY + event.clientY - this.panStart.y;
                this.render();
            }
        });
        this.paper.on('blank:pointerup', () => { this.panStart = null; });
        this.paper.on('cell:pointerdown', (view, event) => {
            this.select(view);
            this.startPosition = view.model.isElement() ? view.model.position() : null;
            if (this.tool !== 'select' && view.model.get('deviceType') === 'BusDevice') {
                const bus = view.model.id;
                const branchTools = ['LineDevice', 'Transformer2WDevice', 'SwitchDevice', 'DCLineDevice', 'HVDCLineDevice'];
                if (branchTools.includes(this.tool)) {
                    if (this.firstBus && this.firstBus !== bus) {
                        this.onCreateDevice?.({device_type: this.tool, bus: this.firstBus, to_bus: bus, x: 0, y: 0});
                        this.firstBus = null;
                    } else {
                        this.firstBus = bus;
                        this.element.dispatchEvent(new CustomEvent('schematic-hint', {detail: 'Choose the destination bus.'}));
                    }
                } else if (this.tool !== 'BusDevice') {
                    const {x, y} = view.model.get('center');
                    const count = this.injections.filter(injection => injection.bus === bus).length;
                    const offset = Math.ceil(count / 2) * 70 * (count % 2 ? -1 : 1);
                    this.onCreateDevice?.({device_type: this.tool, bus, x: x + offset, y: y + 100});
                }
                event.preventDefault();
            }
        });
        this.paper.on('element:pointerup', view => {
            const current = view.model.position();
            if (this.startPosition && (current.x !== this.startPosition.x || current.y !== this.startPosition.y)) {
                const size = view.model.size();
                this.onNodeMoved?.({idtag: view.model.id, x: current.x + size.width / 2, y: current.y + size.height / 2});
            }
            this.startPosition = null;
        });
        this.paper.on('cell:pointerdblclick', view => {
            const tpe = view.model.get('deviceType');
            if (tpe) this.onDeviceSelected?.(tpe, view.model.id);
        });
        this.paper.on('cell:mouseenter', (view, event) => {
            const data = view.model.get('equipment');
            if (data) {
                this.tooltip.textContent = `${data.name}${data.vnom !== undefined ? ` · ${data.vnom} kV` : ''}${data.active === false ? ' · Out of service' : ''}`;
                this.tooltip.style.left = `${event.clientX + 15}px`;
                this.tooltip.style.top = `${event.clientY + 15}px`;
                this.tooltip.classList.remove('hidden');
            }
        });
        this.paper.on('cell:mouseleave', () => this.tooltip.classList.add('hidden'));
        this.element.addEventListener('wheel', event => {
            event.preventDefault();
            const rect = this.element.getBoundingClientRect();
            this.zoom(event.deltaY < 0 ? 1.15 : 1 / 1.15, event.clientX - rect.left, event.clientY - rect.top);
        }, {passive: false});
        this.element.addEventListener('keydown', event => {
            if (event.key === 'Escape') {
                this.setTool('select');
                this.select(null);
            } else if (event.key === 'Enter' && this.selected) {
                this.onDeviceSelected?.(this.selected.model.get('deviceType'), this.selected.model.id);
            }
        });
        this.graph.on('batch:stop', options => {
            if (options.ui && ['vertex-move', 'vertex-add', 'vertex-remove'].includes(options.batchName)
                && !this.graph.hasActiveBatch(['vertex-move', 'vertex-add']) && options.cell?.get('deviceType')) {
                options.cell.set('automaticRoute', false);
                this.onRouteChanged?.(options.cell.id, options.cell.vertices().map(point => [point.x, point.y]));
            }
        });
        this.graph.on('change:vertices', (model, vertices, options) => {
            // Removing a vertex does not create a JointJS drag batch.
            if (options.ui && !this.graph.hasActiveBatch('vertex-move') && !this.graph.hasActiveBatch('vertex-add')) {
                model.set('automaticRoute', false);
                this.onRouteChanged?.(model.id, vertices.map(point => [point.x, point.y]));
            }
        });
        this.graph.on('change:position', model => {
            if (model.isElement()) {
                const position = model.position();
                const size = model.size();
                model.set('center', {x: position.x + size.width / 2, y: position.y + size.height / 2});
                for (const wire of this.graph.getConnectedLinks(model)) {
                    if (wire.get('automaticRoute')) this.routeWire(wire);
                }
            }
        });
    }

    setTool(tool) {
        this.tool = tool;
        this.firstBus = null;
        this.element.dataset.tool = tool;
        this.element.dispatchEvent(new CustomEvent('schematic-tool', {detail: tool}));
    }

    select(view) {
        if (this.selected) {
            joint.highlighters.mask.remove(this.selected, 'selection');
            this.selected.removeTools();
        }
        this.selected = view;
        if (view) {
            joint.highlighters.mask.add(view, 'root', 'selection', {padding: 5,
                attrs: {stroke: '#fbbf24', 'stroke-width': 2}});
            if (view.model.isLink() && view.model.get('deviceType') && this.tool === 'select') {
                view.addTools(new joint.dia.ToolsView({tools: [new joint.linkTools.Vertices({snapRadius: 10})]}));
            }
            this.element.dispatchEvent(new CustomEvent('schematic-hint', {
                detail: `${view.model.get('equipment')?.name || ''} · Double-click or press Enter to edit properties.`,
            }));
        }
    }

    voltageColor(voltage) {
        if (voltage >= 300) return '#d68aff';
        if (voltage >= 132) return '#65b3ff';
        if (voltage >= 60) return '#f6bf62';
        if (voltage >= 10) return '#6ed6ac';
        return '#cbd5e1';
    }

    makeElement(data, tpe, x, y, width, height, path, color) {
        return new joint.dia.Element({id: data.idtag, type: 'dia.Element', deviceType: tpe,
            equipment: data, center: {x, y}, position: {x: x - width / 2, y: y - height / 2},
            size: {width, height}, z: 2,
            markup: [{tagName: 'rect', selector: 'hit'}, {tagName: 'path', selector: 'symbol'},
                {tagName: 'text', selector: 'label'}, {tagName: 'text', selector: 'detail'}],
            attrs: {
                hit: {width, height, fill: 'transparent', stroke: 'none', magnet: false},
                symbol: {d: path, fill: 'none', stroke: color, strokeWidth: tpe === 'BusDevice' ? 5 : 2,
                    strokeLinecap: 'round', strokeLinejoin: 'round', strokeDasharray: data.active === false ? '4 4' : 'none'},
                label: {text: data.name, x: width / 2, y: -10, textAnchor: 'middle', fill: '#e2e8f0', fontSize: 12,
                    fontFamily: 'system-ui', display: this.showLabels ? 'block' : 'none'},
                detail: {text: data.vnom !== undefined ? `${data.vnom} kV` : '', x: width / 2, y: -26,
                    textAnchor: 'middle', fill: color, fontSize: 10, fontFamily: 'system-ui',
                    display: this.showLabels ? 'block' : 'none'},
            },
        });
    }

    makeWire(id, source, target, color, data = null) {
        const wire = new joint.shapes.standard.Link({id, z: 1,
            deviceType: data ? `${data.type}Device` : null, equipment: data,
            source, target, vertices: (data?.vertices || []).map(point => ({x: point[0], y: point[1]})),
            router: {name: 'orthogonal', args: {padding: 20}}, connector: {name: 'rounded', args: {radius: 5}},
            attrs: {line: {stroke: color, strokeWidth: 2, sourceMarker: null, targetMarker: null,
                strokeDasharray: data?.active === false ? '6 5' : 'none'}},
        });
        if (data) wire.labels([{position: 0.4, attrs: {text: {text: data.name, fontSize: 10, fill: '#aebdd0',
            display: this.showLabels ? 'block' : 'none'}, rect: {fill: '#111923', stroke: 'none'}}}]);
        return wire;
    }

    terminal(bus, connectionId, counts) {
        const count = counts.get(bus.id) || 1;
        const index = bus.getPorts().length;
        const port = {id: connectionId, group: 'bus', args: {x: (index + 1) * bus.size().width / (count + 1), y: 10}};
        bus.addPort(port);
        return {id: bus.id, port: connectionId};
    }

    routeWire(wire) {
        const source = this.graph.getCell(wire.source().id)?.get('center');
        const target = this.graph.getCell(wire.target().id)?.get('center');
        if (source && target) {
            const y = Math.min(source.y, target.y) - 65 - wire.get('lane') * 45;
            wire.vertices([{x: source.x, y}, {x: target.x, y}]);
        }
    }

    setData(data, fit = true) {
        this.select(null);
        this.nodes = data.nodes || [];
        this.branches = data.branches || [];
        this.injections = data.injections || [];
        const cells = [];
        const buses = new Map();
        const counts = new Map();
        const lanes = new Map();
        for (const item of this.branches) {
            counts.set(item.from_bus, (counts.get(item.from_bus) || 0) + 1);
            counts.set(item.to_bus, (counts.get(item.to_bus) || 0) + 1);
        }
        for (const item of this.injections) counts.set(item.bus, (counts.get(item.bus) || 0) + 1);
        for (const node of this.nodes) {
            const width = Math.max(80, node.width || 160);
            const color = this.voltageColor(node.vnom);
            const bus = this.makeElement(node, 'BusDevice', node.x, node.y, width, 20,
                `M 0 10 H ${width}`, color);
            bus.set('angle', node.rotation || 0);
            bus.set('ports', {groups: {bus: {position: {name: 'absolute'},
                attrs: {circle: {r: 3, fill: color, stroke: '#111923', strokeWidth: 1, magnet: 'passive'}}}}, items: []});
            buses.set(node.idtag, bus);
            cells.push(bus);
        }
        for (const branch of this.branches) {
            const source = buses.get(branch.from_bus);
            const target = buses.get(branch.to_bus);
            if (source && target) {
                const color = this.voltageColor(source.get('equipment').vnom);
                const wire = this.makeWire(branch.idtag, this.terminal(source, branch.idtag, counts),
                    this.terminal(target, branch.idtag, counts), color, branch);
                const pair = [source.id, target.id].sort().join(':');
                const lane = lanes.get(pair) || 0;
                lanes.set(pair, lane + 1);
                wire.set({lane, automaticRoute: !(branch.vertices?.length)});
                if (branch.type === 'Transformer2W' || branch.type === 'Switch') {
                    const symbol = branch.type === 'Switch'
                        ? (branch.active === false ? 'M -16 0 H -7 M -7 0 L 7 -9 M 7 0 H 16' : 'M -16 0 H 16')
                        : 'M -20 0 H -14 M 14 0 H 20 M 4 0 a 9 9 0 1 0 -18 0 a 9 9 0 1 0 18 0 M 14 0 a 9 9 0 1 0 -18 0 a 9 9 0 1 0 18 0';
                    // SVG link labels follow routed wires as the connected buses move.
                    wire.appendLabel({position: {distance: 0.5, args: {keepGradient: true}},
                        markup: [{tagName: 'rect', selector: 'background'}, {tagName: 'path', selector: 'symbol'}],
                        attrs: {background: {x: -20, y: -13, width: 40, height: 26, fill: '#111923'},
                            symbol: {d: symbol, fill: 'none', stroke: color, strokeWidth: 2}},
                    });
                }
                cells.push(wire);
            }
        }
        const injectionGroups = new Map();
        for (const injection of this.injections) {
            if (!injectionGroups.has(injection.bus)) injectionGroups.set(injection.bus, []);
            injectionGroups.get(injection.bus).push(injection);
        }
        for (const [busId, injections] of injectionGroups) {
            const bus = buses.get(busId);
            if (bus) {
                const center = bus.get('center');
                injections.forEach((injection, index) => {
                    const x = injection.x ?? center.x + (index - (injections.length - 1) / 2) * 70;
                    const y = injection.y ?? center.y + 100;
                    let path = 'M 20 0 V 12 M 8 12 H 32 L 20 34 Z';
                    if (injection.type === 'Generator') path = 'M 20 0 V 5 M 35 20 a 15 15 0 1 0 -30 0 a 15 15 0 1 0 30 0 M 10 20 C 14 5 26 35 30 20';
                    else if (injection.type === 'Battery') path = 'M 20 0 V 12 M 6 12 H 34 M 12 19 H 28 M 6 26 H 34 M 12 33 H 28 M 20 33 V 40';
                    else if (injection.type === 'Shunt') path = 'M 20 0 V 15 M 5 15 H 35 M 5 23 H 35 M 20 23 V 32 M 8 32 H 32 M 12 37 H 28 M 16 42 H 24';
                    const color = this.voltageColor(bus.get('equipment').vnom);
                    const symbol = this.makeElement(injection, `${injection.type}Device`, x, y, 40, 44, path, color);
                    symbol.attr('label', {x: 20, y: 62, textAnchor: 'middle'});
                    symbol.set('ports', {groups: {terminal: {position: {name: 'absolute'},
                        attrs: {circle: {r: 2, fill: color, magnet: 'passive'}}}},
                        items: [{id: 'bus', group: 'terminal', args: {x: 20, y: 0}}]});
                    cells.push(symbol, this.makeWire(`lead-${injection.idtag}`, this.terminal(bus, injection.idtag, counts),
                        {id: symbol.id, port: 'bus'}, color));
                });
            }
        }
        this.graph.resetCells(cells);
        this.appearance = null;
        for (const wire of this.graph.getLinks()) {
            if (wire.get('automaticRoute')) this.routeWire(wire);
        }
        if (fit) this.fitToView();
        this.render();
    }

    setResults(results) {
        this.results = results;
        this.render();
    }

    render() {
        this.paper.scale(this.scale);
        this.paper.translate(this.panX, this.panY);
        this.paper.wakeUp();
        if (this.appearance && this.appearance[0] === this.showLabels
            && this.appearance[1] === this.showHeatmap && this.appearance[2] === this.results) return;
        this.appearance = [this.showLabels, this.showHeatmap, this.results];
        const voltages = new Map((this.results?.bus_names || []).map((name, index) => [name, index]));
        const branches = new Map((this.results?.branch_names || []).map((name, index) => [name, index]));
        for (const cell of this.graph.getCells()) {
            const data = cell.get('equipment');
            if (data) {
                const isBus = cell.get('deviceType') === 'BusDevice';
                const voltage = isBus ? data.vnom : this.graph.getCell(data.from_bus || data.bus)?.get('equipment')?.vnom;
                let color = this.voltageColor(voltage || 0);
                if (this.showHeatmap && this.results) {
                    if (isBus && voltages.has(data.name)) {
                        const index = voltages.get(data.name);
                        const value = Math.hypot(this.results.voltage?.real?.[index] ?? 1, this.results.voltage?.imag?.[index] ?? 0);
                        color = value < 0.9 || value > 1.1 ? '#ef4444' : value < 0.95 || value > 1.05 ? '#f59e0b' : '#34d399';
                    } else if (cell.isLink() && branches.has(data.name)) {
                        const index = branches.get(data.name);
                        const loading = this.results.loading;
                        const value = Array.isArray(loading) ? Math.abs(loading[index])
                            : Math.hypot(loading?.real?.[index] || 0, loading?.imag?.[index] || 0);
                        color = value > 1 ? '#ef4444' : value > 0.8 ? '#f59e0b' : '#34d399';
                    }
                }
                if (cell.isElement()) {
                    cell.attr('symbol/stroke', color);
                    cell.attr('label/display', this.showLabels ? 'block' : 'none');
                    cell.attr('detail/display', this.showLabels ? 'block' : 'none');
                } else {
                    cell.attr('line/stroke', color);
                    const labels = cell.labels();
                    if (labels[0]) {
                        labels[0].attrs.text.display = this.showLabels ? 'block' : 'none';
                        cell.labels(labels);
                    }
                }
            }
        }
    }

    zoom(factor, x = this.element.clientWidth / 2, y = this.element.clientHeight / 2) {
        const next = Math.max(0.001, Math.min(10, this.scale * factor));
        this.panX = x - (x - this.panX) * next / this.scale;
        this.panY = y - (y - this.panY) * next / this.scale;
        this.scale = next;
        this.render();
    }

    resize() {
        this.paper.setDimensions(this.element.clientWidth, this.element.clientHeight);
        this.paper.wakeUp();
    }

    exportSvg() {
        const svg = this.paper.svg.cloneNode(true);
        svg.querySelectorAll('.joint-tools, [class*="joint-highlight"]').forEach(element => element.remove());
        svg.setAttribute('width', this.element.clientWidth);
        svg.setAttribute('height', this.element.clientHeight);
        const background = document.createElementNS('http://www.w3.org/2000/svg', 'rect');
        background.setAttribute('width', '100%');
        background.setAttribute('height', '100%');
        background.setAttribute('fill', '#111923');
        svg.insertBefore(background, svg.firstChild);
        const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)], {type: 'image/svg+xml'}));
        const download = document.createElement('a');
        download.href = url;
        download.download = 'schematic.svg';
        download.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    }

    fitToView() {
        const area = this.graph.getBBox();
        const width = this.element.clientWidth;
        const height = this.element.clientHeight;
        if (area && width && height) {
            this.scale = Math.max(0.001, Math.min(2, (width - 140) / Math.max(area.width, 1), (height - 140) / Math.max(area.height, 1)));
            this.panX = width / 2 - area.center().x * this.scale;
            this.panY = height / 2 - area.center().y * this.scale;
        } else {
            this.scale = 1;
            this.panX = width / 2;
            this.panY = height / 2;
        }
        this.render();
    }
}

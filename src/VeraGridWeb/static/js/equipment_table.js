/** Engine-defined, server-owned object editing with locally vendored Tabulator. */
import { TabulatorFull as Tabulator } from '../vendor/tabulator/tabulator_esm.min.mjs';
import { escapeHtml } from './html.js';

export class EquipmentTableController {
    constructor(tableElement, searchInputElement) {
        this.element = tableElement;
        this.searchInput = searchInputElement;
        this.collectionSelect = document.getElementById('object-type');
        this.addButton = document.getElementById('object-add');
        this.status = document.getElementById('table-status');
        this.currentSessionId = null;
        this.currentDeviceType = null;
        this.properties = new Map();
        this.choiceLabels = new Map();
        this.revision = null;
        this.requestNumber = 0;
        this.saving = false;
        this.loading = false;
        this.table = new Tabulator(this.element, {
            height: '100%', layout: 'fitData', index: 'idtag', rowHeight: 36,
            editTriggerEvent: 'dblclick', movableColumns: true,
            placeholder: 'Open a circuit to edit its objects.',
            columnDefaults: {minWidth: 115, headerSortTristate: true, resizable: true},
            rowHeader: {formatter: 'rownum', headerSort: false, frozen: true,
                width: 64, minWidth: 64, hozAlign: 'right', resizable: false},
        });
        this.ready = new Promise(resolve => this.table.on('tableBuilt', resolve));
        this.table.on('cellEdited', cell => this.saveCell(cell));
        this.table.on('dataFiltered', () => this.updateStatus());
        this.collectionSelect.addEventListener('change', () => {
            this.searchInput.value = '';
            this.table.clearFilter();
            this.loadTable(this.collectionSelect.value);
        });
        this.searchInput.addEventListener('input', () => this.applyFilter());
        this.addButton.addEventListener('click', () => this.addObject());
    }

    async setSessionId(sessionId) {
        this.currentSessionId = sessionId;
        this.currentDeviceType = null;
        this.searchInput.value = '';
        const requestNumber = ++this.requestNumber;
        try {
            const response = await fetch(`/api/circuits/${sessionId}/object-types`);
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Cannot load collections');
            if (requestNumber !== this.requestNumber) return;
            this.collectionSelect.replaceChildren();
            const groups = new Map();
            for (const collection of payload.collections) {
                if (!groups.has(collection.group)) {
                    const group = document.createElement('optgroup');
                    group.label = collection.group;
                    groups.set(collection.group, group);
                    this.collectionSelect.append(group);
                }
                const option = document.createElement('option');
                option.value = collection.name;
                option.textContent = collection.label;
                groups.get(collection.group).append(option);
            }
            const initial = payload.collections.find(collection => collection.name === 'BusDevice')
                || payload.collections[0];
            await this.ready;
            this.table.clearFilter();
            if (initial) {
                this.collectionSelect.value = initial.name;
                await this.loadTable(initial.name);
            } else {
                await this.table.replaceData([]);
                this.status.textContent = 'The engine exposes no object collections.';
            }
        } catch (error) {
            if (requestNumber === this.requestNumber) this.status.textContent = error.message;
        }
    }

    async loadTable(deviceType) {
        if (!this.currentSessionId || !deviceType || this.saving) return;
        const changedCollection = deviceType !== this.currentDeviceType;
        this.currentDeviceType = deviceType;
        const requestNumber = ++this.requestNumber;
        this.loading = true;
        this.addButton.disabled = true;
        this.status.textContent = 'Loading…';
        try {
            const response = await fetch(`/api/circuits/${this.currentSessionId}/objects/${deviceType}`);
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Cannot load objects');
            await this.ready;
            if (requestNumber !== this.requestNumber) return;
            this.revision = payload.revision;
            this.properties = new Map(payload.columns.map(column => [column.name, column]));
            this.choiceLabels = new Map(payload.columns.map(column => [column.name,
                new Map(column.choices.map(choice => [choice.value, choice.label]))]));
            if (changedCollection) {
                const metadata = new Set(['idtag', 'rdfid', 'comment', 'modelling_authority',
                    'commissioned_date', 'decommissioned_date']);
                payload.columns.sort((left, right) => Number(right.name === 'name') - Number(left.name === 'name')
                    || Number(metadata.has(left.name)) - Number(metadata.has(right.name)));
                this.table.clearSort();
                this.table.setColumns(payload.columns.map(column => this.columnDefinition(column)));
            }
            // Tabulator virtualizes rendering, while every model row remains available by scrolling.
            const rows = payload.rows.map(row => Object.assign({__editable: row.editable}, row.values, {idtag: row.idtag}));
            await this.table.replaceData(rows);
            this.applyFilter();
            this.table.redraw(true);
            this.updateStatus();
        } catch (error) {
            if (requestNumber === this.requestNumber) this.status.textContent = error.message;
        } finally {
            if (requestNumber === this.requestNumber) {
                this.loading = false;
                this.addButton.disabled = false;
            }
        }
    }

    columnDefinition(column) {
        const numeric = ['number', 'integer', 'complex'].includes(column.kind);
        let editor = false;
        const editorParams = {elementAttributes: {'aria-label': column.name}};
        if (column.editable && column.kind !== 'boolean') {
            if (['enum', 'reference'].includes(column.kind)) {
                editor = 'list';
                editorParams.valuesLookup = () => this.properties.get(column.name).choices.map(
                    choice => ({value: choice.value, label: escapeHtml(choice.label)}));
                editorParams.autocomplete = true;
                editorParams.listOnEmpty = true;
                editorParams.clearable = column.kind === 'reference';
                editorParams.emptyValue = null;
            } else {
                editor = numeric && column.kind !== 'complex' ? 'number' : 'input';
                editorParams.step = column.kind === 'integer' ? 1 : 'any';
            }
        }
        return {
            title: `${escapeHtml(column.name.replaceAll('_', ' '))}<span class="column-unit">${escapeHtml(column.units) || '&nbsp;'}</span>`,
            field: column.name, editor, editorParams,
            editable: cell => !this.saving && !this.loading && cell.getRow().getData().__editable.includes(column.name),
            formatter: cell => this.formatCell(cell),
            tooltip: (event, cell) => {
                const text = document.createElement('span');
                text.textContent = `${column.description}\n${cell.getValue() ?? 'Not assigned'}`;
                return text;
            },
            hozAlign: column.kind === 'boolean' ? 'center' : numeric ? 'right' : 'left',
            sorter: numeric && column.kind !== 'complex' ? 'number' : 'string',
            frozen: column.name === 'name', width: column.name === 'name' ? 210 : undefined,
            cssClass: column.name === 'idtag' ? 'identifier-cell' : numeric ? 'numeric-cell' : '',
        };
    }

    formatCell(cell) {
        const column = this.properties.get(cell.getField());
        const value = cell.getValue();
        if (column.kind === 'boolean') {
            const checkbox = document.createElement('input');
            checkbox.type = 'checkbox';
            checkbox.className = 'boolean-cell';
            checkbox.checked = Boolean(value);
            checkbox.disabled = !column.editable || !cell.getRow().getData().__editable.includes(column.name);
            checkbox.setAttribute('aria-label', `${column.name} for ${cell.getRow().getData().name}`);
            checkbox.addEventListener('change', () => {
                if (this.saving || this.loading) {
                    checkbox.checked = Boolean(cell.getValue());
                } else {
                    checkbox.disabled = true;
                    cell.setValue(checkbox.checked);
                }
            });
            return checkbox;
        }
        const label = this.choiceLabels.get(column.name).get(value);
        const text = document.createElement('span');
        text.textContent = label !== undefined ? label : value === null || value === undefined ? '—' : value;
        if (column.kind === 'reference') {
            text.className = 'reference-cell';
        }
        if (!column.editable) text.classList.add('readonly-cell');
        return text;
    }

    applyFilter() {
        const query = this.searchInput.value.trim();
        if (query) {
            this.table.setFilter([[{field: 'name', type: 'like', value: query},
                {field: 'code', type: 'like', value: query}, {field: 'idtag', type: 'like', value: query}]]);
        } else {
            this.table.clearFilter();
        }
        this.updateStatus();
    }

    updateStatus() {
        const total = this.table.getDataCount();
        const visible = this.table.getDataCount('active');
        this.status.textContent = visible === total ? `${total} objects` : `${visible} of ${total} objects`;
    }

    async showDevice(deviceType, idtag) {
        this.collectionSelect.value = deviceType;
        this.searchInput.value = idtag;
        await this.loadTable(deviceType);
    }

    async addObject() {
        if (!this.currentSessionId || !this.currentDeviceType || this.saving || this.loading) return;
        const sessionId = this.currentSessionId;
        const deviceType = this.currentDeviceType;
        this.saving = true;
        this.collectionSelect.disabled = true;
        let createdId = null;
        let message = '';
        try {
            const response = await fetch(`/api/circuits/${sessionId}/objects/${deviceType}`, {
                method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({revision: this.revision})
            });
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Cannot create object');
            createdId = payload.idtag;
            if (sessionId === this.currentSessionId) {
                this.searchInput.value = '';
                this.table.clearFilter();
                this.table.clearSort();
                this.element.dispatchEvent(new CustomEvent('circuit-edited', {bubbles: true, detail: {sessionId}}));
            }
        } catch (error) {
            message = error.message;
        } finally {
            this.saving = false;
            this.collectionSelect.disabled = false;
        }
        if (sessionId === this.currentSessionId && deviceType === this.currentDeviceType) {
            await this.loadTable(deviceType);
            if (createdId && this.table.getRow(createdId)) await this.table.scrollToRow(createdId, 'bottom', false);
            if (message) this.status.textContent = message;
        }
    }

    async saveCell(cell) {
        const sessionId = this.currentSessionId;
        const deviceType = this.currentDeviceType;
        this.saving = true;
        this.collectionSelect.disabled = true;
        let message = '';
        try {
            const response = await fetch(`/api/circuits/${sessionId}/objects/${deviceType}`, {
                method: 'PATCH', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({revision: this.revision,
                    edits: [{idtag: cell.getRow().getIndex(), property: cell.getField(), value: cell.getValue()}]})
            });
            const payload = await response.json();
            if (!response.ok) throw new Error(payload.detail || 'Edit rejected');
            if (sessionId === this.currentSessionId) {
                this.element.dispatchEvent(new CustomEvent('circuit-edited', {bubbles: true, detail: {sessionId}}));
            }
        } catch (error) {
            cell.restoreOldValue();
            message = `Edit not saved: ${error.message}`;
        } finally {
            this.saving = false;
            this.collectionSelect.disabled = false;
        }
        if (sessionId === this.currentSessionId && deviceType === this.currentDeviceType) {
            await this.loadTable(deviceType);
            if (message) this.status.textContent = message;
        }
    }
}

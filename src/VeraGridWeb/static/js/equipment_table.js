/**
 * VeraGrid Web - Pure DOM Equipment Data Table Controller
 * Zero Frameworks / Plain ES Module
 */

export class EquipmentTableController {
    constructor(tableHeadElement, tableBodyElement, searchInputElement) {
        this.thead = tableHeadElement;
        this.tbody = tableBodyElement;
        this.searchInput = searchInputElement;

        this.currentSessionId = null;
        this.currentDeviceType = 'buses';
        this.currentRecords = [];
        this.sortColumn = null;
        this.sortAscending = true;

        this.initEventListeners();
    }

    initEventListeners() {
        this.searchInput.addEventListener('input', () => this.applyFilter());
    }

    setSessionId(sessionId) {
        this.currentSessionId = sessionId;
        this.loadTable(this.currentDeviceType);
    }

    async loadTable(deviceType) {
        this.currentDeviceType = deviceType;
        if (!this.currentSessionId) {
            this.renderEmpty("No active grid session.");
            return;
        }

        try {
            const response = await fetch(`/api/circuits/${this.currentSessionId}/devices/${deviceType}`);
            if (!response.ok) {
                this.renderEmpty(`Failed to load ${deviceType}`);
                return;
            }
            this.currentRecords = await response.json();
            this.renderTable(this.currentRecords);
        } catch (err) {
            this.renderEmpty(`Error loading ${deviceType}: ${err.message}`);
        }
    }

    renderEmpty(message) {
        this.thead.innerHTML = '';
        this.tbody.innerHTML = `<tr><td style="text-align: center; color: #6b7280; padding: 24px;">${message}</td></tr>`;
    }

    renderTable(records) {
        if (!records || records.length === 0) {
            this.renderEmpty(`No ${this.currentDeviceType} found in this circuit.`);
            return;
        }

        // Determine columns
        const firstRecord = records[0];
        const columns = Object.keys(firstRecord);

        // Render Head
        let headHtml = '<tr>';
        for (const col of columns) {
            const sortIndicator = this.sortColumn === col ? (this.sortAscending ? ' ▲' : ' ▼') : '';
            headHtml += `<th data-col="${col}">${col}${sortIndicator}</th>`;
        }
        headHtml += '</tr>';
        this.thead.innerHTML = headHtml;

        // Attach sort listeners to THs
        this.thead.querySelectorAll('th').forEach(th => {
            th.addEventListener('click', () => {
                const col = th.getAttribute('data-col');
                if (this.sortColumn === col) {
                    this.sortAscending = !this.sortAscending;
                } else {
                    this.sortColumn = col;
                    this.sortAscending = true;
                }
                this.sortRecords();
                this.renderBody(this.currentRecords, columns);
            });
        });

        // Render Body
        this.sortRecords();
        this.renderBody(records, columns);
    }

    sortRecords() {
        if (!this.sortColumn) return;
        const col = this.sortColumn;
        const asc = this.sortAscending ? 1 : -1;

        this.currentRecords.sort((a, b) => {
            const valA = a[col];
            const valB = b[col];
            if (typeof valA === 'number' && typeof valB === 'number') {
                return (valA - valB) * asc;
            }
            return String(valA || '').localeCompare(String(valB || '')) * asc;
        });
    }

    renderBody(records, columns) {
        let bodyHtml = '';
        for (const row of records) {
            bodyHtml += '<tr>';
            for (const col of columns) {
                const val = row[col];
                let displayVal = val;
                if (typeof val === 'number') {
                    displayVal = Number.isInteger(val) ? val : val.toFixed(4);
                } else if (typeof val === 'boolean') {
                    displayVal = val ? '✓' : '✗';
                }
                bodyHtml += `<td>${displayVal !== undefined && displayVal !== null ? displayVal : ''}</td>`;
            }
            bodyHtml += '</tr>';
        }
        this.tbody.innerHTML = bodyHtml;
    }

    applyFilter() {
        const query = this.searchInput.value.toLowerCase().trim();
        const rows = this.tbody.querySelectorAll('tr');

        rows.forEach(row => {
            const text = row.innerText.toLowerCase();
            if (query === '' || text.includes(query)) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });
    }
}

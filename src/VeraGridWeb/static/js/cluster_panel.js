/**
 * VeraGrid Web - Cluster Management Panel Controller
 * Pure Vanilla JavaScript ES Module (Zero Framework)
 */

export class ClusterPanelController {
    constructor() {
        this.modalEl = document.getElementById('modal-cluster');
        this.openBtn = document.getElementById('btn-cluster-modal');
        this.closeBtn = document.getElementById('btn-cluster-close');
        this.summaryTextEl = document.getElementById('cluster-summary-text');
        this.strategySelect = document.getElementById('cluster-strategy-select');
        this.probeBtn = document.getElementById('btn-cluster-probe');
        this.syncBtn = document.getElementById('btn-cluster-sync');
        this.nodesTbody = document.getElementById('cluster-nodes-tbody');
        this.addForm = document.getElementById('cluster-add-form');
        this.addUrlInput = document.getElementById('cluster-add-url');
        this.addWeightInput = document.getElementById('cluster-add-weight');

        this.pollIntervalMs = 8000;
        this.pollTimer = null;

        this.init();
    }

    init() {
        if (!this.modalEl || !this.openBtn) {
            return;
        }

        // Open/Close listeners
        this.openBtn.addEventListener('click', () => this.openModal());
        if (this.closeBtn) {
            this.closeBtn.addEventListener('click', () => this.closeModal());
        }

        // Backdrop click to close
        this.modalEl.addEventListener('click', (e) => {
            if (e.target === this.modalEl) {
                this.closeModal();
            }
        });

        // Escape key to close
        window.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && !this.modalEl.classList.contains('hidden')) {
                this.closeModal();
            }
        });

        // Strategy change
        if (this.strategySelect) {
            this.strategySelect.addEventListener('change', (e) => this.onStrategyChange(e.target.value));
        }

        // Action buttons
        if (this.probeBtn) {
            this.probeBtn.addEventListener('click', () => this.onProbeAll());
        }
        if (this.syncBtn) {
            this.syncBtn.addEventListener('click', () => this.onSyncMaster());
        }

        // Add node form
        if (this.addForm) {
            this.addForm.addEventListener('submit', (e) => this.onAddNodeSubmit(e));
        }

        // Table actions delegation
        if (this.nodesTbody) {
            this.nodesTbody.addEventListener('click', (e) => this.onTableActionClick(e));
        }

        // Initial fetch and start polling
        this.refresh();
        this.startPolling();
    }

    openModal() {
        if (this.modalEl) {
            this.modalEl.classList.remove('hidden');
            this.refresh();
        }
    }

    closeModal() {
        if (this.modalEl) {
            this.modalEl.classList.add('hidden');
        }
    }

    startPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
        }
        this.pollTimer = setInterval(() => {
            this.refresh();
        }, this.pollIntervalMs);
    }

    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
    }

    async refresh() {
        try {
            const [nodesRes, stratRes] = await Promise.all([
                fetch('/api/cluster/nodes'),
                fetch('/api/cluster/strategy')
            ]);

            if (nodesRes.ok) {
                const nodesData = await nodesRes.json();
                const nodes = nodesData.nodes || [];
                this.updateSummaryPill(nodes);
                if (this.modalEl && !this.modalEl.classList.contains('hidden')) {
                    this.renderNodes(nodes);
                }
            }

            if (stratRes.ok && this.strategySelect) {
                const stratData = await stratRes.json();
                if (stratData.strategy) {
                    this.strategySelect.value = stratData.strategy;
                }
            }
        } catch (err) {
            console.warn('Failed to refresh cluster status:', err);
        }
    }

    updateSummaryPill(nodes) {
        if (!this.summaryTextEl) return;
        const onlineCount = nodes.filter(n => n.state === 'ONLINE' || n.state === 'DEGRADED').length;
        this.summaryTextEl.textContent = `${onlineCount}/${nodes.length} Nodes`;
    }

    renderNodes(nodes) {
        if (!this.nodesTbody) return;

        if (nodes.length === 0) {
            this.nodesTbody.innerHTML = `
                <tr>
                    <td colspan="7" style="text-align: center; color: var(--text-muted); padding: 20px;">
                        No backend nodes registered.
                    </td>
                </tr>
            `;
            return;
        }

        const rowsHtml = nodes.map(node => {
            const stateClass = `badge-${node.state.toLowerCase()}`;
            const latencyStr = node.latency_ms > 0 ? `${node.latency_ms.toFixed(1)} ms` : '-';
            const lastPingStr = node.last_ping ? new Date(node.last_ping * 1000).toLocaleTimeString() : 'Never';
            const isDraining = node.state === 'DRAINING';
            const drainBtnHtml = isDraining
                ? `<button class="btn btn-sm btn-secondary btn-undrain" data-url="${node.url}" title="Restore node to active dispatch">Undrain</button>`
                : `<button class="btn btn-sm btn-secondary btn-drain" data-url="${node.url}" title="Drain active node">Drain</button>`;

            return `
                <tr>
                    <td><strong>${node.url}</strong></td>
                    <td><span class="badge-node ${stateClass}">${node.state}</span></td>
                    <td>${latencyStr}</td>
                    <td>${node.active_sessions}</td>
                    <td>${node.weight}</td>
                    <td>${lastPingStr}</td>
                    <td style="display: flex; gap: 6px;">
                        ${drainBtnHtml}
                        <button class="btn btn-sm btn-danger btn-delete" data-url="${node.url}" title="Remove node from cluster">Remove</button>
                    </td>
                </tr>
            `;
        }).join('');

        this.nodesTbody.innerHTML = rowsHtml;
    }

    async onTableActionClick(e) {
        const target = e.target.closest('button');
        if (!target) return;

        const nodeUrl = target.getAttribute('data-url');
        if (!nodeUrl) return;

        if (target.classList.contains('btn-drain')) {
            await this.drainNode(nodeUrl);
        } else if (target.classList.contains('btn-undrain')) {
            await this.undrainNode(nodeUrl);
        } else if (target.classList.contains('btn-delete')) {
            if (confirm(`Remove node ${nodeUrl} from the cluster pool?`)) {
                await this.deleteNode(nodeUrl);
            }
        }
    }

    async drainNode(url) {
        try {
            const res = await fetch('/api/cluster/nodes/drain', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });
            if (res.ok) {
                await this.refresh();
            } else {
                const err = await res.json();
                alert(`Drain failed: ${err.detail || 'Unknown error'}`);
            }
        } catch (err) {
            console.error('Error draining node:', err);
        }
    }

    async undrainNode(url) {
        try {
            const res = await fetch('/api/cluster/nodes/undrain', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });
            if (res.ok) {
                await this.refresh();
            } else {
                const err = await res.json();
                alert(`Undrain failed: ${err.detail || 'Unknown error'}`);
            }
        } catch (err) {
            console.error('Error undraining node:', err);
        }
    }

    async deleteNode(url) {
        try {
            const res = await fetch('/api/cluster/nodes', {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url })
            });
            if (res.ok) {
                await this.refresh();
            } else {
                const err = await res.json();
                alert(`Delete failed: ${err.detail || 'Unknown error'}`);
            }
        } catch (err) {
            console.error('Error deleting node:', err);
        }
    }

    async onStrategyChange(newStrategy) {
        try {
            const res = await fetch('/api/cluster/strategy', {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ strategy: newStrategy })
            });
            if (res.ok) {
                await this.refresh();
            }
        } catch (err) {
            console.error('Error updating strategy:', err);
        }
    }

    async onProbeAll() {
        if (this.probeBtn) {
            this.probeBtn.disabled = true;
            this.probeBtn.textContent = '⏳ Probing...';
        }
        try {
            await fetch('/api/cluster/probe', { method: 'POST' });
            await this.refresh();
        } catch (err) {
            console.error('Error probing nodes:', err);
        } finally {
            if (this.probeBtn) {
                this.probeBtn.disabled = false;
                this.probeBtn.textContent = '⚡ Probe All';
            }
        }
    }

    async onSyncMaster() {
        if (this.syncBtn) {
            this.syncBtn.disabled = true;
            this.syncBtn.textContent = '⏳ Syncing...';
        }
        try {
            const res = await fetch('/api/cluster/sync', { method: 'POST' });
            if (res.ok) {
                const data = await res.json();
                console.log('Master sync result:', data);
                await this.refresh();
            }
        } catch (err) {
            console.error('Error syncing with master:', err);
        } finally {
            if (this.syncBtn) {
                this.syncBtn.disabled = false;
                this.syncBtn.textContent = '🔄 Sync Master';
            }
        }
    }

    async onAddNodeSubmit(e) {
        e.preventDefault();
        const url = this.addUrlInput ? this.addUrlInput.value.trim() : '';
        const weight = this.addWeightInput ? parseInt(this.addWeightInput.value, 10) || 1 : 1;

        if (!url) return;

        try {
            const res = await fetch('/api/cluster/nodes', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url: url, weight: weight })
            });
            if (res.ok) {
                if (this.addUrlInput) this.addUrlInput.value = '';
                await this.refresh();
            } else {
                const err = await res.json();
                alert(`Registration failed: ${err.detail || 'Unknown error'}`);
            }
        } catch (err) {
            console.error('Error adding node:', err);
        }
    }
}

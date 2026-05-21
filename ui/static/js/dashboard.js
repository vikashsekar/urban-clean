/* Dashboard Logic for Urban Clean */

let previousCriticalBins = new Set();
async function fetchStats() {
    try {
        const [binsRes, trucksRes, plantsRes, penRes, notifRes] = await Promise.all([
            fetch('/api/bins-stats'),
            fetch('/api/vehicles-stats'),
            fetch('/api/plants-stats'),
            fetch('/api/penalties'),
            fetch('/api/notifications')
        ]);

        const bins = await binsRes.json();
        const trucks = await trucksRes.json();
        const plants = await plantsRes.json();
        const penalties = await penRes.json();
        const notifications = await notifRes.json();

        // Live logs for new critical bins
        const currentCritical = new Set(bins.filter(b => b.current_percentage > 85).map(b => b.id));
        currentCritical.forEach(id => {
            if (!previousCriticalBins.has(id)) {
                addLog(`URGENT: ${id} fill level exceeded 85%. Priority updated.`);
            }
        });
        previousCriticalBins = currentCritical;

        updateOverviewStats(bins, trucks, plants);
        updatePriorityList(bins);
        updateFleetTable(trucks);
        updatePlantsTable(plants);
        updatePenaltiesList(penalties);
        updateNotificationsList(notifications);
    } catch (error) {
        console.error("Error fetching stats:", error);
    }
}

function updateOverviewStats(bins, trucks, plants) {
    document.getElementById("stat-bins").textContent = bins.length;
    
    const activeTrucks = trucks.filter(t => t.status === 'en-route');
    document.getElementById("stat-trucks").textContent = activeTrucks.length;
    
    // Total waste processed (mock sum)
    const totalProcessed = plants.processing.reduce((acc, p) => acc + p.usage, 0) / 1000;
    document.getElementById("stat-waste").innerHTML = totalProcessed.toFixed(1) + ' <span style="font-size: 1rem;">tons</span>';
    
    // Alerts: bins with high fill level
    const criticalBins = bins.filter(b => b.current_percentage > 85).length;
    document.getElementById("stat-alerts").textContent = criticalBins;

    // Update trend texts dynamically
    const binTrend = document.querySelector("#stat-bins").nextElementSibling;
    if (binTrend) binTrend.innerHTML = `<i class="fas fa-trash"></i> Tracking ${bins.length} locations`;

    const truckTrend = document.querySelector("#stat-trucks").nextElementSibling;
    if (truckTrend) {
        const avgCap = activeTrucks.length > 0 ? (activeTrucks.reduce((sum, t) => sum + ((t.max_capacity - (t.available_capacity || 0)) / t.max_capacity), 0) / activeTrucks.length * 100) : 0;
        truckTrend.innerHTML = `${Math.round(avgCap)}% average capacity utilized`;
    }

    const alertsTrend = document.querySelector("#stat-alerts").nextElementSibling;
    if (alertsTrend) {
        if (criticalBins > 0) {
            alertsTrend.className = "card-trend trend-down";
            alertsTrend.innerHTML = "Requires attention";
        } else {
            alertsTrend.className = "card-trend trend-up";
            alertsTrend.innerHTML = "<i class='fas fa-check-circle'></i> All clear";
        }
    }
}

function updatePriorityList(bins) {
    const list = document.getElementById("priority-list");
    if (!list) return;
    
    const priorityBins = bins
        .filter(b => b.current_percentage > 70)
        .sort((a, b) => b.current_percentage - a.current_percentage)
        .slice(0, 5);

    list.innerHTML = priorityBins.map(bin => `
        <div style="padding: 1rem; background: var(--glass-bg); border-radius: 0.75rem; margin-bottom: 0.75rem; border-left: 4px solid ${bin.current_percentage > 85 ? 'var(--danger)' : 'var(--accent)'};">
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                <span style="font-weight: 600; font-size: 0.875rem;">${bin.id}</span>
                <span style="color: ${bin.current_percentage > 85 ? 'var(--danger)' : 'var(--accent)'}; font-size: 0.75rem; font-weight: 700;">${bin.current_percentage > 85 ? 'CRITICAL' : 'HIGH'}</span>
            </div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">Fill Level: ${Math.round(bin.current_percentage)}% • Type: ${bin.waste_type.join(', ')}</div>
        </div>
    `).join('');
}

function updateFleetTable(trucks) {
    const container = document.getElementById("fleet-status");
    if (!container) return;
    
    container.innerHTML = `
        <table style="width: 100%; border-collapse: collapse; font-size: 0.875rem;">
            <thead>
                <tr style="text-align: left; color: var(--text-muted); border-bottom: 1px solid var(--border);">
                    <th style="padding: 1rem 0;">ID</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Capacity</th>
                </tr>
            </thead>
            <tbody>
                ${trucks.map(t => `
                    <tr style="border-bottom: 1px solid var(--border);">
                        <td style="padding: 1rem 0;">${t.id}</td>
                        <td>${t.type}</td>
                        <td><span class="dot ${t.status === 'active' ? 'dot-green' : 'dot-amber'}"></span> ${t.status}</td>
                        <td>${Math.round((1 - (t.available_capacity !== undefined ? t.available_capacity : t.available)/(t.max_capacity !== undefined ? t.max_capacity : t.capacity)) * 100)}%</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function updatePlantsTable(plants) {
    const container = document.getElementById("plants-status");
    if (!container) return;

    const allPlants = [...plants.segregation.map(p => ({...p, type: 'Segregation'})), ...plants.processing.map(p => ({...p, type: 'Processing'}))];
    
    container.innerHTML = `
        <table style="width: 100%; border-collapse: collapse; font-size: 0.875rem;">
            <thead>
                <tr style="text-align: left; color: var(--text-muted); border-bottom: 1px solid var(--border);">
                    <th style="padding: 1rem 0;">Plant ID</th>
                    <th>Type</th>
                    <th>Usage</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
                ${allPlants.map(p => `
                    <tr style="border-bottom: 1px solid var(--border);">
                        <td style="padding: 1rem 0;">${p.id}</td>
                        <td>${p.type}</td>
                        <td>${Math.round((p.usage/p.capacity) * 100)}%</td>
                        <td><span class="dot ${p.status === 'working' ? 'dot-green' : 'dot-red'}"></span> ${p.status}</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function updatePenaltiesList(penalties) {
    const list = document.getElementById("penalties-list");
    if (!list) return;
    
    if (penalties.length === 0) {
        list.innerHTML = '<div style="color: var(--text-muted); text-align: center; padding: 2rem;">No active penalties.</div>';
        return;
    }

    list.innerHTML = penalties.map(p => `
        <div style="padding: 1rem; background: var(--glass-bg); border-radius: 0.75rem; border-left: 4px solid var(--danger);">
            <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                <span style="font-weight: 600; font-size: 0.875rem;">${p.type}</span>
                <span style="color: var(--danger); font-size: 0.875rem; font-weight: 700;">${p.amount}</span>
            </div>
            <div style="font-size: 0.75rem; color: var(--text-muted);">Source: ${p.source} • Status: ${p.status}</div>
        </div>
    `).join('');
}

function updateNotificationsList(notifications) {
    const list = document.getElementById("notifications-list");
    if (!list) return;
    
    if (notifications.length === 0) {
        list.innerHTML = '<div style="color: var(--text-muted); text-align: center; padding: 2rem;">No new notifications.</div>';
        return;
    }

    list.innerHTML = notifications.map(n => {
        let color = 'var(--primary)';
        if (n.type === 'warning') color = 'var(--accent)';
        if (n.type === 'danger') color = 'var(--danger)';
        if (n.type === 'info') color = 'var(--secondary)';
        
        return `
        <div style="padding: 0.75rem 1rem; background: var(--glass-bg); border-radius: 0.75rem; display: flex; gap: 1rem; align-items: center; margin-bottom: 0.5rem;">
            <div style="width: 8px; height: 8px; border-radius: 50%; background: ${color}; box-shadow: 0 0 8px ${color}; flex-shrink: 0;"></div>
            <div style="font-size: 0.875rem; color: var(--text-main);">${n.message}</div>
        </div>
        `;
    }).join('');
}

function simulateCheckup() {
    addLog("Initiating manual bin checkup protocol...");
    setTimeout(() => {
        addLog("Sensors recalibrated. Data synchronized.");
    }, 1500);
}

function rerouteTrucks() {
    addLog("Rerouting fleet to optimize high-priority zones.");
    fetchStats();
}

function requestEmergency() {
    const binId = "BIN-" + Math.floor(Math.random() * 90000 + 10000);
    addLog(`URGENT: Emergency clearance requested for zone near ${binId}. Prioritizing dispatch...`);
}

function addLog(msg) {
    const logs = document.getElementById("logs");
    if (logs) {
        const time = new Date().toLocaleTimeString([], { hour12: false });
        logs.innerHTML = `[${time}] ${msg}<br>${logs.innerHTML}`;
    }
}

document.addEventListener("DOMContentLoaded", () => {
    const logsEl = document.getElementById("logs");
    if (logsEl) logsEl.innerHTML = '';
    fetchStats();
    setInterval(fetchStats, 5000);
    addLog("Command Center initialized. System online.");
});

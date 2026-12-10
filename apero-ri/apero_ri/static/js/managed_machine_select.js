'use strict';
document.addEventListener('DOMContentLoaded', async () => {
    const select = document.getElementById('dbTunnelSshHost') || document.getElementById('aqsSshHost');
    if (!select) return;
    try {
        const prefix = window.location.pathname.split('/admin_portal')[0];
        const response = await fetch(prefix + '/api/admin/ssh/options');
        const data = await response.json();
        if (!response.ok || !data.ok) throw new Error(data.error);
        const selected = select.value;
        select.replaceChildren(new Option('-', ''));
        for (const machine of data.machines) select.add(new Option(machine.name, machine.alias));
        select.value = selected;
    } catch (error) {
        select.disabled = true;
        select.title = String(error);
    }
});
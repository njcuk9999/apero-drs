'use strict';
(() => {
    const config = window.managedMountsConfig;
    const element = id => document.getElementById(id);
    let original = '';
    async function api(url, body) {
        const response = await fetch(url, body === undefined ? {} : {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body)
        });
        const data = await response.json();
        if (!response.ok || data.ok === false || data.success === false) throw new Error(data.error || response.statusText);
        return data;
    }
    function report(error) { element('mmMessage').textContent = error.message || String(error); }
    function action(label, icon, callback) {
        const button = document.createElement('button'); button.className = 'ari-btn ari-btn--secondary';
        const glyph = document.createElement('i'); glyph.className = 'fa-solid ' + icon;
        button.append(glyph, document.createTextNode(' ' + label));
        button.addEventListener('click', async () => {
            try { await callback(); } catch (error) { report(error); }
        });
        return button;
    }
    async function refresh() {
        const data = await api(config.status);
        const table = element('mmMounts'); table.replaceChildren();
        for (const mount of data.mounts) {
            const row = document.createElement('tr'); row.className = 'ot-row';
            const host = mount.ssh_config_host || mount.remote_host;
            for (const value of [mount.name, host, mount.remote_path, mount.local_mount || '-',
                mount.status.mounted ? 'Mounted' : 'Not mounted']) {
                const cell = document.createElement('td'); cell.className = 'ot-cell';
                cell.textContent = value; row.append(cell);
            }
            const actions = document.createElement('td'); actions.className = 'ot-cell';
            actions.append(action('Edit / link machine', 'fa-pen', () => {
                original = mount.name; element('mmName').value = mount.name;
                element('mmMachine').value = mount.ssh_config_host || '';
                element('mmRemote').value = mount.remote_path;
                element('mmLocal').value = mount.local_mount || '';
            }));
            if (mount.mount_command && mount.local_mount) actions.append(action('Copy mount command', 'fa-copy', async () => {
                element('mmCommand').textContent = mount.mount_command;
                await navigator.clipboard.writeText(mount.mount_command);
            }));
            actions.append(action('Unmount', 'fa-eject', async () => {
                await api(config.unmount.replace('__NAME__', encodeURIComponent(mount.name)), {}); await refresh();
            }));
            actions.append(action('Delete', 'fa-trash', async () => {
                if (!window.confirm('Delete mount ' + mount.name + '?')) return;
                await api(config.remove.replace('__NAME__', encodeURIComponent(mount.name)), {}); await refresh();
            }));
            row.append(actions); table.append(row);
        }
    }
    element('mmForm').addEventListener('reset', () => { original = ''; });
    element('mmForm').addEventListener('submit', async event => {
        event.preventDefault();
        const mount = {name: element('mmName').value, ssh_config_host: element('mmMachine').value,
            connection_mode: 'ssh_config_host', network_mode: 'standard', manual_mode: true,
            remote_path: element('mmRemote').value, local_mount: element('mmLocal').value};
        try {
            const url = original ? config.update.replace('__NAME__', encodeURIComponent(original)) : config.add;
            await api(url, mount); element('mmForm').reset(); await refresh();
        } catch (error) { report(error); }
    });
    element('mmRefresh').addEventListener('click', () => refresh().catch(report));
    async function init() {
        const options = await api(config.options);
        element('mmMachine').replaceChildren(new Option('-', ''));
        for (const machine of options.machines) element('mmMachine').add(new Option(machine.name, machine.alias));
        await refresh();
    }
    init().catch(report);
})();
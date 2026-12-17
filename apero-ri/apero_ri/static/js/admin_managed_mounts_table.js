'use strict';
(() => {
    const config = window.managedMountsConfig;
    const element = id => document.getElementById(id);
    let original = '';
    let mounts = [];

    async function api(url, body) {
        const response = await fetch(url, body === undefined ? {} : {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body)
        });
        const raw = await response.text();
        let data;
        try { data = JSON.parse(raw); }
        catch (_) {
            throw new Error('ARI returned HTTP ' + response.status
                            + ' instead of JSON.');
        }
        if (!response.ok || data.ok === false || data.success === false) {
            throw new Error(data.error || response.statusText);
        }
        return data;
    }

    function report(error) {
        element('mmMessage').textContent = error.message || String(error);
    }

    function setTableBusy(table, columns, replace = false) {
        if (!replace && table.children.length) return;
        table.innerHTML = '<tr><td class="ot-cell asc-table-state" colspan="'
            + columns + '"><i class="fa-solid fa-spinner fa-spin"></i> '
            + 'Loading mount health...</td></tr>';
    }

    function setTableError(table, columns, message) {
        table.innerHTML = '<tr><td class="ot-cell asc-table-state '
            + 'asc-table-state--error" colspan="' + columns + '">'
            + '<i class="fa-solid fa-circle-exclamation"></i> '
            + 'Could not load mounts: ' + document.createTextNode(message).textContent
            + '</td></tr>';
    }

    function cell(row, value) {
        const node = document.createElement('td');
        node.className = 'ot-cell';
        node.append(value);
        row.append(node);
        return node;
    }

    function badge(value, tone) {
        const node = document.createElement('span');
        node.className = 'asc-badge asc-badge--' + tone;
        node.textContent = value;
        return node;
    }

    function action(label, icon, callback, primary = false) {
        const button = document.createElement('button');
        button.className = 'ari-btn ari-btn--secondary asc-icon-action';
        if (primary) button.classList.add('asc-icon-action--primary');
        button.title = label;
        button.setAttribute('aria-label', label);
        button.type = 'button';
        const glyph = document.createElement('i');
        glyph.className = 'fa-solid ' + icon;
        button.append(glyph);
        button.addEventListener('click', async event => {
            event.stopPropagation();
            try { await callback(); } catch (error) { report(error); }
        });
        return button;
    }

    function health(mount) {
        const status = mount.status || {};
        if (!status.ok) return {label: 'Unknown', tone: 'unknown'};
        if (status.mounted && status.responsive) {
            return {label: 'Mounted + responsive', tone: 'ok'};
        }
        if (status.mounted) {
            return {label: status.auth_stale ? 'Stale mount'
                                            : 'Mounted / unresponsive',
                    tone: 'warn'};
        }
        return {label: 'Not mounted', tone: 'idle'};
    }

    function url(pattern, name) {
        return pattern.replace('__NAME__', encodeURIComponent(name));
    }

    function openEditor(mount) {
        element('mmFormSource').hidden = false;
        original = mount ? mount.name : '';
        element('mmEditorTitle').textContent = mount
            ? 'Edit mount: ' + mount.name : 'Add mount';
        element('mmName').value = mount ? mount.name : '';
        element('mmMachine').value = mount
            ? (mount.ssh_config_host || '') : '';
        element('mmRemote').value = mount ? mount.remote_path : '';
        element('mmLocal').value = mount ? (mount.local_mount || '') : '';
        element('mmEditor').showModal();
    }

    async function showCommand(mount) {
        const result = await api(url(config.mount, mount.name), {});
        element('mmCommand').textContent = result.command
            || result.mount_command || mount.mount_command
            || 'No command was returned.';
        element('mmCommandDialog').showModal();
    }

    async function showLog(mount) {
        const data = await api(url(config.log, mount.name));
        element('mmLogTitle').textContent = 'Mount log: ' + mount.name;
        element('mmLog').textContent = (data.log || []).join('\n')
            || 'No saved mount log.';
        element('mmLogDialog').showModal();
    }

    async function refresh() {
        const data = await api(config.status);
        mounts = data.mounts || [];
        const table = element('mmMounts');
        table.replaceChildren();
        let mounted = 0;
        let responsive = 0;
        let stale = 0;
        for (const mount of mounts) {
            const state = health(mount);
            const status = mount.status || {};
            if (status.mounted) mounted += 1;
            if (status.responsive) responsive += 1;
            if (status.auth_stale) stale += 1;
            const row = document.createElement('tr');
            row.className = 'ot-row';
            cell(row, mount.name || '-');
            cell(row, mount.ssh_config_host || mount.remote_host || '-');
            const paths = document.createElement('div');
            paths.className = 'asc-paths';
            const remote = document.createElement('span');
            remote.textContent = 'Remote: ' + (mount.remote_path || '-');
            const local = document.createElement('small');
            local.textContent = 'ARI: ' + (mount.local_mount || 'not set');
            paths.append(remote, local);
            cell(row, paths);
            cell(row, badge(state.label, state.tone));
            cell(row, status.warning || status.error
                || (status.mounted ? 'No issue reported'
                                  : 'Mount is not active'));
            const actions = cell(row, document.createDocumentFragment());
            actions.append(action('Edit mount', 'fa-pen',
                                  () => openEditor(mount)));
            actions.append(action('Show mount command', 'fa-terminal',
                                  () => showCommand(mount), true));
            actions.append(action('Show log', 'fa-file-lines',
                                  () => showLog(mount)));
            if (status.mounted) {
                const label = status.auth_stale
                    ? 'Lazy unmount stale mount' : 'Unmount';
                actions.append(action(label, 'fa-eject', async () => {
                    const endpoint = status.auth_stale
                        ? config.lazy : config.unmount;
                    await api(url(endpoint, mount.name), {});
                    await refresh();
                }));
            }
            actions.append(action('Delete mount', 'fa-trash', async () => {
                if (!window.confirm('Delete mount ' + mount.name + '?')) return;
                await api(url(config.remove, mount.name), {});
                await refresh();
            }));
            table.append(row);
        }
        const count = String(mounts.length) + ' mount'
            + (mounts.length === 1 ? '' : 's');
        element('mmCount').textContent = count;
        element('mmHealth').replaceChildren(
            badge(String(mounted) + ' mounted', mounted ? 'ok' : 'idle'),
            badge(String(responsive) + ' responsive',
                  responsive === mounted && mounted ? 'ok' : 'warn'),
            badge(String(stale) + ' stale', stale ? 'warn' : 'ok'));
    }

    element('mmForm').addEventListener('submit', async event => {
        event.preventDefault();
        const mount = {
            name: element('mmName').value,
            ssh_config_host: element('mmMachine').value,
            connection_mode: 'ssh_config_host', network_mode: 'standard',
            manual_mode: true,
            remote_path: element('mmRemote').value,
            local_mount: element('mmLocal').value
        };
        try {
            const endpoint = original ? url(config.update, original)
                                      : config.add;
            await api(endpoint, mount);
            element('mmEditor').close();
            await refresh();
        } catch (error) { report(error); }
    });

    element('mmAdd').addEventListener('click', () => openEditor(null));
    element('mmEditorClose').addEventListener('click',
                                                 () => element('mmEditor').close());
    element('mmCancel').addEventListener('click',
                                           () => element('mmEditor').close());
    element('mmRefresh').addEventListener('click',
                                           () => refresh().catch(report));
    element('mmCopyCommand').addEventListener(
        'click', () => navigator.clipboard.writeText(
            element('mmCommand').textContent));
    document.querySelectorAll('[data-mm-close]').forEach(node => {
        node.addEventListener('click',
                              () => element(node.dataset.mmClose).close());
    });

    async function init() {
        element('mmEditorBody').append(element('mmFormSource'));
        const options = await api(config.options);
        element('mmMachine').replaceChildren(new Option('Select tested machine',
                                                        ''));
        for (const machine of options.machines) {
            element('mmMachine').add(new Option(machine.name, machine.alias));
        }
        await refresh();
        window.setInterval(() => refresh().catch(report), 30000);
    }

    init().catch(report);
})();

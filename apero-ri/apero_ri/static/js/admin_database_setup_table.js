'use strict';
(() => {
    const element = id => document.getElementById(id);

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>'"]/g, character => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;',
            '"': '&quot;'
        })[character]);
    }

    function iconAction(label, icon, onclick, primary = false) {
        const extra = primary ? ' asc-icon-action--primary' : '';
        return '<button class="ari-btn ari-btn--secondary asc-icon-action'
            + extra + '" title="' + escapeHtml(label)
            + '" aria-label="' + escapeHtml(label)
            + '" type="button" onclick="' + onclick
            + '"><i class="fa-solid ' + icon + '"></i></button>';
    }

    function statusBadge(label, tone) {
        return '<span class="asc-badge asc-badge--' + tone + '">'
            + escapeHtml(label) + '</span>';
    }

    function tableState(id, columns, loading, message = '') {
        const body = element(id);
        if (!body || (!loading && !message)) return;
        if (!loading && body.children.length) return;
        body.innerHTML = '<tr><td class="ot-cell asc-table-state '
            + (!loading ? 'asc-table-state--error ' : '')
            + '" colspan="' + columns + '">'
            + '<i class="fa-solid fa-' + (loading
                ? 'spinner fa-spin' : 'circle-exclamation') + '"></i> '
            + escapeHtml(message || 'Loading...') + '</td></tr>';
    }

    function tableShell(id, headings) {
        const old = element(id);
        const wrap = document.createElement('div');
        wrap.className = 'ot-table-wrap';
        const table = document.createElement('table');
        table.className = 'ot-table asc-table';
        table.innerHTML = '<thead><tr class="ot-header-row">'
            + headings.map(title => '<th class="ot-th">'
                + escapeHtml(title) + '</th>').join('')
            + '</tr></thead><tbody id="' + id + '"><tr><td '
            + 'class="ot-cell asc-table-state" colspan="'
            + headings.length + '"><i class="fa-solid fa-spinner '
            + 'fa-spin"></i> Loading...</td></tr></tbody>';
        wrap.append(table);
        old.replaceWith(wrap);
    }

    function openEditor(kind, index) {
        if (kind === 'local') dbLocalEdit(index);
        else dbTunnelEdit(index);
        element('db' + kind + 'Editor').showModal();
    }

    function addEditor(kind) {
        if (kind === 'local') dbLocalResetForm();
        else dbTunnelResetForm();
        const dialog = element('db' + kind + 'Editor');
        dialog.showModal();
    }

    function moveEditor(kind, section, title) {
        const dialog = document.createElement('dialog');
        dialog.id = 'db' + kind + 'Editor';
        dialog.className = 'asc-dialog';
        dialog.setAttribute('aria-labelledby', 'db' + kind + 'EditorTitle');
        dialog.innerHTML = '<div class="asc-dialog-head"><h2 id="db'
            + kind + 'EditorTitle">' + escapeHtml(title)
            + '</h2><button class="ari-btn" type="button" '
            + 'aria-label="Close"><i class="fa-solid fa-xmark"></i>'
            + '</button></div>';
        dialog.querySelector('button').addEventListener(
            'click', () => dialog.close());
        section.querySelector('.ari-ae-section-title').remove();
        dialog.append(section);
        document.body.append(dialog);
    }

    window.dbOpenLocalEditor = index => openEditor('Local', index);
    window.dbOpenTunnelEditor = index => openEditor('Tunnel', index);
    window.dbAddLocalDefinition = () => addEditor('Local');
    window.dbAddTunnelDefinition = () => addEditor('Tunnel');

    const localRender = window.renderDbLocalRows;
    window.renderDbLocalRows = function renderManagedLocalRows() {
        const body = element('dbLocalList');
        if (!body) return;
        if (!dbLocalRows.length) {
            body.innerHTML = '<tr><td class="ot-cell asc-empty" '
                + 'colspan="6">No local database definitions saved.'
                + '</td></tr>';
            return;
        }
        body.innerHTML = dbLocalRows.map((row, index) => {
            const endpoint = escapeHtml((row.DATABASE_HOST || '') + ':'
                + (row.DATABASE_PORT || ''));
            const tested = row.DATABASE_USERNAME && row.DATABASE_NAME;
            return '<tr class="ot-row">'
                + '<td class="ot-cell"><strong>' + escapeHtml(row.name)
                + '</strong><br><small>' + escapeHtml(row.notes || '')
                + '</small></td>'
                + '<td class="ot-cell">' + escapeHtml(row.DATABASE_MODE || '')
                + '</td><td class="ot-cell">' + endpoint + '</td>'
                + '<td class="ot-cell">' + statusBadge(
                    tested ? 'Test details saved' : 'Not tested',
                    tested ? 'ok' : 'idle') + '</td>'
                + '<td class="ot-cell">' + escapeHtml(row.DATABASE_NAME
                    || 'Test database not saved') + '</td>'
                + '<td class="ot-cell">'
                + iconAction('Edit local database', 'fa-pen',
                             'dbOpenLocalEditor(' + index + ')')
                + iconAction('Test local database', 'fa-plug',
                             'dbLocalTestSaved(' + index + ')', true)
                + iconAction('Delete local database', 'fa-trash',
                             'dbLocalDelete(' + index + ')')
                + '</td></tr>';
        }).join('');
    };

    const tunnelRender = window.renderDbTunnelRows;
    window.renderDbTunnelRows = function renderManagedTunnelRows() {
        const body = element('dbTunnelList');
        if (!body) return;
        if (!dbTunnelRows.length) {
            body.innerHTML = '<tr><td class="ot-cell asc-empty" '
                + 'colspan="7">No DB tunnel definitions saved.'
                + '</td></tr>';
            return;
        }
        body.innerHTML = dbTunnelRows.map((row, index) => {
            const status = row.status || {};
            const enabled = row.enabled !== false;
            const active = !!status.active;
            const tone = !enabled ? 'idle' : active
                ? (status.local_port_open ? 'ok' : 'warn') : 'warn';
            const healthLabel = !enabled ? 'Disabled'
                : active ? 'Tunnel active' : 'Inactive';
            const def = row.definition || {};
            const issue = row.error || row.config_error || (!active && enabled
                ? 'Tunnel is not active on this ARI server.' : '');
            return '<tr class="ot-row">'
                + '<td class="ot-cell"><strong>' + escapeHtml(row.name)
                + '</strong><br><small>' + escapeHtml(def.notes || '')
                + '</small></td>'
                + '<td class="ot-cell"><span class="asc-machine">'
                + escapeHtml(status.ssh_host || def.ssh_config_host || '')
                + '</span><small>' + escapeHtml(row.ssh_mode || 'apero')
                + '</small></td>'
                + '<td class="ot-cell">' + escapeHtml(status.remote_host || '')
                + ':' + escapeHtml(status.remote_port || '') + '<br><small>'
                + 'Local: 127.0.0.1:' + escapeHtml(status.local_port || '')
                + '</small></td>'
                + '<td class="ot-cell">' + statusBadge(healthLabel, tone)
                + '<br><small>control: ' + (status.control_alive
                    ? 'alive' : 'not alive') + '</small></td>'
                + '<td class="ot-cell">' + escapeHtml(row.DB_NAME_TEST
                    || row.DATABASE_NAME || 'No test database') + '</td>'
                + '<td class="ot-cell">' + escapeHtml(issue || 'No issue')
                + '</td><td class="ot-cell">'
                + iconAction('Edit tunnel', 'fa-pen',
                             'dbOpenTunnelEditor(' + index + ')')
                + iconAction('Start or verify tunnel', 'fa-play',
                             'dbTunnelEnsure(' + index + ')', true)
                + iconAction('Test database', 'fa-plug',
                             'dbTunnelTestSaved(' + index + ')')
                + iconAction('Interactive authentication', 'fa-terminal',
                             'dbTunnelInteractive(' + index + ')')
                + iconAction('Copy tunnel command', 'fa-copy',
                             'dbTunnelShowCommand(' + index + ')')
                + iconAction('Show verbose log', 'fa-file-lines',
                             'dbTunnelShowVerboseLog(' + index + ')')
                + iconAction('Close tunnel', 'fa-power-off',
                             'dbTunnelCloseOne(' + index + ')')
                + iconAction('Delete tunnel', 'fa-trash',
                             'dbTunnelDelete(' + index + ')')
                + '</td></tr>';
        }).join('');
    };

    tableShell('dbLocalList', ['Definition', 'Mode', 'Endpoint',
                               'Test', 'Database', 'Actions']);
    tableShell('dbTunnelList', ['Tunnel', 'SSH machine', 'Forward',
                                'Health', 'Database', 'Last issue', 'Actions']);
    tableState('dbLocalList', 6, true, 'Loading local databases...');
    tableState('dbTunnelList', 7, true, 'Loading DB tunnel health...');

    const originalLocalRefresh = window.dbLocalRefresh;
    window.dbLocalRefresh = async function managedLocalRefresh() {
        if (!dbLocalRows.length) {
            tableState('dbLocalList', 6, true,
                       'Refreshing local databases...');
        }
        try { return await originalLocalRefresh(); }
        catch (error) {
            if (!dbLocalRows.length) {
                tableState('dbLocalList', 6, false,
                           'Could not load local databases: '
                           + error.message);
            }
            dbSetMsg(error.message, false);
        }
    };
    const originalTunnelRefresh = window.dbTunnelRefresh;
    window.dbTunnelRefresh = async function managedTunnelRefresh() {
        if (!dbTunnelRows.length) {
            tableState('dbTunnelList', 7, true,
                       'Checking SSH tunnel and local-port health...');
        }
        try { return await originalTunnelRefresh(); }
        catch (error) {
            if (!dbTunnelRows.length) {
                tableState('dbTunnelList', 7, false,
                           'Could not load tunnel health: ' + error.message);
            }
            dbSetMsg(error.message, false);
        }
    };

    const localSection = element('dbLocalName').closest('.ari-ae-section');
    const tunnelSection = element('dbTunnelName').closest('.ari-ae-section');
    if (localSection) moveEditor('Local', localSection, 'Local database');
    if (tunnelSection) moveEditor('Tunnel', tunnelSection, 'DB SSH tunnel');

    const tabActions = document.createElement('div');
    tabActions.className = 'asc-add-actions';
    tabActions.innerHTML = '<button class="ari-btn ari-btn--primary" '
        + 'type="button" onclick="dbAddLocalDefinition()">'
        + '<i class="fa-solid fa-plus"></i> Add local database</button>'
        + '<button class="ari-btn ari-btn--primary" '
        + 'type="button" onclick="dbAddTunnelDefinition()">'
        + '<i class="fa-solid fa-plus"></i> Add SSH tunnel</button>'
        + '<a class="ari-btn" href="' + DB_SETUP_CFG.manageSshUrl + '">'
        + '<i class="fa-solid fa-server"></i> Manage SSH machines</a>';
    const tabs = document.querySelector('#db-tab-local').parentElement;
    tabs.after(tabActions);

    const originalLocalSave = window.dbLocalSaveDefinition;
    window.dbLocalSaveDefinition = async function() {
        await originalLocalSave();
        if (!element('dbSetupMsg').classList.contains('ari-ae-save-msg--err')) {
            element('dbLocalEditor').close();
        }
    };
    const originalTunnelSave = window.dbTunnelSaveDefinition;
    window.dbTunnelSaveDefinition = async function() {
        await originalTunnelSave();
        if (!element('dbSetupMsg').classList.contains('ari-ae-save-msg--err')) {
            element('dbTunnelEditor').close();
        }
    };

    void localRender;
    void tunnelRender;
})();

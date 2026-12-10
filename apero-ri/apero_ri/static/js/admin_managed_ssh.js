'use strict';
(() => {
    const element = id => document.getElementById(id);
    const base = window.managedSshUrl.replace(/list$/, '');
    let rows = [], selected = '', token = '', timer = null, previewName = '';
    let ui = {};
    const text = key => ui[key] || key;
    let helpTarget = null;
    function hideHelp() {
        element('msTooltip').hidden = true;
        if (helpTarget) helpTarget.removeAttribute('aria-describedby');
        helpTarget = null;
    }
    function showHelp(event) {
        const target = event.target.closest('[data-ms-help]');
        if (!target) return;
        hideHelp(); helpTarget = target;
        const tooltip = element('msTooltip');
        (target.closest('dialog') || document.body).append(tooltip);
        tooltip.textContent = target.dataset.msHelp; tooltip.hidden = false;
        target.setAttribute('aria-describedby', 'msTooltip');
        const box = target.getBoundingClientRect();
        tooltip.style.left = Math.max(12, Math.min(box.left, innerWidth - tooltip.offsetWidth - 12)) + 'px';
        tooltip.style.top = (box.bottom + tooltip.offsetHeight + 12 < innerHeight ? box.bottom + 6 : Math.max(12, box.top - tooltip.offsetHeight - 6)) + 'px';
    }
    document.addEventListener('pointerover', showHelp);
    document.addEventListener('focusin', showHelp);
    document.addEventListener('click', showHelp);
    document.addEventListener('pointerout', event => {
        if (helpTarget && document.activeElement !== helpTarget && !helpTarget.contains(event.relatedTarget)) hideHelp();
    });
    document.addEventListener('focusout', hideHelp);
    document.addEventListener('keydown', event => { if (event.key === 'Escape') hideHelp(); });
    function repositionHelp() {
        if (helpTarget && document.activeElement === helpTarget) showHelp({target: helpTarget});
        else hideHelp();
    }
    document.addEventListener('scroll', repositionHelp, true);
    window.addEventListener('resize', repositionHelp);
    async function api(action, body) {
        const options = body === undefined ? {} : {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body)
        };
        const response = await fetch(base + action, options);
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error(result.message || result.error || response.statusText);
        return result;
    }
    function report(error) {
        const dialog = Array.from(document.querySelectorAll('dialog[open]')).pop();
        const target = dialog && dialog.querySelector('[data-ms-message]');
        (target || element('msMessage')).textContent = error.message || String(error);
    }
    function openDialog(id) {
        hideHelp();
        const dialog = element(id);
        dialog.querySelectorAll('[data-ms-message]').forEach(node => { node.textContent = ''; });
        if (!dialog.open) dialog.showModal();
        dialog.scrollTop = 0;
    }
    function button(label, icon, action) {
        const node = document.createElement('button');
        node.type = 'button'; node.className = 'ari-btn ari-btn--secondary';
        const glyph = document.createElement('i'); glyph.className = 'fa-solid ' + icon;
        node.append(glyph, document.createTextNode(' ' + label));
        node.addEventListener('click', async () => {
            node.disabled = true; element('msMessage').textContent = '';
            try { await action(); } catch (error) { report(error); }
            finally { node.disabled = false; }
        });
        return node;
    }
    function status(machine) {
        if (!machine.key_valid) return text('NEEDS_KEY');
        if (!machine.last_test) return text('NOT_TESTED');
        return text(machine.last_test.ok ? 'PASSED' : 'FAILED') + ': ' + machine.last_test.timestamp;
    }
    function toolButton(label, icon, action) {
        const node = button('', icon, action);
        node.classList.add('ms-icon-action');
        node.title = label; node.setAttribute('aria-label', label);
        return node;
    }
    function showLog(machine) {
        const result = machine.last_test;
        const lines = [text('SERVER') + ': ' + machine.server,
            machine.name + ': ' + machine.remote_account + ':' + machine.port,
            status(machine), ''];
        for (const step of (result && result.steps) || []) {
            lines.push('[' + step.machine + ' / ' + step.stage + '] ' + text(step.ok ? 'PASSED' : 'FAILED'));
            if (step.command) lines.push('$ ' + step.command);
            if (step.returncode !== undefined) lines.push(text('EXIT') + ': ' + step.returncode);
            if (step.output) lines.push(ui[step.output] || step.output);
            lines.push('');
        }
        element('msLogTitle').textContent = text('VERBOSE_LOG') + ': ' + machine.name;
        element('msLogText').textContent = lines.join('\n');
        element('msLogDialog').showModal();
    }
    async function refresh() {
        const result = await api('list'); rows = result.machines; ui = result.ui;
        element('msServer').textContent = text('SERVER') + ': ' + result.server;
        const body = element('msMachines'); body.replaceChildren();
        for (const machine of rows) {
            const row = document.createElement('tr'); row.className = 'ot-row';
            for (const value of [machine.name, machine.remote_account + ':' + machine.port,
                                 machine.jump || '-']) {
                const cell = document.createElement('td'); cell.className = 'ot-cell';
                cell.textContent = value; row.append(cell);
            }
            const state = document.createElement('td'); state.className = 'ot-cell';
            if (machine.last_test) {
                const link = button(status(machine), 'fa-file-lines', () => showLog(machine));
                link.classList.add('ms-status-link'); link.title = text('VERBOSE_LOG');
                state.append(link);
            } else state.textContent = status(machine);
            row.append(state);
            const usage = document.createElement('td'); usage.className = 'ot-cell';
            const badges = document.createElement('div'); badges.className = 'ms-usage';
            for (const [kind, letter, label] of [['mount', 'M', 'MOUNTS'], ['database', 'D', 'DATABASES'], ['queue', 'Q', 'QUEUES']]) {
                const used = result.consumers.filter(consumer => consumer.kind === kind && consumer.host === machine.alias);
                if (!used.length) continue;
                const badge = document.createElement('a');
                badge.className = 'ms-usage-badge ms-usage-badge--' + kind;
                badge.href = window.managedSshLinks[kind]; badge.textContent = letter;
                badge.title = text(label) + ': ' + used.map(consumer => consumer.name).join(', ');
                badge.setAttribute('aria-label', badge.title); badges.append(badge);
            }
            usage.append(badges.childElementCount ? badges : document.createTextNode('-'));
            row.append(usage);
            const actions = document.createElement('td'); actions.className = 'ot-cell ms-row-actions';
            actions.append(toolButton(text('EDIT'), 'fa-pen', () => edit(machine)),
                           toolButton(text('SETUP'), 'fa-key', () => setup(machine.name)),
                           toolButton(text('TEST'), 'fa-stethoscope', () => test(machine.name)));
            actions.append(toolButton(text('DELETE'), 'fa-trash', async () => {
                if (!window.confirm(text('DELETE') + ': ' + machine.name + '?')) return;
                await api('delete', {name: machine.name});
                if (selected === machine.name) selected = '';
                await refresh();
            }));
            row.append(actions); body.append(row);
        }
        const current = element('msJump').value;
        element('msJump').replaceChildren(new Option('-', ''));
        for (const machine of rows) element('msJump').add(new Option(machine.name, machine.name));
        element('msJump').value = current;
        if (selected) showSetup();
    }
    function edit(machine) {
        element('msName').value = machine.name; element('msHost').value = machine.hostname;
        element('msUser').value = machine.user; element('msPort').value = machine.port;
        element('msJump').value = machine.jump; element('msMultiplex').checked = machine.multiplex;
        element('msName').readOnly = true;
        element('msMachineTitle').textContent = text('EDIT') + ': ' + machine.name;
        openDialog('msMachineDialog');
    }
    async function setup(name) {
        selected = name; showSetup();
        element('msServerKeyPath').value = ''; element('msKeyFile').value = '';
        element('msServerKeySelect').replaceChildren(new Option('-', ''));
        openDialog('msSetup');
        await loadServerKeys();
    }
    function showSetup() {
        const machine = rows.find(row => row.name === selected);
        if (!machine) return;
        element('msSelected').textContent = selected;
        element('msSetupDestination').textContent = machine.remote_account + ':' + machine.port;
        element('msOriginIdentity').textContent = machine.local_user + '@' + machine.server;
        element('msKeyLocation').textContent = machine.key_path;
        element('msSetupStatus').textContent = status(machine);
        element('msSetupStatus').dataset.state = !machine.key_valid || !machine.last_test ? 'pending' : machine.last_test.ok ? 'passed' : 'failed';
        element('msKeyStatus').textContent = text(machine.key_valid ? 'KEY_READY' : machine.key_exists ? 'KEY_INVALID' : 'NEEDS_KEY');
        const notice = element('msJumpNotice'); notice.replaceChildren();
        if (machine.jump) notice.append(button(text('JUMP_FIRST') + ': ' + machine.jump, 'fa-route', () => setup(machine.jump)));
        const keys = element('msKeyActions'); keys.replaceChildren();
        if (!machine.key_exists) keys.append(button(text('GENERATE'), 'fa-key', async () => {
            await api('generate', {name: selected}); await refresh();
        }));
        element('msTrustActions').replaceChildren(); element('msAuthorizeActions').replaceChildren();
        element('msMasterActions').replaceChildren();
        element('msMfaDetails').hidden = !machine.multiplex;
        for (const [action, label, icon] of [
            ['trust', text('TRUST'), 'fa-fingerprint'],
            ['authorize', text('AUTHORIZE'), 'fa-user-shield'],
            ['master', text('MASTER'), 'fa-terminal']]) {
            if (action !== 'master' || machine.multiplex)
                element(action === 'trust' ? 'msTrustActions' : action === 'master' ? 'msMasterActions' : 'msAuthorizeActions').append(button(label, icon, () => interactive(action)));
        }
        const actions = element('msTestActions'); actions.replaceChildren();
        actions.append(button(text('TEST_BATCH'), 'fa-stethoscope', () => test(selected)));
        if (machine.last_test) actions.append(button(text('VERBOSE_LOG'), 'fa-file-lines', () => showLog(machine)));
        element('msRemoteTitle').textContent = text('REMOTE') + ' ' + machine.remote_account;
        element('msRemote').textContent = machine.remote_commands || text('KEY_FIRST');
        element('msLocal').textContent = machine.local_test;
        element('msDiagnostics').textContent = machine.last_test ? JSON.stringify(machine.last_test, null, 2) : text('NOT_TESTED');
    }
    async function test(name) {
        element('msMessage').textContent = text('TESTING') + ' ' + name + '...';
        await api('test', {name}); selected = name; await refresh();
        const machine = rows.find(row => row.name === name);
        element('msMessage').textContent = status(machine);
        if (machine.last_test && !machine.last_test.ok) showLog(machine);
    }
    async function close() {
        clearTimeout(timer);
        if (token) await api('close', {token});
        token = ''; element('msInput').value = ''; element('msTerminalPanel').close();
        await refresh();
    }
    async function poll() {
        if (!token) return;
        try {
            const result = await api('poll', {token});
            element('msTerminal').textContent += result.output || '';
            element('msTerminal').scrollTop = element('msTerminal').scrollHeight;
            if (result.finished) {
                element('msTerminal').textContent += '\n' + text('EXIT') + ': ' + result.exit_code;
                if (result.exit_code === 0) element('msTerminal').textContent += '\n' + text('INTERACTIVE_DONE');
                element('msInput').disabled = true;
            } else timer = setTimeout(poll, 800);
        } catch (error) { report(error); }
    }
    async function interactive(action) {
        if (token) await close();
        const machine = rows.find(row => row.name === selected);
        element('msTerminalContext').textContent = text(action === 'trust' ? 'TRUST' : action === 'authorize' ? 'AUTHORIZE' : 'MASTER') + '\n' + machine.local_user + '@' + machine.server + ' → ' + machine.remote_account + ':' + machine.port;
        const result = await api(action, {name: selected}); token = result.token;
        openDialog('msTerminalPanel'); element('msTerminal').textContent = '';
        element('msInput').disabled = false; element('msInput').focus(); await poll();
    }
    function bind(id, event, callback) {
        element(id).addEventListener(event, async event => {
            event.preventDefault();
            try { await callback(event); } catch (error) { report(error); }
        });
    }
    bind('msRefresh', 'click', refresh);
    bind('msAddManual', 'click', () => {
        element('msForm').reset(); element('msName').readOnly = false;
        element('msMachineTitle').textContent = text('ADD_MANUAL');
        openDialog('msMachineDialog');
    });
    async function loadAliases() {
        element('msLegacy').replaceChildren(new Option('-', ''));
        element('msMigrate').disabled = true; element('msPreviewOutput').textContent = '';
        element('msAliasStatus').textContent = text('LOADING_ALIASES');
        element('msPreview').disabled = true;
        const result = await api('aliases');
        for (const alias of result.aliases) element('msLegacy').add(new Option(alias, alias));
        element('msAliasStatus').textContent = result.aliases.length ? '' : text('NO_ALIASES');
        element('msPreview').disabled = !result.aliases.length;
    }
    bind('msAddConfig', 'click', async () => {
        openDialog('msMigrationDialog'); await loadAliases();
    });
    bind('msReloadAliases', 'click', loadAliases);
    document.querySelectorAll('[data-ms-close]').forEach(node => {
        node.addEventListener('click', () => element(node.dataset.msClose).close());
    });
    element('msTerminalPanel').addEventListener('cancel', event => {
        event.preventDefault(); close().catch(report);
    });
    bind('msTestAll', 'click', async () => { for (const machine of [...rows]) await test(machine.name); });
    bind('msForm', 'submit', async () => {
        const name = element('msName').value;
        const machine = {hostname: element('msHost').value, user: element('msUser').value,
            port: Number(element('msPort').value), jump: element('msJump').value,
            multiplex: element('msMultiplex').checked};
        await api('save', {name, machine}); element('msMachineDialog').close();
        await refresh(); await setup(name);
    });
    async function preview(name) {
        if (!name) return;
        previewName = name;
        element('msMigrate').disabled = true;
        const result = await api('preview', {name});
        if (element('msLegacy').value !== name) return;
        element('msPreviewOutput').textContent = JSON.stringify(result.preview, null, 2);
        element('msMigrate').disabled = result.preview.manual_proxy;
    }
    bind('msPreview', 'click', () => preview(element('msLegacy').value));
    bind('msLegacy', 'change', async () => {
        element('msMigrate').disabled = true;
        await preview(element('msLegacy').value);
    });
    bind('msMigrate', 'click', async () => {
        if (previewName !== element('msLegacy').value) return;
        await api('migrate', {name: previewName, copy_key: element('msCopyKey').checked,
                      copy_trust: element('msCopyTrust').checked});
        element('msMigrationDialog').close();
        await refresh(); await setup(previewName);
    });
    function confirmKeyReplacement() {
        const machine = rows.find(row => row.name === selected);
        return !machine.key_exists || window.confirm(text('REPLACE_KEY_CONFIRM'));
    }
    bind('msUploadKey', 'click', async () => {
        const file = element('msKeyFile').files[0];
        if (!file) { element('msKeyFile').focus(); return; }
        if (!confirmKeyReplacement()) return;
        try {
            if (file) await api('import', {name: selected, private_key: await file.text()});
        } finally { element('msKeyFile').value = ''; }
        await refresh();
    });
    async function loadServerKeys() {
        const name = selected;
        element('msServerKeyStatus').textContent = text('SERVER_KEY_LOADING');
        const result = await api('server_keys');
        if (selected !== name) return;
        element('msServerKeySelect').replaceChildren(new Option('-', ''));
        for (const key of result.keys) element('msServerKeySelect').add(new Option(key.path, key.path));
        element('msServerKeyStatus').textContent = result.keys.length ? '' : text('SERVER_KEY_NONE');
    }
    bind('msReloadServerKeys', 'click', loadServerKeys);
    bind('msServerKeySelect', 'change', () => {
        element('msServerKeyPath').value = element('msServerKeySelect').value;
    });
    bind('msReuseServerKey', 'click', async () => {
        const path = element('msServerKeyPath').value.trim();
        if (!path) { element('msServerKeyPath').focus(); return; }
        if (!confirmKeyReplacement()) return;
        await api('import_server', {name: selected, path});
        await refresh();
    });
    bind('msSend', 'submit', async () => {
        const input = element('msInput').value + '\n'; element('msInput').value = '';
        await api('send', {token, input});
    });
    bind('msClose', 'click', close);
    bind('msCopyRemote', 'click', () => navigator.clipboard.writeText(element('msRemote').textContent));
    bind('msCopyLog', 'click', () => navigator.clipboard.writeText(element('msLogText').textContent));
    element('msSetup').addEventListener('close', () => {
        element('msKeyFile').value = '';
    });
    refresh().catch(report);
})();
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
    function report(error) { element('msMessage').textContent = error.message || String(error); }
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
            const actions = document.createElement('td'); actions.className = 'ot-cell';
            actions.append(button(text('EDIT'), 'fa-pen', () => edit(machine)),
                           button(text('SETUP'), 'fa-key', () => setup(machine.name)),
                           button(text('TEST'), 'fa-stethoscope', () => test(machine.name)));
            actions.append(button(text('DELETE'), 'fa-trash', async () => {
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
        const consumers = element('msConsumers'); consumers.replaceChildren();
        for (const consumer of result.consumers) {
            const line = document.createElement('div'); line.className = 'ms-actions';
            const label = document.createElement('span');
            label.textContent = consumer.kind + ': ' + consumer.name + ' (' + (consumer.host || consumer.hostname || '-') + ')';
            const select = document.createElement('select'); select.className = 'ari-ae-input';
            select.add(new Option('-', ''));
            for (const machine of rows) select.add(new Option(machine.name, machine.name));
            select.value = String(consumer.host).startsWith('ari-') ? consumer.host.slice(4) : '';
            line.append(label, select, button(text('LINK'), 'fa-link', async () => {
                if (!select.value) return;
                await api('link', {name: select.value, kind: consumer.kind, consumer: consumer.name});
                await refresh();
            }));
            if (consumer.host && !consumer.host.startsWith('ari-')) {
                line.append(button(text('SETUP'), 'fa-file-import', async () => {
                    element('msLegacy').value = consumer.host;
                    await preview(consumer.host);
                    element('msPreviewOutput').scrollIntoView({block: 'center'});
                }));
            }
            consumers.append(line);
        }
        if (selected) showSetup();
    }
    function edit(machine) {
        element('msName').value = machine.name; element('msHost').value = machine.hostname;
        element('msUser').value = machine.user; element('msPort').value = machine.port;
        element('msJump').value = machine.jump; element('msMultiplex').checked = machine.multiplex;
        element('msForm').scrollIntoView({block: 'center', behavior: 'smooth'});
    }
    async function setup(name) { selected = name; showSetup(); }
    function showSetup() {
        const machine = rows.find(row => row.name === selected);
        if (!machine) return;
        element('msSetup').hidden = false;
        element('msSelected').textContent = selected + ' - ' + status(machine);
        const actions = element('msSetupActions'); actions.replaceChildren();
        if (!machine.key_valid) actions.append(button(text('GENERATE'), 'fa-key', async () => {
            await api('generate', {name: selected}); await refresh();
        }));
        for (const [action, label, icon] of [
            ['trust', text('TRUST'), 'fa-fingerprint'],
            ['authorize', text('AUTHORIZE'), 'fa-user-shield'],
            ['master', text('MASTER'), 'fa-terminal']]) {
            if (action !== 'master' || machine.multiplex)
                actions.append(button(label, icon, () => interactive(action)));
        }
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
        token = ''; element('msInput').value = ''; element('msTerminalPanel').hidden = true;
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
                element('msInput').disabled = true;
            } else timer = setTimeout(poll, 800);
        } catch (error) { report(error); }
    }
    async function interactive(action) {
        if (token) await close();
        const result = await api(action, {name: selected}); token = result.token;
        element('msTerminalPanel').hidden = false; element('msTerminal').textContent = '';
        element('msInput').disabled = false; element('msInput').focus(); await poll();
    }
    function bind(id, event, callback) {
        element(id).addEventListener(event, async event => {
            event.preventDefault();
            try { await callback(event); } catch (error) { report(error); }
        });
    }
    bind('msRefresh', 'click', refresh);
    bind('msTestAll', 'click', async () => { for (const machine of [...rows]) await test(machine.name); });
    bind('msForm', 'submit', async () => {
        const name = element('msName').value;
        const machine = {hostname: element('msHost').value, user: element('msUser').value,
            port: Number(element('msPort').value), jump: element('msJump').value,
            multiplex: element('msMultiplex').checked};
        await api('save', {name, machine}); selected = name; await refresh();
    });
    async function preview(name) {
        previewName = name;
        const result = await api('preview', {name});
        element('msPreviewOutput').textContent = JSON.stringify(result.preview, null, 2);
        element('msMigrate').disabled = result.preview.manual_proxy;
    }
    bind('msPreview', 'click', () => preview(element('msLegacy').value));
    element('msLegacy').addEventListener('input', () => { element('msMigrate').disabled = true; });
    bind('msMigrate', 'click', async () => {
        if (previewName !== element('msLegacy').value) return;
        await api('migrate', {name: previewName, copy_key: element('msCopyKey').checked,
                      copy_trust: element('msCopyTrust').checked});
        selected = previewName; await refresh();
    });
    bind('msKeyFile', 'change', async () => {
        const file = element('msKeyFile').files[0];
        try {
            if (file) await api('import', {name: selected, private_key: await file.text()});
        } finally { element('msKeyFile').value = ''; }
        await refresh();
    });
    bind('msSend', 'submit', async () => {
        const input = element('msInput').value + '\n'; element('msInput').value = '';
        await api('send', {token, input});
    });
    bind('msClose', 'click', close);
    bind('msCopyRemote', 'click', () => navigator.clipboard.writeText(element('msRemote').textContent));
    bind('msCopyLog', 'click', () => navigator.clipboard.writeText(element('msLogText').textContent));
    refresh().catch(report);
})();
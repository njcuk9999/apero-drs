'use strict';
(() => {
    const element = id => document.getElementById(id);
    const base = window.managedSshUrl.replace(/list$/, '');
    let rows = [], selected = '', token = '', timer = null, previewName = '';
    let ui = {};
    let setupStep = 0;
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
    function apiMessage(key, values) {
        const messages = window.managedSshMessages || {};
        return (messages[key] || key).replace(/\{(\w+)\}/g, (_, field) => String(values[field] || ''));
    }
    async function api(action, body) {
        const options = body === undefined ? {} : {
            method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body)
        };
        const response = await fetch(base + action, options);
        const raw = await response.text();
        if (response.redirected && String(response.url).includes('/login')) {
            throw new Error(apiMessage('SESSION_EXPIRED', {}));
        }
        let result;
        try { result = JSON.parse(raw); }
        catch (_) {
            const html = new DOMParser().parseFromString(raw, 'text/html');
            const heading = html.querySelector('h1, h2, title');
            const detail = heading ? heading.textContent.trim().slice(0, 180) : response.statusText;
            throw new Error(apiMessage('HTTP_ERROR', {status: response.status, action, detail}));
        }
        if (!result || typeof result !== 'object' || typeof result.ok !== 'boolean') {
            throw new Error(apiMessage('HTTP_ERROR', {status: response.status, action, detail: response.statusText}));
        }
        if (!response.ok || !result.ok) {
            const reference = result.reference ? ' [' + result.reference + ']' : '';
            const error = new Error((result.message || ui[result.error] || result.error || response.statusText) + reference);
            error.code = result.error;
            throw error;
        }
        return result;
    }
    function setTableLoading(table, columns, message) {
        table.innerHTML = '<tr><td class="ot-cell asc-table-state" colspan="'
            + columns + '"><i class="fa-solid fa-spinner fa-spin"></i> '
            + message + '</td></tr>';
    }

    function setTableError(table, columns, message) {
        table.innerHTML = '<tr><td class="ot-cell asc-table-state '
            + 'asc-table-state--error" colspan="' + columns + '">'
            + '<i class="fa-solid fa-circle-exclamation"></i> '
            + message + '</td></tr>';
    }

    function report(error) {
        const dialog = Array.from(document.querySelectorAll('dialog[open]')).pop();
        const target = dialog && dialog.querySelector('[data-ms-message]');
        const output = target || element('msMessage');
        output.textContent = error.message || String(error);
        if (error.code === 'ssh_https_required' && selected) {
            output.append(' ', button(text('MANUAL'), 'fa-terminal', () => {
                openManualCommands(selected);
            }));
        }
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
    function diagnosticText(machine) {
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
        return lines.join('\n');
    }
    function showLog(machine) {
        element('msLogTitle').textContent = text('VERBOSE_LOG') + ': ' + machine.name;
        element('msLogText').textContent = diagnosticText(machine);
        element('msLogDialog').showModal();
    }
    async function copyText(value) {
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(value); return;
        }
        const field = document.createElement('textarea');
        field.value = value; field.setAttribute('readonly', '');
        field.style.position = 'fixed'; field.style.opacity = '0';
        document.body.append(field); field.select();
        const copied = document.execCommand('copy'); field.remove();
        if (!copied) throw new Error(text('MANUAL_COPY_FAILED'));
    }
    function manualCommand(container, title, location, command) {
        const block = document.createElement('section');
        block.className = 'ms-manual-command';
        const heading = document.createElement('h4');
        heading.textContent = title;
        const where = document.createElement('p');
        where.className = 'ms-manual-location'; where.textContent = location;
        const console = document.createElement('div');
        console.className = 'ms-console';
        const output = document.createElement('pre'); output.textContent = command;
        console.append(output);
        const copy = button(text('MANUAL_COPY'), 'fa-copy', () => {
            return copyText(command);
        });
        block.append(heading, where, console, copy); container.append(block);
    }
    function manualChain(name) {
        const byName = new Map(rows.map(machine => [machine.name, machine]));
        const chain = []; const seen = new Set();
        let current = byName.get(name);
        while (current && !seen.has(current.name)) {
            chain.unshift(current); seen.add(current.name);
            current = byName.get(current.jump);
        }
        return chain;
    }
    function openManualCommands(name) {
        const chain = manualChain(name);
        if (!chain.length) return;
        element('msManualTitle').textContent = text('MANUAL');
        element('msManualIntro').textContent = text('MANUAL_INTRO');
        const route = [text('SERVER'), chain.map(machine => machine.name).join(' -> '),
                       chain[chain.length - 1].remote_account].join(' -> ');
        element('msManualRoute').textContent = text('MANUAL_ROUTE') + ': ' + route;
        const steps = element('msManualSteps'); steps.replaceChildren();
        chain.forEach((machine, index) => {
            const article = document.createElement('article');
            article.className = 'ms-manual-machine';
            const heading = document.createElement('h3');
            heading.textContent = text('MANUAL_MACHINE') + ' ' + (index + 1)
                + '/' + chain.length + ': ' + machine.name;
            const destination = document.createElement('p');
            destination.className = 'ms-manual-destination';
            destination.textContent = machine.remote_account + ':' + machine.port;
            article.append(heading, destination);
            const ari = text('MANUAL_RUN_ARI') + ' ' + machine.local_user
                + '@' + machine.server;
            const remote = text('MANUAL_RUN_REMOTE') + ' '
                + machine.remote_account;
            if (!machine.key_valid) {
                const missing = document.createElement('p');
                missing.className = 'ms-setup-note';
                missing.textContent = text('KEY_FIRST'); article.append(missing);
            } else {
                manualCommand(article, text('MANUAL_TRUST'), ari,
                              machine.manual_commands.trust);
                manualCommand(article, text('MANUAL_AUTHORIZE'), ari,
                              machine.manual_commands.authorize);
                manualCommand(article, text('MANUAL_REMOTE_AUTHORIZE'), remote,
                              machine.remote_commands);
                if (machine.manual_commands.master) {
                    manualCommand(article, text('MANUAL_MASTER'), ari,
                                  machine.manual_commands.master);
                }
            }
            manualCommand(article, text('MANUAL_TEST'), ari,
                          machine.manual_commands.test);
            steps.append(article);
        });
        openDialog('msManualDialog');
    }
    async function refresh() {
        const table = element('msMachines');
        const refreshButton = element('msRefresh');
        if (!rows.length) setTableLoading(table, 6, 'Loading SSH machines...');
        refreshButton.disabled = true;
        const result = await api('list').catch(error => {
            if (!rows.length) setTableError(table, 6, error.message);
            throw error;
        }).finally(() => { refreshButton.disabled = false; });
        rows = result.machines; ui = result.ui;
        element('msServer').textContent = text('SERVER') + ': ' + result.server;
        const manualGlyph = document.createElement('i');
        manualGlyph.className = 'fa-solid fa-terminal';
        element('msManualCommands').replaceChildren(
            manualGlyph, document.createTextNode(' ' + text('MANUAL')));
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
        setSetupStep(0);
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
        element('msKeyExplanation').textContent = text(machine.key_valid ? 'KEY_KEEP_HELP' : machine.key_exists ? 'KEY_REPAIR_HELP' : 'KEY_CREATE_HELP');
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
        element('msDiagnostics').textContent = machine.last_test ? diagnosticText(machine) : text('NOT_TESTED');
    }
    function setSetupStep(index) {
        setupStep = Math.max(0, Math.min(3, index));
        document.querySelectorAll('[data-ms-step]').forEach(node => {
            const active = Number(node.dataset.msStep) === setupStep;
            node.setAttribute('aria-selected', String(active)); node.tabIndex = active ? 0 : -1;
            element('msSetupStep' + node.dataset.msStep).hidden = !active;
        });
        element('msStepBack').disabled = setupStep === 0;
        element('msStepNext').textContent = text(setupStep === 3 ? 'FINISH' : 'CONTINUE');
        element('msSetup').scrollTop = 0;
    }
    async function test(name) {
        element('msMessage').textContent = text('TESTING') + ' ' + name + '...';
        element('msDiagnostics').textContent = element('msMessage').textContent;
        try {
            const started = await api('test_start', {name});
            let result;
            do {
                await new Promise(resolve => setTimeout(resolve, 750));
                result = await api('test_poll', {job: started.job});
            } while (!result.finished);
            if (result.error) {
                const message = text(result.error) + (result.reference ? ' [' + result.reference + ']' : '');
                await refresh();
                const failed = rows.find(row => row.name === name);
                if (failed && failed.last_test) {
                    element('msDiagnostics').textContent = diagnosticText(failed);
                    showLog(failed);
                } else element('msDiagnostics').textContent = message;
                throw new Error(message);
            }
        }
        catch (error) { element('msDiagnostics').textContent = element('msDiagnostics').textContent || error.message; throw error; }
        selected = name; await refresh();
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
    bind('msStepBack', 'click', () => setSetupStep(setupStep - 1));
    bind('msManualCommands', 'click', () => openManualCommands(selected));
    bind('msStepNext', 'click', () => {
        if (setupStep === 3) element('msSetup').close();
        else setSetupStep(setupStep + 1);
    });
    document.querySelectorAll('[data-ms-step]').forEach(node => {
        node.addEventListener('click', () => setSetupStep(Number(node.dataset.msStep)));
        node.addEventListener('keydown', event => {
            const keys = ['ArrowLeft', 'ArrowRight', 'Home', 'End'];
            if (!keys.includes(event.key)) return;
            event.preventDefault();
            const next = event.key === 'Home' ? 0 : event.key === 'End' ? 3 : (setupStep + (event.key === 'ArrowRight' ? 1 : 3)) % 4;
            setSetupStep(next); element('msStepTab' + next).focus();
        });
    });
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
    bind('msCopyRemote', 'click', () => copyText(element('msRemote').textContent));
    bind('msCopyLog', 'click', () => copyText(element('msLogText').textContent));
    element('msSetup').addEventListener('close', () => {
        element('msKeyFile').value = '';
    });
    refresh().catch(report);
})();
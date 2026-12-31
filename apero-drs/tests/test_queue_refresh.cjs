const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const template = fs.readFileSync(path.join(__dirname,
    '../apero/tools/module/processing/gui/queue_template.html'), 'utf8');

function makeContext() {
    const errors = {textContent: ''};
    const timers = new Map();
    let timerId = 0;
    const context = {
        AbortController,
        console: {log() {}},
        document: {getElementById: () => errors},
        apiUrl: url => url,
        setTimeout(callback) { timers.set(++timerId, callback); return timerId; },
        clearTimeout(identifier) { timers.delete(identifier); },
        fetch(url, options) {
            return new Promise((resolve, reject) => {
                options.signal.addEventListener('abort', () => {
                    reject(new Error('request aborted'));
                });
            });
        },
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function apiFetch('),
        template.indexOf('function escapeHtml(')), context);
    vm.runInContext(template.slice(template.indexOf('var statusLoading ='),
        template.indexOf('function autoRefreshStatus(')), context);
    return {context, errors, timers};
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test('standalone profile list shows paths and selects a configuration', async () => {
    const nodes = {
        'profile-discovery': {hidden: false},
        'profile-box': {},
        'profile-config': {value: '/config/first'},
        'profile-error': {textContent: ''},
        'profile-select': {value: '', children: [],
            appendChild(item) { this.children.push(item); }},
        'profile-list': {children: [],
            appendChild(item) { this.children.push(item); }},
    };
    let calls = 0;
    const context = {
        document: {getElementById: id => nodes[id],
            createElement: () => ({})},
        window: {getComputedStyle: () => ({display: 'flex'})},
        profileEmpty: 'No profiles', profileListError: 'List unavailable',
        apiFetch: async url => {
            assert.equal(url, '/api/profiles');
            calls++;
            return {profiles: [{name: 'first', config: '/config/first'},
                {name: 'second', config: '/config/second'}]};
        },
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function selectProfile('),
        template.indexOf('var pendingGets =')), context);
    context.loadQueueProfiles();
    await settle();
    assert.equal(calls, 1);
    assert.equal(nodes['profile-list'].children[1].textContent,
        'second : /config/second');
    nodes['profile-select'].value = '/config/second';
    context.selectProfile();
    assert.equal(nodes['profile-config'].value, '/config/second');
    context.window.getComputedStyle = () => ({display: 'none'});
    context.loadQueueProfiles();
    assert.equal(calls, 1);
});

test('pending row runs the selected task once in linear mode', () => {
    const calls = [];
    const context = {
        singleRunPrompt: 'Run this queue entry?',
        confirm: () => true,
        document: {getElementById: () => ({checked: false})},
        apiPost: (url, body) => calls.push({url, body}),
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function handleRowAction('),
        template.indexOf('function saveTemplate(')), context);
    const select = {value: 'run_single'};
    context.handleRowAction(select, 'group/task.yaml');
    assert.equal(select.value, '');
    assert.equal(calls.length, 1);
    assert.equal(calls[0].url, '/api/run');
    assert.deepEqual(JSON.parse(JSON.stringify(calls[0].body)), {
        qid: 'group/task.yaml', cores: 1, ntasks: 1, mpmode: 'linear',
        stream_progress: false, stream_plots: false,
    });
    context.confirm = () => false;
    context.handleRowAction({value: 'run_single'}, 'group/other.yaml');
    assert.equal(calls.length, 1);
});

test('stream controls constrain plots and appear in each CLI preview', () => {
    const controls = {};
    for (const id of ['run-cores', 'run-ntasks', 'run-mpmode',
        'run-stream-progress', 'run-stream-plots', 'batch-template',
        'batch-per', 'batch-n', 'batch-submit', 'batch-dry',
        'batch-stream-progress', 'batch-stream-plots', 'chain-template',
        'chain-per', 'chain-submit', 'chain-dry', 'chain-stream-progress',
        'chain-stream-plots']) {
        controls[id] = {value: '', checked: false, disabled: false};
    }
    controls['run-cores'].value = '2';
    controls['run-mpmode'].value = 'linear';
    controls['batch-template'].value = 'night';
    controls['batch-per'].value = '4';
    controls['chain-template'].value = 'night';
    const context = {
        document: {getElementById: id => controls[id]},
        defaultMpmode: 'process',
        updateCliCommands() {},
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function buildRunCli()'),
        template.indexOf('function buildResetCli()')), context);

    controls['run-stream-plots'].checked = true;
    context.syncStreamOptions('run');
    assert.equal(controls['run-stream-plots'].disabled, true);
    assert.equal(controls['run-stream-plots'].checked, false);

    for (const mode of ['run', 'batch', 'chain']) {
        controls[mode + '-stream-progress'].checked = true;
        controls[mode + '-stream-plots'].checked = true;
        context.syncStreamOptions(mode);
    }
    assert.match(context.buildRunCli(), /--stream_progress True/);
    assert.match(context.buildRunCli(), /--stream_plots True/);
    assert.match(context.buildBatchCli(), /--stream_progress True/);
    assert.match(context.buildBatchCli(), /--stream_plots True/);
    assert.match(context.buildChainCli(), /--stream_progress True/);
    assert.match(context.buildChainCli(), /--stream_plots True/);
});

test('Run, Batch and Chain submit per-action streaming choices', () => {
    const controls = {};
    for (const id of ['run-cores', 'run-ntasks', 'run-mpmode',
        'run-stream-progress', 'run-stream-plots', 'batch-template',
        'batch-per', 'batch-n', 'batch-submit', 'batch-dry',
        'batch-stream-progress', 'batch-stream-plots', 'chain-template',
        'chain-per', 'chain-submit', 'chain-dry', 'chain-stream-progress',
        'chain-stream-plots']) {
        controls[id] = {value: '', checked: false};
    }
    controls['run-stream-progress'].checked = true;
    controls['run-stream-plots'].checked = true;
    controls['batch-stream-progress'].checked = true;
    controls['chain-stream-progress'].checked = false;
    const calls = [];
    const context = {
        document: {getElementById: id => controls[id]},
        apiPost: (url, body) => calls.push({url, body}),
        refreshState() {},
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function doRun()'),
        template.indexOf('function doReset()')), context);

    context.doRun();
    context.doBatch();
    context.doChain();
    assert.deepEqual(JSON.parse(JSON.stringify(calls)), [
        {url: '/api/run', body: {cores: '', mpmode: '', ntasks: '',
            stream_progress: true, stream_plots: true}},
        {url: '/api/batch', body: {template: '', per_batch: '',
            n_batches: '', submit: false, dry_run: false,
            stream_progress: true, stream_plots: false}},
        {url: '/api/chain', body: {template: '', per_batch: '',
            submit: false, dry_run: false, stream_progress: false,
            stream_plots: false}},
    ]);
});

test('all dashboard scripts parse', () => {
    const scripts = [...template.matchAll(/<script[^>]*>([\s\S]*?)<\/script>/g)];
    assert.ok(scripts.length);
    for (const script of scripts) { new vm.Script(script[1]); }
});

test('queue elapsed formats and finished groups freeze only when all items finish', () => {
    let now = 2000;
    const group = 'APERO-QUEUE-GROUP-00000001000-0001-TEST';
    const context = {
        Date, Number, statusNow: 0, statusReceived: 0, groupFinished: {[group]: 1800},
        allData: [{group, state: 'failed'}, {group, state: 'pending'}],
        groupData: [],
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function parseGroupName('),
        template.indexOf('function sortView(')), context);
    context.queueNow = () => now;
    for (const [seconds, text] of [[0, '0s'], [59, '59s'], [60, '1m 00s'],
        [125, '2m 05s'], [3599, '59m 59s'], [3600, '1h 00m'],
        [4350, '1h 12m'], [-5, '0s'], [null, '--']]) {
        assert.equal(context.formatQueueElapsed(seconds), text);
    }
    context.buildGroups();
    assert.equal(context.groupData[0].state, 'pending');
    assert.equal(context.groupData[0].elapsed, 1000);
    now = 2500;
    context.buildGroups();
    assert.equal(context.groupData[0].elapsed, 1500);
    context.allData[1].state = 'complete';
    context.buildGroups();
    assert.equal(context.groupData[0].elapsed, 800);
    now = 3000;
    context.buildGroups();
    assert.equal(context.groupData[0].elapsed, 800);
});

test('group state reflects lifecycle while counts retain mixed outcomes', () => {
    const groups = {
        pending: ['pending', 'pending'],
        running: ['complete', 'running', 'failed'],
        pendingAfterSomeDone: ['complete', 'pending', 'failed'],
        completeWithFailure: ['complete', 'failed'],
        completeOnly: ['complete', 'complete'],
        failedOnly: ['failed', 'failed'],
    };
    const context = {
        Date, Number, statusNow: 2000, statusReceived: 0, groupFinished: {},
        allData: Object.keys(groups).flatMap(name => groups[name].map(
            state => ({group: 'APERO-QUEUE-GROUP-00000001000-0001-' + name,
                state}))),
        groupData: [],
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function parseGroupName('),
        template.indexOf('function sortView(')), context);
    context.buildGroups();
    const actual = Object.fromEntries(context.groupData.map(group => [
        group.recipe, {state: group.state, failed: group.failed,
            complete: group.complete, pending: group.pending,
            running: group.running},
    ]));
    assert.deepEqual(JSON.parse(JSON.stringify(actual)), {
        pending: {state: 'pending', failed: 0, complete: 0, pending: 2, running: 0},
        running: {state: 'running', failed: 1, complete: 1, pending: 0, running: 1},
        pendingAfterSomeDone: {state: 'pending', failed: 1, complete: 1,
            pending: 1, running: 0},
        completeWithFailure: {state: 'complete', failed: 1, complete: 1,
            pending: 0, running: 0},
        completeOnly: {state: 'complete', failed: 0, complete: 2,
            pending: 0, running: 0},
        failedOnly: {state: 'failed', failed: 2, complete: 0,
            pending: 0, running: 0},
    });
});

test('log viewer displays CR records and distinguishes incomplete from empty', () => {
    const context = {
        lvText: {logWaitingLine: 'Waiting for a complete log line'},
        lvMakeLine: (tab, text) => ({text}),
        lvFlush() {},
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function lvAppend('),
        template.indexOf('function lvResetTab(')), context);
    vm.runInContext(template.slice(template.indexOf('function lvEmptyMessage('),
        template.indexOf('function lvRenderTab(')), context);
    const tab = {partial: '', lines: [], loaded: true, exists: true, size: 1000};
    assert.equal(context.lvEmptyMessage(tab), 'Waiting for a complete log line');
    context.lvAppend(tab, 'first\rsecond\r\npartial', false);
    assert.deepEqual(Array.from(tab.lines, line => line.text), ['first', 'second']);
    assert.equal(tab.partial, 'partial');
    context.lvAppend(tab, ' done\r', false);
    assert.deepEqual(Array.from(tab.lines, line => line.text),
        ['first', 'second', 'partial done']);
    assert.equal(tab.partial, '');
    const empty = {loaded: true, exists: true, size: 0, lines: []};
    assert.equal(context.lvEmptyMessage(empty), 'Log file is empty');
});

test('item timing columns load only visible rows and show pending start as --', () => {
    const group = 'APERO-QUEUE-GROUP-00000001000-0001-TEST';
    const body = {children: [], appendChild(row) { this.children.push(row); }};
    const rows = ['pending', 'complete', 'running'].map((state, index) => ({
        idx: index, group, state, run: 'task' + index, qid: group + '/task' + index,
    }));
    const requests = [];
    const context = {
        Date, Number, statusNow: 0, statusReceived: 0, groupFinished: {},
        allData: rows, groupData: [], view: rows, statusView: 'entries',
        taskReport: {}, slurmOnly: false, singleRunLabel: 'Run',
        lvText: {reportSelect: 'Select'},
        escapeHtml: value => String(value), taskReportSelect() {},
        document: {getElementById: () => body,
            createElement: () => ({classList: {add() {}}, addEventListener() {}})},
        apiPost(url, payload, callback) {
            requests.push({url, payload});
            callback({[rows[0].qid]: {state: 'pending', started: null, finished: null},
                [rows[1].qid]: {state: 'complete', started: 1100, finished: 1125}});
        },
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function parseGroupName('),
        template.indexOf('function sortView(')), context);
    vm.runInContext(template.slice(template.indexOf('function renderEntries('),
        template.indexOf('function taskReportSelect(')), context);
    context.queueNow = () => 1200;
    context.renderEntries(0, 2);
    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, '/api/status_timings');
    assert.deepEqual(Array.from(requests[0].payload.qids), [rows[0].qid, rows[1].qid]);
    const rendered = body.children.slice(-2);
    assert.match(rendered[0].innerHTML, /<td>--<\/td>/);
    assert.match(rendered[0].innerHTML, /3m 20s/);
    assert.match(rendered[1].innerHTML, /2m 05s/);
    assert.equal(rows[1].started, 1100);
    context.queueNow = () => 1500;
    context.renderEntries(0, 2);
    assert.equal(requests.length, 1);
    assert.match(body.children.slice(-2)[1].innerHTML, /2m 05s/);
    assert.match(template, /data-key="elapsed">XX_STATUS_TIME_TAKEN_XX/);
    assert.match(template, /data-key="started">XX_STATUS_STARTED_XX/);
});

test('runtime info displays the worker snapshot and closes', async () => {
    const dialog = {style: {display: 'none'}};
    const details = {textContent: ''};
    const context = {
        document: {getElementById: id => id === 'runtime-dialog'
            ? dialog : details},
        runtimeError: 'Could not load information',
        apiFetch: async url => {
            assert.equal(url, '/api/runtime_info');
            return {version: '<v1>', hostname: 'login3', pid: 123,
                git: {commit: 'abc', commit_date: '2026-11-20',
                    queue_sources_modified: true}};
        },
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function showRuntimeInfo('),
        template.indexOf('function escapeHtml(')), context);
    context.showRuntimeInfo();
    await settle();
    assert.equal(dialog.style.display, 'flex');
    assert.match(details.textContent, /APERO version: <v1>/);
    assert.match(details.textContent, /Machine: login3/);
    assert.match(details.textContent, /Git commit at startup: abc/);
    assert.match(details.textContent, /sources modified at startup: yes/);
    context.closeRuntimeInfo();
    assert.equal(dialog.style.display, 'none');
    context.apiFetch = () => Promise.reject(new Error('offline'));
    context.showRuntimeInfo();
    await settle();
    assert.equal(details.textContent, 'Could not load information: offline');
});

test('manual refresh replaces a hung request without a stale loading reset',
    async () => {
        const {context, timers} = makeContext();
        context.refreshStatus();
        const previous = context.statusController;
        context.refreshStatus(false, true);
        const current = context.statusController;
        assert.equal(previous.signal.aborted, true);
        await settle();
        assert.equal(context.statusController, current);
        assert.equal(context.statusLoading, true);
        current.abort();
        await settle();
        assert.equal(context.statusLoading, false);
        assert.equal(timers.size, 0);
    });

test('request timeout releases the status loading guard', async () => {
    const {context, errors, timers} = makeContext();
    context.refreshStatus();
    for (const timeout of timers.values()) { timeout(); }
    await settle();
    assert.equal(context.statusLoading, false);
    assert.match(errors.textContent, /request aborted/);
    assert.equal(timers.size, 0);
});

test('polling does not duplicate pending requests and recovers after timeout',
    async () => {
        const {context, timers} = makeContext();
        context.apiGet('/api/state', () => {});
        context.apiGet('/api/state', () => {});
        assert.equal(timers.size, 1);
        for (const timeout of timers.values()) { timeout(); }
        await settle();
        assert.equal(context.pendingGets['/api/state'], undefined);
        context.apiGet('/api/state', () => {});
        assert.equal(timers.size, 1);
        for (const timeout of timers.values()) { timeout(); }
        await settle();
    });

test('manual refresh updates the active Processes and Stats views', () => {
    for (const activeTab of ['tab-processes', 'tab-stats']) {
        const calls = [];
        const context = {
            document: {getElementById: id => ({
                classList: {contains: () => id === activeTab},
            })},
        };
        for (const name of ['refreshStatus', 'refreshState', 'refreshProcesses',
            'refreshStats', 'refreshRunfiles', 'refreshTemplateNames',
            'refreshSettings']) {
            context[name] = () => calls.push(name);
        }
        vm.createContext(context);
        const start = template.indexOf('function refreshAll()');
        const end = template.indexOf('\n}', start) + 2;
        vm.runInContext(template.slice(start, end), context);
        context.refreshAll();
        assert.ok(calls.includes(activeTab === 'tab-processes'
            ? 'refreshProcesses' : 'refreshStats'));
    }
});

test('reset disables affected tabs and keeps Processes accessible', () => {
    const ids = ['info', 'generate', 'run', 'actions', 'processes',
        'status', 'plots', 'project', 'stats'];
    const elements = {'reset-block-notice': {hidden: true}};
    for (const id of ids) {
        elements['tab-btn-' + id] = {disabled: false, title: '',
            classList: {toggle() {}}};
        elements['tab-' + id] = {inert: false,
            classList: {toggle() {}}};
    }
    let processRefreshes = 0;
    const context = {
        document: {getElementById: id => elements[id]},
        refreshProcesses: () => { processRefreshes++; },
        refreshStats() {}, render() {},
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('var resetBlocksTabs ='),
        template.indexOf('function setControlTab(')), context);
    context.setResetBlocked(true);
    assert.equal(elements['reset-block-notice'].hidden, false);
    for (const id of ['generate', 'run', 'actions']) {
        assert.equal(elements['tab-btn-' + id].disabled, true);
        assert.equal(elements['tab-' + id].inert, true);
    }
    context.setTab('processes');
    assert.equal(processRefreshes, 1);
    context.setResetBlocked(false);
    assert.equal(elements['reset-block-notice'].hidden, true);
    for (const id of ['generate', 'run', 'actions']) {
        assert.equal(elements['tab-btn-' + id].disabled, false);
        assert.equal(elements['tab-' + id].inert, false);
    }
});
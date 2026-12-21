const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const template = fs.readFileSync(path.join(__dirname,
    '../apero/tools/module/processing/gui/queue_template.html'), 'utf8')
    .replace('XX_PROJECT_ROOTS_TEXT_XX', '{}');
const sharedFiles = fs.readFileSync(path.join(__dirname,
    '../../apero-core/aperocore/gui/static/gui_files.js'), 'utf8');

class Element {
    constructor(tag) {
        this.tag = tag;
        this.children = [];
        this.textContent = '';
        this.hidden = false;
        this.disabled = false;
        this.style = {};
        this.className = '';
        this._innerHTML = '';
    }
    appendChild(child) { this.children.push(child); }
    append(...children) {
        this.children.push(...children.map(child => {
            if (typeof child !== 'string') { return child; }
            const node = new Element('text');
            node.textContent = child;
            return node;
        }));
    }
    setAttribute(name, value) { this[name] = value; }
    showModal() { this.open = true; }
    close() { this.open = false; }
    replaceChildren() { this.children = []; }
    set innerHTML(value) { this._innerHTML = value; }
    get innerHTML() { return this._innerHTML; }
    scrollIntoView() {}
}

function setup() {
    const ids = ['task-report', 'task-report-title', 'task-report-state',
        'task-report-meta', 'task-report-note', 'task-report-body',
            'task-report-preview', 'lv-search', 'gtable', 'qtable',
            'status-controls', 'pos', 'task-report-dialog'];
    const elements = Object.fromEntries(ids.map(id => [id, new Element('div')]));
    const context = {
        document: {
            getElementById: id => elements[id],
            createElement: tag => new Element(tag),
        },
        taskReport: {qid: 'group/task.yaml', row: {recipe: 'TEST'},
            data: null, plots: null, preview: null, loading: false,
            request: 0},
        lvText: {
            unknown: 'unknown', running: 'running', complete: 'complete',
            failed: 'failed', pending: 'pending', stale: 'attempt stale',
            loadingProgress: 'Loading progress', progressUnavailable: 'Unavailable',
            reportNoSteps: 'No steps', attempt: 'Attempt: {0}',
            queueState: 'Queue state: {0}', started: 'Started: {0}',
            duration: 'Duration: {0}', progress: 'Progress: {0}',
            reportLog: 'Log', reportCode: 'Code', reportDoc: 'Doc',
            reportPlots: 'Plots', sourceUnavailable: 'Source unavailable',
            loadingSource: 'Loading source', noPlots: 'No plots',
        },
        escapeHtml(value) {
            return String(value).replace(/&/g, '&amp;')
                .replace(/</g, '&lt;').replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
        },
        apiUrl: value => value,
        openLog(...args) { context.logCalls.push(args); },
            lvSearchChanged() { context.searchChanged = true; },
        logCalls: [],
        apiFetch(url) {
            return new Promise((resolve, reject) => {
                context.requests.push({url, resolve, reject});
            });
        },
        requests: [],
        window: {getSelection: () => ({toString: () => ''})},
        render() {},
        renderGroupBar() {},
        statusView: 'entries',
        page: 0,
        pageLen: () => 10,
        view: [],
        renderEntries() {},
    };
    context.GUI = {};
    vm.createContext(context);
    // the shared step tree renderer (gui_files.js) used by the report
    const sharedStart = sharedFiles.indexOf('GUI.bindNavigationCards =');
    const sharedEnd = sharedFiles.indexOf('/* ---- file picker', sharedStart);
    vm.runInContext(sharedFiles.slice(sharedStart, sharedEnd), context);
    const start = template.indexOf('function taskReportSelect(');
    const end = template.indexOf('\nfunction prevPage()', start);
    vm.runInContext(template.slice(start, end), context);
    return {context, elements};
}

function descendants(element) {
    return [element, ...element.children.flatMap(descendants)];
}

function text(element) {
    return descendants(element).map(child => child.textContent).join(' ');
}

function treeNode(path, status, children = [], extra = {}) {
    return {name: path[path.length - 1], path, status, children, ...extra};
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test('shared cards and step expansion support both GUIs', () => {
    const context = {GUI: {}};
    vm.createContext(context);
    const start = sharedFiles.indexOf('GUI.bindNavigationCards =');
    const end = sharedFiles.indexOf('/* ---- file picker', start);
    vm.runInContext(sharedFiles.slice(start, end), context);
    const card = {tagName: 'DIV', getAttribute: () => 'raw'};
    const container = {querySelectorAll: () => [card]};
    let selected = '';
    context.GUI.bindNavigationCards(container, value => { selected = value; });
    let prevented = false;
    card.onkeydown({key: ' ', preventDefault() { prevented = true; }});
    assert.equal(selected, 'raw');
    assert.equal(prevented, true);
    const tree = [{path: ['root'], children: [{path: ['root', 'child'],
        children: [{path: ['root', 'child', 'leaf'], children: []}]}]}];
    const state = {};
    context.GUI.setStepTreeOpen(tree, state, node => node.path.join('/'), true);
    assert.equal(state.root, true);
    assert.equal(state['root/child'], true);
    assert.equal(state['root/child/leaf'], undefined);
});

test('shared Matplotlib viewer refits and removes resize listeners', async () => {
    let resize = null;
    let fits = 0;
    const canvas = {style: {}, focus() {}};
    const holder = {innerHTML: ''};
    const context = {
        GUI: {post: () => Promise.resolve({})},
        document: {getElementById: () => null},
        setTimeout() {},
        window: {
            mpl: {figure: function () { this.canvas_div = canvas; }},
            addEventListener(type, handler) { resize = handler; },
            removeEventListener(type, handler) {
                assert.equal(handler, resize);
                resize = null;
            },
        },
    };
    vm.createContext(context);
    const start = sharedFiles.indexOf('GUI.mpl =');
    vm.runInContext(sharedFiles.slice(start), context);
    context.GUI.mpl.load = () => Promise.resolve();
    context.GUI.mpl.socket = () => ({onopen() {}, poll() { this.onfirst(); }});
    await context.GUI.mpl.show({holder, owner: 'lightbox',
        open: () => Promise.resolve({id: 'figure'}), fit() { fits += 1; }});
    assert.equal(fits, 1);
    resize();
    assert.equal(fits, 2);
    context.GUI.mpl.close('fits');
    assert.equal(typeof resize, 'function');
    context.GUI.mpl.close('lightbox');
    assert.equal(resize, null);
});

test('log dialog keeps the legacy task panel hidden', () => {
    const viewer = template.slice(template.indexOf('<div id="logviewer">'));
    assert.match(viewer, /<div hidden>\s*<div id="lv-progress">/);
    assert.doesNotMatch(viewer, /<details class="lv-progress" open>/);
    assert.match(viewer, /<div id="lv-bodies" class="lv-bodies">/);
});

test('selecting running or completed tasks opens the inline report', () => {
    for (const state of ['running', 'complete']) {
        const {context, elements} = setup();
        context.taskReportSelect({group: 'group', run: 'task.yaml', state});
        assert.equal(elements['task-report'].hidden, false);
        assert.equal(context.taskReport.qid, 'group/task.yaml');
        assert.equal(context.logCalls.length, 0);
        assert.match(context.requests[0].url, /\/api\/progress\?qid=/);
    }
});

test('task drill-down replaces the task table and Back restores it', () => {
    const {context, elements} = setup();
    const start = template.indexOf('function render()');
    const end = template.indexOf('function renderGroupBar()', start);
    vm.runInContext(template.slice(start, end), context);
    context.taskReportSelect({group: 'group', run: 'task.yaml'});
    assert.equal(elements.qtable.style.display, 'none');
    assert.equal(elements.gtable.style.display, 'none');
    assert.equal(elements['status-controls'].hidden, true);
    assert.equal(elements['task-report'].hidden, false);
    context.taskReportClose();
    assert.equal(elements.qtable.style.display, '');
    assert.equal(elements['status-controls'].hidden, false);
    assert.equal(elements['task-report'].hidden, true);
});

test('progress response populates nested rows and switching tasks loads anew',
    async () => {
        const {context, elements} = setup();
        context.taskReportSelect({group: 'group', run: 'first.yaml'});
        context.taskReportSelect({group: 'group', run: 'second.yaml'});
        assert.equal(context.requests.length, 2);
        context.requests[0].resolve({qid: 'group/first.yaml', events: []});
        context.requests[1].resolve({qid: 'group/second.yaml', attempt: 'a',
            events: [
                {event: 'step_start', path: ['Recipe'], time: 100},
                {event: 'step_start', path: ['Recipe', 'Read'], time: 101},
            ], tree: [treeNode(['Recipe'], 'running', [
                treeNode(['Recipe', 'Read'], 'running'),
            ])]});
        await settle();
        assert.equal(elements['task-report-body'].children.length, 2);
        assert.match(text(elements['task-report-body']), /Read/);
        assert.equal(context.requests.length, 3);
        context.requests[2].resolve({plots: []});
        await settle();
        assert.equal(elements['task-report-body'].children.length, 2);
    });

test('main report renders timings and action buttons per nested step', () => {
    const {context, elements} = setup();
    context.taskReport.data = {attempt: 'a', state: 'running', stale: false,
        events: [
            {event: 'step_start', path: ['Recipe'], time: 100},
            {event: 'step_start', path: ['Recipe', 'Correct image'],
                time: 101, src_file: '/repo/preprocess.py', src_line: 40},
            {event: 'step_advance', path: ['Recipe', 'Correct image'],
                done: 2, total: 4},
            {event: 'step_end', path: ['Recipe', 'Correct image'],
                status: 'complete', time: 105},
        ], tree: [treeNode(['Recipe'], 'running', [
            treeNode(['Recipe', 'Correct image'], 'complete', [], {
                started: 101, ended: 105, done: 4, total: 4,
                src_file: '/repo/preprocess.py', src_line: 40,
            }),
        ])]};
    context.taskReport.plots = {plots: [
        {file: 'plot.png', title: 'Corrected image',
            step: {path: ['Recipe', 'Correct image']}},
    ]};

    context.taskReportRender();

    assert.equal(elements['task-report'].hidden, false);
    assert.match(text(elements['task-report-title']), /TEST/);
    assert.match(text(elements['task-report-meta']), /group\/task.yaml/);
    const body = elements['task-report-body'];
    assert.equal(body.children.length, 2);
    const row = body.children[1];
    assert.match(text(row), /Correct image/);
    assert.match(text(row), /00:00:04/);
    assert.match(text(row), /complete/);
    assert.match(text(row), /4 \/ 4/);
    const buttons = descendants(row).filter(item => item.tag === 'button');
    assert.deepEqual(buttons.map(button => button.textContent),
        ['Log', 'Code', 'Doc', 'Plots (1)']);
    assert.equal(context.logCalls.length, 0);
    buttons[0].onclick();
    assert.equal(context.logCalls.length, 1);
        assert.equal(elements['lv-search'].value,
            'APERO PROGRESS | Recipe / Correct image');
        assert.equal(context.searchChanged, true);
});

test('failed progress requests leave loading state and recover on refresh',
    async () => {
        const {context, elements} = setup();
        context.taskReportSelect({group: 'group', run: 'task.yaml'});
        context.requests[0].reject(new Error('offline'));
        await settle();
        assert.equal(context.taskReport.loading, false);
        assert.match(text(elements['task-report-note']), /Unavailable/);
        context.refreshTaskReport();
        context.requests[1].resolve({qid: 'group/task.yaml', events: []});
        await settle();
        assert.match(text(elements['task-report-note']), /No steps/);
    });

test('code preview highlights Python and docs render as plain text', async () => {
    const {context, elements} = setup();
    context.taskReport.data = {attempt: 'a'};
    const node = {name: 'Prepare inputs', path: ['Prepare inputs'],
        source: '/repo/preprocess.py', sourceLine: 10};
    context.taskReportLoadSource(node, 'code');
    assert.equal(context.requests[0].url,
        '/api/source?qid=group%2Ftask.yaml&attempt=a&file=%2Frepo%2Fpreprocess.py&line=10');
    context.requests[0].resolve({file: 'preprocess.py', line: 10,
        function: '__main__', doc: '<script>doc</script>',
        lines: [[10, 'def correct_image():' ], [11, '    return True']]});
    await settle();
    const preview = elements['task-report-preview'];
    const code = descendants(preview).find(item => item.tag === 'pre');
    assert.match(code.innerHTML, /class="py-k">def<\/span>/);
    assert.doesNotMatch(code.innerHTML, /<script>/);

    context.taskReportLoadSource(node, 'doc');
    context.requests[1].resolve({file: 'preprocess.py', line: 10,
        function: '__main__', doc: '<script>doc</script>', lines: []});
    await settle();
    assert.match(text(preview), /<script>doc<\/script>/);
    assert.equal(descendants(preview).some(item => item.tag === 'script'), false);
});

test('progress polling preserves the open plot image element', () => {
    const {context, elements} = setup();
    context.taskReport.data = {attempt: 'a', events: []};
    context.taskReport.preview = {kind: 'plots', title: 'Detector', plots: [
        {file: 'detector.png', title: 'Detector correction',
            description: '<b>Correction caption</b>'},
    ]};
    context.taskReportRenderPreview();
    const preview = elements['task-report-preview'];
    const gallery = descendants(preview).find(item =>
        item.className === 'queue-plot-gallery');
    assert.equal(gallery.children.length, 1);
    const image = descendants(preview).find(item => item.tag === 'img');
    assert.match(text(preview), /<b>Correction caption<\/b>/);
    assert.equal(descendants(preview).some(item => item.tag === 'b'), false);
    context.taskReportRender();
    assert.equal(descendants(preview).find(item => item.tag === 'img'), image);
});

test('report progress state distinguishes no steps from unavailable', () => {
    const {context, elements} = setup();
    context.taskReport.data = {attempt: 'a', state: 'complete', events: []};
    context.taskReportRender();
    assert.match(text(elements['task-report-note']), /No steps/);
    context.taskReport.data = null;
    context.taskReportRender();
    assert.match(text(elements['task-report-note']), /Loading progress/);
});

test('declared steps appear before execution and keep stable paths', () => {
    const {context, elements} = setup();
    context.taskReport.data = {state: 'pending', events: [], plan: [
        {name: 'Recipe', children: [
            {name: 'Input 1', children: [{name: 'Ramp'}, {name: 'Write'}]},
        ]},
    ], tree: [treeNode(['Recipe'], 'pending', [
        treeNode(['Recipe', 'Input 1'], 'pending', [
            treeNode(['Recipe', 'Input 1', 'Ramp'], 'pending'),
            treeNode(['Recipe', 'Input 1', 'Write'], 'pending'),
        ]),
    ])]};
    context.taskReportRender();
    assert.equal(elements['task-report-body'].children.length, 4);
    assert.match(text(elements['task-report-body']), /Ramp/);
    assert.equal(elements['task-report-note'].textContent, '');
    context.taskReport.data.events = [
        {event: 'step_start', path: ['Recipe'], time: 1},
        {event: 'step_start', path: ['Recipe', 'Input 1'], time: 2},
        {event: 'step_start', path: ['Recipe', 'Input 1', 'Ramp'], time: 3},
    ];
    context.taskReport.data.tree[0].status = 'running';
    context.taskReport.data.tree[0].children[0].status = 'running';
    context.taskReport.data.tree[0].children[0].children[0].status = 'running';
    context.taskReportRender();
    assert.equal(elements['task-report-body'].children.length, 4);
    const rows = elements['task-report-body'].children;
    assert.equal(rows[2].className, 'running');
    assert.equal(rows[3].className, 'pending');
});

test('parent plots include descendants and empty buttons are disabled', () => {
    const {context, elements} = setup();
    context.taskReport.data = {events: [
        {event: 'step_start', path: ['Recipe'], time: 1},
        {event: 'step_start', path: ['Recipe', 'Ramp'], time: 2},
    ], tree: [treeNode(['Recipe'], 'running', [
        treeNode(['Recipe', 'Ramp'], 'running'),
    ])]};
    context.taskReport.plots = {plots: [
        {file: 'ramp.png', step: {path: ['Recipe', 'Ramp']}},
    ]};
    context.taskReportRender();
    const parent = elements['task-report-body'].children[0];
    const plots = descendants(parent).find(item =>
        item.tag === 'button' && item.textContent.startsWith('Plots'));
    assert.equal(plots.textContent, 'Plots (1)');
    assert.equal(plots.disabled, false);
    assert.equal(plots.className, 'plots-ready');
    context.taskReport.plots = {plots: []};
    context.taskReportRender();
    const waiting = descendants(elements['task-report-body']).filter(item =>
        item.tag === 'button' && item.textContent === 'Plots');
    assert.ok(waiting.every(button => button.disabled));
    assert.ok(waiting.every(button => button.className === 'plots-wait'));
});

test('completed top-level steps are expanded until explicitly collapsed', () => {
    const {context, elements} = setup();
    context.taskReport.data = {events: [
        {event: 'step_start', path: ['Recipe'], time: 1},
        {event: 'step_start', path: ['Recipe', 'Input'], time: 2},
        {event: 'step_start', path: ['Recipe', 'Input', 'Ramp'], time: 3},
        {event: 'step_end', path: ['Recipe', 'Input', 'Ramp'],
            status: 'complete'},
        {event: 'step_end', path: ['Recipe', 'Input'], status: 'complete'},
        {event: 'step_end', path: ['Recipe'], status: 'complete'},
    ], tree: [treeNode(['Recipe'], 'complete', [
        treeNode(['Recipe', 'Input'], 'complete', [
            treeNode(['Recipe', 'Input', 'Ramp'], 'complete'),
        ]),
    ])]};
    context.taskReportRender();
    assert.equal(elements['task-report-body'].children.length, 3);
    const toggle = descendants(elements['task-report-body'].children[0])
        .find(item => item.className === 'task-report-toggle');
    toggle.onclick();
    assert.equal(elements['task-report-body'].children.length, 1);
});

test('plots gallery rejects stale attempts and preserves loaded images',
    async () => {
        const ids = ['queue-plot-gallery', 'queue-plot-note',
            'queue-plot-back', 'queue-plot-list', 'queue-plot-filter',
            'queue-plot-heading', 'queue-plot-body'];
        const elements = Object.fromEntries(ids.map(id => [id, new Element('div')]));
        elements['queue-plot-filter'].value = '';
        elements['queue-plot-heading'].dataset = {label: 'Plots'};
        const requests = [];
        const context = {
            document: {getElementById: id => elements[id],
                createElement: tag => new Element(tag)},
            lvText: {loadingPlots: 'Loading', noPlots: 'No plots',
                plotsNoAttempt: 'No attempt', plotsUnavailable: 'Unavailable'},
            apiUrl: value => value,
            queuePlotLightbox(...args) { context.opened = args; },
            apiFetch(url) {
                return new Promise((resolve, reject) => {
                    requests.push({url, resolve, reject});
                });
            },
        };
        vm.createContext(context);
        const start = template.indexOf('var queuePlots =');
        const end = template.indexOf('function prevPage()', start);
        vm.runInContext(template.slice(start, end), context);
        context.queuePlotsSetTask('group/first');
        context.queuePlotsSetTask('group/second');
        requests[0].resolve({qid: 'group/first', attempt: 'old'});
        requests[1].resolve({qid: 'group/second', attempt: 'new'});
        await settle();
        assert.equal(requests.length, 3);
        const plots = [{file: 'plot.png', title: '<title>'}];
        requests[2].resolve({qid: 'group/second', attempt: 'new', plots});
        await settle();
        const gallery = elements['queue-plot-gallery'];
        assert.equal(gallery.children.length, 1);
        const image = descendants(gallery).find(node => node.tag === 'img');
        assert.match(image.src, /qid=group%2Fsecond&attempt=new/);
        descendants(gallery).find(node => node.tag === 'button').onclick();
        assert.equal(context.opened[0], 'group/second');
        assert.equal(context.opened[1], 'new');
        assert.equal(context.opened[2][0].title, '<title>');
        context.queuePlotsSetTask('group/second');
        requests[3].resolve({qid: 'group/second', attempt: 'new'});
        await settle();
        requests[4].resolve({qid: 'group/second', attempt: 'new', plots});
        await settle();
        assert.equal(descendants(gallery).find(node => node.tag === 'img'), image);
    });

test('plot browser drills from groups to tasks with counts', async () => {
    const ids = ['queue-plot-gallery', 'queue-plot-note', 'queue-plot-back',
        'queue-plot-list', 'queue-plot-filter', 'queue-plot-heading',
        'queue-plot-body'];
    const elements = Object.fromEntries(ids.map(id => [id, new Element('div')]));
    elements['queue-plot-filter'].value = '';
    elements['queue-plot-heading'].dataset = {label: 'Plots'};
    const requests = [];
    const context = {
        document: {getElementById: id => elements[id],
            createElement: tag => new Element(tag)},
        lvText: {plotsUnavailable: 'Unavailable', truncated: 'Truncated',
            loadingPlots: 'Loading'},
        apiFetch(url) {
            return new Promise((resolve, reject) => {
                requests.push({url, resolve, reject});
            });
        },
    };
    vm.createContext(context);
    const start = template.indexOf('var queuePlots =');
    const end = template.indexOf('function prevPage()', start);
    vm.runInContext(template.slice(start, end), context);
    context.queuePlotsRefresh();
    requests[0].resolve({groups: [{name: 'group', count: 3, tasks: [
        {qid: 'group/task.yaml', run: 'task.yaml', recipe: 'PP',
            state: 'running', count: 3},
    ]}]});
    await settle();
    const body = elements['queue-plot-body'];
    assert.match(text(body), /group.*3/);
    descendants(body).find(node => node.tag === 'button').onclick();
    assert.match(text(body), /PP task.yaml.*running.*3/);
    descendants(body).find(node => node.tag === 'button').onclick();
    assert.equal(context.queuePlots.view, 'plots');
    assert.equal(elements['queue-plot-list'].hidden, true);
    assert.match(requests[1].url, /group%2Ftask.yaml/);
});

test('code opens in a modal and closing rejects an in-flight response',
    async () => {
        const {context, elements} = setup();
        context.taskReport.data = {attempt: 'a', events: []};
        context.taskReportLoadSource({name: 'Ramp', path: ['Ramp'],
            source: '/repo/ramp.py', sourceLine: 10}, 'code');
        assert.equal(elements['task-report-dialog'].open, true);
        context.taskReportClosePreview();
        assert.equal(elements['task-report-dialog'].open, false);
        context.requests[0].resolve({file: 'ramp.py', line: 10,
            lines: [[10, 'return True']]});
        await settle();
        assert.equal(elements['task-report-dialog'].open, false);
        assert.equal(context.taskReport.preview, null);
    });

test('planned steps open their work function before execution', async () => {
    const {context, elements} = setup();
    context.taskReport.data = {attempt: null, events: [], plan: [
        {name: 'Recipe', children: [
            {name: 'Cosmics', func: 'apero.detector.correct_cosmics'},
        ]},
    ], tree: [treeNode(['Recipe'], 'pending', [
        treeNode(['Recipe', 'Cosmics'], 'pending', [], {
            func: 'apero.detector.correct_cosmics',
        }),
    ])]};
    context.taskReportRender();
    const row = elements['task-report-body'].children[1];
    const buttons = descendants(row).filter(item => item.tag === 'button');
    const code = buttons.find(item => item.textContent === 'Code');
    assert.equal(code.disabled, false);
    code.onclick();
    assert.equal(context.requests[0].url,
        '/api/step_function?qid=group%2Ftask.yaml&function=' +
        'apero.detector.correct_cosmics');
    context.requests[0].resolve({file: 'detector.py', line: 42,
        function: 'apero.detector.correct_cosmics', doc: 'Cosmic masking',
        lines: [[42, 'def correct_cosmics():']]});
    await settle();
    assert.match(text(elements['task-report-preview']), /detector.py:42/);
    assert.equal(elements['task-report-dialog'].open, true);
});

test('project browser opens directories and displays text without HTML',
    async () => {
        const ids = ['project-filter', 'project-note', 'project-path',
            'project-up', 'project-body', 'project-file-title',
            'project-file-text', 'project-file-dialog'];
        const elements = Object.fromEntries(ids.map(id => [id, new Element('div')]));
        elements['project-filter'].value = '';
        const requests = [];
        const context = {
            document: {getElementById: id => elements[id],
                createElement: tag => new Element(tag)},
            lvText: {sourceUnavailable: 'Unavailable', truncated: 'Truncated'},
            lvFmtBytes: value => String(value),
            GUI: {
                viewFits(path, options) { context.fits = {path, options}; },
                lightbox(items, index) { context.images = {items, index}; },
            },
            apiUrl: url => url.replace(/^\//, ''),
            apiFetch(url) {
                return new Promise((resolve, reject) => {
                    requests.push({url, resolve, reject});
                });
            },
        };
        vm.createContext(context);
        const start = template.indexOf('var projectState =');
        const end = template.indexOf('function prevPage()', start);
        vm.runInContext(template.slice(start, end), context);
        context.projectState.root = 'RAW';
        context.projectBrowse('');
        requests[0].resolve({path: '/raw', parent: null, entries: [
            {name: 'night', kind: 'dir', path: '/raw/night', size: null},
            {name: 'run.txt', kind: 'text', path: '/raw/run.txt', size: 12},
            {name: 'raw.fits', kind: 'fits', path: '/raw/raw.fits', size: 20},
            {name: 'plot.png', kind: 'image', path: '/raw/plot.png', size: 20},
            {name: 'plot.svg', kind: 'image', path: '/raw/plot.svg', size: 20},
        ]});
        await settle();
        const buttons = descendants(elements['project-body'])
            .filter(node => node.tag === 'button');
        assert.equal(buttons.length, 5);
        assert.equal(buttons[2].disabled, false);
        buttons[2].onclick();
        assert.equal(context.fits.path, '/raw/raw.fits');
        assert.equal(context.fits.options.download, false);
        buttons[3].onclick();
        assert.equal(context.images.index, 0);
        assert.equal(context.images.items[0].url,
            'api/project_image?root=RAW&path=%2Fraw%2Fplot.png');
        assert.equal(buttons[4].disabled, true);
        buttons[1].onclick();
        assert.match(requests[1].url, /project_text\?root=RAW/);
        requests[1].resolve({text: '<script>unsafe</script>'});
        await settle();
        assert.equal(elements['project-file-text'].textContent,
            '<script>unsafe</script>');
        assert.equal(elements['project-file-dialog'].open, true);
        buttons[0].onclick();
        assert.match(requests[2].url, /path=%2Fraw%2Fnight/);
    });

test('project home exposes described root cards and opens a root', async () => {
    const ids = ['project-home', 'project-browser', 'project-note',
        'project-root-title', 'project-filter'];
    const elements = Object.fromEntries(ids.map(id => [id, new Element('div')]));
    const requests = [];
    const context = {
        projectRootText: {RAW: 'Raw observations', ASSETS: 'Static files'},
        document: {getElementById: id => elements[id],
            createElement: tag => new Element(tag)},
        GUI: {bindNavigationCards(home, callback) {
            home.children.forEach(card => {
                card.onclick = () => callback(card['data-view']);
            });
        }},
        lvText: {sourceUnavailable: 'Unavailable'},
        apiFetch(url) {
            return new Promise((resolve, reject) => {
                requests.push({url, resolve, reject});
            });
        },
    };
    vm.createContext(context);
    const start = template.indexOf('var projectState =');
    const end = template.indexOf('function prevPage()', start);
    vm.runInContext(template.slice(start, end), context);
    context.projectRoots();
    requests[0].resolve({roots: {RAW: '/raw', ASSETS: '/assets'}});
    await settle();
    assert.match(text(elements['project-home']), /Raw observations/);
    const raw = elements['project-home'].children.find(card =>
        card['data-view'] === 'RAW');
    raw.onclick();
    assert.equal(elements['project-home'].hidden, true);
    assert.equal(elements['project-browser'].hidden, false);
    assert.equal(elements['project-root-title'].textContent, 'RAW');
    assert.match(requests[1].url, /project_list\?root=RAW/);
});
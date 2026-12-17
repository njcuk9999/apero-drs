const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');
const viewerText = require('./queue_viewer_text.cjs');

const template = fs.readFileSync(path.join(__dirname,
    '../apero/tools/module/processing/gui/queue_template.html'), 'utf8');

class Element {
    constructor(tag) {
        this.tag = tag;
        this.children = [];
        this.textContent = '';
    }
    appendChild(child) { this.children.push(child); }
    replaceChildren() { this.children = []; }
    set innerHTML(value) { throw new Error('Unexpected HTML interpolation'); }
}

function setup() {
    const container = new Element('div');
    const calls = [];
    const context = {
        document: {
            getElementById: () => container,
            createElement: tag => new Element(tag),
        },
        lvTabs: {}, lvActive: null, lvOpen: true,
        lvText: {...viewerText},
        apiFetch(url) {
            return new Promise((resolve, reject) => {
                calls.push({url, resolve, reject});
            });
        },
    };
    vm.createContext(context);
    vm.runInContext(template.slice(template.indexOf('function lvFormat('),
        template.indexOf('function lvPoll(tab)')), context);
    return {context, container, calls};
}

function text(element) {
    return [element.textContent, ...element.children.map(text)].join(' ');
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test('translated labels, statuses and placeholders render as text', () => {
    const {context, container} = setup();
    Object.assign(context.lvText, {
        attempt: '{0} : tentative', running: 'en cours',
        progress: '{0} : progression', error: '{0} : erreur',
        stale: 'non verifie',
    });
    context.lvProgressRender({qid: 'task', progress: {
        attempt: '<attempt>{0}', stale: true, events: [
            {event: 'step_start', path: ['step']},
            {event: 'step_advance', path: ['step'], done: 2, total: 3},
        ],
    }});
    const result = text(container);
    for (const expected of ['<attempt>{0} : tentative', '[en cours]',
        '2 / 3 : progression', 'non verifie']) {
        assert.ok(result.includes(expected), expected);
    }
});

test('nested steps render status, timestamps and untrusted text safely', () => {
    const {context, container} = setup();
    const tab = {qid: 'group/task', progress: {
        attempt: '<attempt>', stale: true, truncated: true, events: [
            {event: 'step_start', path: ['<img src=x onerror=alert(1)>'],
                time: 1700000000, src_file: '<source>', src_line: 42,
                items: ['child', 'pending']},
            {event: 'step_start', path: ['<img src=x onerror=alert(1)>',
                'child'], time: 1700000001},
            {event: 'step_advance', path: ['<img src=x onerror=alert(1)>',
                'child'], done: 2, total: 3, detail: '<detail>'},
            {event: 'step_end', path: ['<img src=x onerror=alert(1)>',
                'child'], status: 'failed', time: 1700000002,
                error: '<error>'},
        ],
    }};
    context.lvProgressRender(tab);
    const result = text(container);
    for (const expected of ['<attempt>', 'Attempt ownership unverified',
        'Earlier events omitted', '<img src=x onerror=alert(1)>',
        '[running]', '[failed]', '[pending]', 'Started:', 'Ended:',
        'Progress: 2 / 3', '<detail>', 'Source: <source>:42', '<error>']) {
        assert.ok(result.includes(expected), expected);
    }
    const rootList = container.children[1];
    assert.equal(rootList.tag, 'ul');
    assert.equal(rootList.children[0].children.at(-1).tag, 'ul');
});

test('a repeated step path does not retain earlier children', () => {
    const {context, container} = setup();
    context.lvProgressRender({qid: 'group/task', progress: {
        attempt: 'a', events: [
            {event: 'step_start', path: ['parent'], time: 1},
            {event: 'step_start', path: ['parent', 'old child'], time: 2},
            {event: 'step_end', path: ['parent'], status: 'complete'},
            {event: 'step_start', path: ['parent'], time: 3,
                items: ['new child']},
        ],
    }});
    assert.match(text(container), /new child/);
    assert.doesNotMatch(text(container), /old child/);
});

test('polling replaces attempts and handles removal and unavailable API',
    async () => {
        const {context, container, calls} = setup();
        const tab = {qid: 'group/task ?'};
        context.lvTabs[tab.qid] = tab;
        context.lvActive = tab.qid;
        context.lvPollProgress(tab);
        context.lvPollProgress(tab);
        assert.equal(calls.length, 1);
        assert.equal(calls[0].url, '/api/progress?qid=group%2Ftask%20%3F');
        calls[0].resolve({qid: tab.qid, attempt: 'old', events: [
            {event: 'step_start', path: ['old step']},
        ]});
        await settle();
        assert.match(text(container), /old step/);
        context.lvPollProgress(tab);
        assert.match(calls[1].url, /&attempt=old$/);
        calls[1].resolve({qid: tab.qid, attempt: 'new', reset: true,
            events: [{event: 'step_start', path: ['new step']}]});
        await settle();
        assert.match(text(container), /new step/);
        assert.doesNotMatch(text(container), /old step/);
        context.lvPollProgress(tab);
        calls[2].resolve({qid: tab.qid, attempt: null, reset: true, events: []});
        await settle();
        assert.match(text(container), /No progress is available/);
        assert.doesNotMatch(text(container), /new step/);
        context.lvPollProgress(tab);
        calls[3].reject(new Error('offline'));
        await settle();
        assert.match(text(container), /Progress is unavailable/);
        context.lvPollProgress(tab);
        calls[4].resolve({qid: tab.qid, error: 'invalid', events: []});
        await settle();
        assert.match(text(container), /Progress is unavailable/);
    });

test('late responses cannot overwrite another selected or reopened task',
    async () => {
        const {context, container, calls} = setup();
        const first = {qid: 'first'};
        const second = {qid: 'second'};
        context.lvTabs.first = first;
        context.lvTabs.second = second;
        context.lvActive = 'first';
        context.lvPollProgress(first);
        context.lvActive = 'second';
        context.lvPollProgress(second);
        calls[1].resolve({qid: 'second', attempt: 'b', events: [
            {event: 'step_start', path: ['second step']},
        ]});
        await settle();
        calls[0].resolve({qid: 'first', attempt: 'a', events: [
            {event: 'step_start', path: ['first step']},
        ]});
        await settle();
        assert.match(text(container), /second step/);
        assert.doesNotMatch(text(container), /first step/);
        context.lvPollProgress(first);
        context.lvTabs.first = {qid: 'first'};
        calls[2].resolve({qid: 'first', attempt: 'stale', events: []});
        await settle();
        assert.equal(context.lvTabs.first.progress, undefined);
        context.lvOpen = false;
        context.lvPollProgress(second);
        context.lvPollProgress({qid: 'proc:1:0'});
        assert.equal(calls.length, 3);
    });

test('viewer polling targets the active task and preserves relative URLs', () => {
    const {context, calls} = setup();
    context.lvTabs.first = {qid: 'first'};
    context.lvTabs.second = {qid: 'second'};
    context.lvOrder = ['first', 'second'];
    context.lvActive = 'second';
    context.lvPoll = () => {};
    vm.runInContext(template.slice(template.indexOf('function lvPollAll()'),
        template.indexOf('function lvUpdateTabs()')), context);
    vm.runInContext(template.slice(template.indexOf('function apiUrl('),
        template.indexOf('function applyTheme(')), context);
    context.lvPollAll();
    assert.equal(calls[0].url, '/api/progress?qid=second');
    assert.equal(context.apiUrl(calls[0].url), 'api/progress?qid=second');
    context.lvOpen = false;
    context.lvPollAll();
    assert.equal(calls.length, 1);
});
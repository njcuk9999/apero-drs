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
    const containers = {'lv-progress': new Element('div'),
        'lv-source': new Element('div'), 'lv-plot': new Element('div')};
    const calls = [];
    const context = {
        document: {
            getElementById: id => containers[id],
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
    vm.runInContext(template.slice(template.indexOf('function apiUrl('),
        template.indexOf('function applyTheme(')), context);
    vm.runInContext(template.slice(template.indexOf('function lvFormat('),
        template.indexOf('function lvPoll(tab)')), context);
    return {context, containers, calls};
}

function descendants(element) {
    return [element, ...element.children.flatMap(descendants)];
}

function text(element) {
    return descendants(element).map(child => child.textContent).join(' ');
}

function active(context, qid = 'group/task ?', attempt = 'attempt 1') {
    const tab = {qid, progress: {attempt, stale: true, events: [
        {event: 'step_start', path: ['parent']},
        {event: 'step_start', path: ['parent', 'child']},
    ]}};
    context.lvTabs[qid] = tab;
    context.lvActive = qid;
    return tab;
}

const settle = () => new Promise(resolve => setImmediate(resolve));

test('plot errors and retry controls use translated labels', () => {
    const {context, containers} = setup();
    context.lvText.plotsUnavailable = 'Graphiques indisponibles.';
    context.lvText.retryPlots = 'Reessayer';
    const tab = active(context);
    tab.plotError = true;
    context.lvPlotRender(tab);
    assert.match(text(containers['lv-plot']), /Graphiques indisponibles/);
    assert.equal(descendants(containers['lv-plot'])
        .find(item => item.tag === 'button').textContent, 'Reessayer');
});

test('plots attach only to exact paths and render untrusted text safely', () => {
    const {context, containers} = setup();
    const tab = active(context);
    tab.plots = {attempt: tab.progress.attempt, plots: [
        {file: 'dir/plot.png', title: '<img onerror=alert(1)>',
            description: '<script>bad</script>',
            step: {path: ['parent', 'child']}},
        {file: 'other.png', name: 'Other', step: {path: ['child']}},
        {file: '../bad.png', title: 'Bad', step: {path: ['parent']}},
        {file: 'bad.svg', title: 'SVG'},
    ]};
    context.lvProgressRender(tab);
    const progress = containers['lv-progress'];
    assert.match(text(progress), /Attempt ownership unverified/);
    assert.match(text(progress), /Other plots/);
    assert.doesNotMatch(text(progress), /Bad|SVG/);
    const tree = progress.children[1];
    const parent = tree.children[0];
    const child = parent.children.at(-1).children[0];
    const button = descendants(child).find(item => item.tag === 'button');
    assert.equal(button.textContent, '<img onerror=alert(1)>');
    button.onclick();
    const panel = containers['lv-plot'];
    assert.match(text(panel), /<script>bad<\/script>/);
    const image = descendants(panel).find(item => item.tag === 'img');
    assert.equal(image.alt, '<img onerror=alert(1)>');
    assert.match(image.src, /^api\/plot_png\?qid=group%2Ftask%20%3F&attempt=attempt%201&file=dir%2Fplot\.png&v=\d+$/);
});

test('source button retrieves and safely renders code and documentation',
    async () => {
        const {context, containers, calls} = setup();
        const tab = active(context);
        tab.progress.events[1].src_file = '/repo/recipe.py';
        tab.progress.events[1].src_line = 12;
        context.lvProgressRender(tab);
        const button = descendants(containers['lv-progress'])
            .find(item => item.tag === 'button');
        assert.equal(button.textContent, 'View source');
        button.onclick();
        assert.equal(calls[0].url,
            '/api/source?qid=group%2Ftask%20%3F&attempt=attempt%201' +
            '&file=%2Frepo%2Frecipe.py&line=12');
        calls[0].resolve({file: 'recipe.py', line: 12,
            doc: '<script>documentation</script>',
            lines: [[11, '# setup'], [12, '<script>code</script>']]});
        await settle();
        const source = containers['lv-source'];
        assert.match(text(source), /<script>documentation<\/script>/);
        assert.match(text(source), /<script>code<\/script>/);
        assert.doesNotMatch(text(source), /Source is unavailable/);
        assert.equal(descendants(source).find(item => item.tag === 'pre')
            .textContent, '   11: # setup\n   12: <script>code</script>');
    });

test('manifest polling rejects stale attempts and retries unavailable APIs',
    async () => {
        const {context, containers, calls} = setup();
        const tab = active(context);
        context.lvPollPlots(tab);
        context.lvPollPlots(tab);
        assert.equal(calls.length, 1);
        assert.equal(calls[0].url, '/api/plots?qid=group%2Ftask%20%3F' +
            '&attempt=attempt%201');
        tab.progress.attempt = 'attempt 2';
        calls[0].resolve({qid: tab.qid, attempt: 'attempt 1', plots: [
            {file: 'old.png'},
        ]});
        await settle();
        assert.equal(tab.plots, undefined);
        context.lvPollPlots(tab);
        calls[1].reject(new Error('offline'));
        await settle();
        assert.match(text(containers['lv-plot']), /Plots are unavailable/);
        descendants(containers['lv-plot']).find(item => item.tag === 'button')
            .onclick();
        calls[2].resolve({qid: tab.qid, attempt: 'attempt 2', reset: true,
            plots: [{file: 'new.png', title: 'New'}]});
        await settle();
        assert.match(text(containers['lv-progress']), /New/);
        assert.doesNotMatch(text(containers['lv-progress']), /old.png/);
        assert.match(text(containers['lv-plot']), /Select a plot/);
    });

test('late responses cannot update another task or a reopened tab', async () => {
    const {context, calls} = setup();
    const first = active(context, 'first', 'a');
    context.lvPollPlots(first);
    const second = active(context, 'second', 'b');
    context.lvPlotEpoch += 1;
    context.lvPollPlots(second);
    calls[0].resolve({qid: 'first', attempt: 'a', plots: [{file: 'a.png'}]});
    calls[1].resolve({qid: 'second', attempt: 'b', plots: [{file: 'b.png'}]});
    await settle();
    assert.equal(first.plots, undefined);
    assert.equal(second.plots.plots[0].file, 'b.png');
    context.lvPollPlots(second);
    context.lvTabs.second = {qid: 'second'};
    calls[2].resolve({qid: 'second', attempt: 'b', plots: []});
    await settle();
    assert.equal(context.lvTabs.second.plots, undefined);
});

test('a progress reset clears selection and rejects an older manifest',
    async () => {
        const {context, calls} = setup();
        const tab = active(context, 'task', 'a');
        tab.plots = {attempt: 'a', plots: [{file: 'old.png'}]};
        tab.plotSelected = 'old.png';
        context.lvPollPlots(tab);
        context.lvPollProgress(tab);
        calls[1].resolve({qid: 'task', attempt: 'a', reset: true, events: []});
        await settle();
        assert.equal(tab.plots, null);
        assert.equal(tab.plotSelected, null);
        calls[0].resolve({qid: 'task', attempt: 'a', plots: [
            {file: 'old.png'},
        ]});
        await settle();
        assert.equal(tab.plots, null);
    });

test('image failure is retryable and stale callbacks cannot affect selection',
    () => {
        const {context, containers} = setup();
        const tab = active(context);
        tab.plots = {attempt: tab.progress.attempt, plots: [
            {file: 'one.png'}, {file: 'two.png'},
        ]};
        tab.plotSelected = 'one.png';
        context.lvPlotRender(tab);
        const oldImage = descendants(containers['lv-plot'])
            .find(item => item.tag === 'img');
        tab.plotSelected = 'two.png';
        context.lvPlotRender(tab);
        oldImage.onerror();
        assert.equal(tab.plotImageFailed, undefined);
        const image = descendants(containers['lv-plot'])
            .find(item => item.tag === 'img');
        image.onerror();
        assert.match(text(containers['lv-plot']), /Plot image is unavailable/);
        descendants(containers['lv-plot']).find(item => item.tag === 'button')
            .onclick();
        const retried = descendants(containers['lv-plot'])
            .find(item => item.tag === 'img');
        assert.match(retried.src, /file=two.png&v=\d+$/);
        assert.notEqual(retried.src, image.src);
    });

test('a running task refreshes a selected PNG with an unchanged manifest',
    async () => {
        const {context, calls} = setup();
        const tab = active(context);
        tab.state = 'running';
        tab.plots = {attempt: tab.progress.attempt, plots: [{file: 'one.png'}]};
        tab.plotSelected = 'one.png';
        context.lvPlotRender(tab);
        const image = tab.plotImage;
        const previous = image.src;
        tab.plotImageUpdated = 0;
        context.lvPollPlots(tab);
        calls[0].resolve({qid: tab.qid, attempt: tab.progress.attempt,
            plots: [{file: 'one.png'}]});
        await settle();
        assert.equal(tab.plotImage, image);
        assert.notEqual(image.src, previous);
    });

test('invalid request parameters and filenames are never fetched', () => {
    const {context, calls} = setup();
    const tab = active(context, 'bad\u0000qid', 'a');
    context.lvPollPlots(tab);
    tab.qid = 'ok';
    context.lvTabs.ok = tab;
    context.lvActive = 'ok';
    tab.progress.attempt = '\ud800';
    context.lvPollPlots(tab);
    assert.equal(calls.length, 0);
    for (const filename of ['/absolute.png', '../bad.png', 'a/../bad.png',
        'bad\\name.png', 'https://example.com/a.png', 'bad.png\n', 'x.svg']) {
        assert.equal(context.lvPlotFile(filename), false, filename);
    }
});
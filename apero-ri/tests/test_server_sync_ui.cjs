const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

function setup() {
    const elements = {};
    const requests = [];
    const document = {
        getElementById(id) {
            return elements[id] ||= {style: {}, innerHTML: '', disabled: false};
        }
    };
    const window = {ARI_SERVER_SYNC: {apiUrl: '/sync/__ACTION__'}};
    let source = fs.readFileSync(path.join(__dirname,
        '../apero_ri/static/js/admin_server_sync.js'), 'utf8');
    const marker = '    // wiring\n';
    const end = source.indexOf(marker);
    assert.ok(end > 0);
    source = source.slice(0, end) + `
        window.testSync = {state: state, renderRunStatus: renderRunStatus,
                           onPlanClick: onPlanClick};
    }());`;
    vm.runInNewContext(source, {
        window, document, clearTimeout() {}, setTimeout() {},
        fetch(url, options) {
            requests.push({url, body: JSON.parse(options.body)});
            return Promise.resolve({json: () => Promise.resolve({
                success: true, resolutions: {users: {alice: 'remote'}}
            })});
        }
    });
    return {sync: window.testSync, elements, requests, document};
}

test('active runs show category progress and escape operation details', () => {
    const {sync, elements} = setup();
    sync.renderRunStatus({status: 'running', dry_run: false, progress: {
        completed: 2, total: 5, message: 'Syncing users <unsafe>'
    }});
    const html = elements['ss-run-status'].innerHTML;
    assert.match(html, /2 \/ 5 categories/);
    assert.match(html, /<progress[^>]*max="5" value="2"/);
    assert.match(html, /Syncing users &lt;unsafe&gt;/);
    assert.equal(elements['ss-run-now'].disabled, true);
    sync.renderRunStatus({status: 'running'});
    assert.match(elements['ss-run-status'].innerHTML, /Preparing/);
    assert.doesNotMatch(elements['ss-run-status'].innerHTML, / value=/);
});

test('applying decisions saves only selected rows without starting a run', async () => {
    const {sync, requests} = setup();
    sync.state.peerId = 'peer';
    sync.state.plan = {};
    const cell = {textContent: '-'};
    const input = {checked: true, getAttribute: () => 'alice',
        closest: () => ({querySelector: () => cell})};
    const selectAll = {checked: true};
    const details = {
        querySelector: () => ({value: 'remote'}),
        querySelectorAll(selector) {
            return selector.includes('data-key') ? [input] : [selectAll];
        }
    };
    const button = {disabled: false, closest: () => details,
        getAttribute: () => 'users'};
    const event = {target: {closest: selector =>
        selector.startsWith('button') ? button : null}};
    await sync.onPlanClick(event);
    assert.equal(requests.length, 1);
    assert.equal(requests[0].url, '/sync/resolve');
    assert.equal(requests[0].body.resolution, 'remote');
    assert.equal(cell.textContent, 'take remote');
    assert.equal(input.checked, false);
    assert.equal(selectAll.checked, false);
    assert.equal(button.disabled, false);
});
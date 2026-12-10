const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

const source = fs.readFileSync(path.join(__dirname,
    '../apero_ri/static/js/admin_apero_profiles.js'), 'utf8');
const profileTemplate = fs.readFileSync(path.join(__dirname,
    '../apero_ri/templates/admin/apero_profiles.html'), 'utf8');

function setup() {
    const elements = new Map();
    const windowListeners = {};
    let confirmations = 0;
    function element(id = '') {
        let value = '';
        const listeners = {};
        return {
            id, style: {}, disabled: false, checked: false, options: [],
            classList: {contains: () => false, toggle() {}},
            get value() { return value; },
            set value(next) { value = next; },
            set innerHTML(html) { this.options = []; this.html = html; },
            get innerHTML() { return this.html || ''; },
            appendChild(child) { this.options.push(child); },
            addEventListener(type, callback) {
                (listeners[type] ||= []).push(callback);
            },
            dispatchEvent(event) {
                this.lastEvent = event.type;
                (listeners[event.type] || []).forEach(callback => callback(event));
            },
            setAttribute(name, next) { this[name] = next; },
            focus() { document.activeElement = this; },
            select() { this.selectionRequested = true; },
            scrollIntoView() { this.scrolledIntoView = true; },
        };
    }
    const document = {
        getElementById(id) {
            if (!elements.has(id)) elements.set(id, element(id));
            return elements.get(id);
        },
        querySelector: () => null,
        createElement: () => element(),
        createTextNode: text => ({textContent: text}),
        body: {style: {overflow: 'auto'}},
    };
    const window = {addEventListener(type, callback) {
        windowListeners[type] = callback;
    }, ARI_APERO_PROFILES: {
        labels: {
            FIND_REQUIRED: 'Enter search text', BEFORE: 'Before', AFTER: 'After',
            NO_CHANGES: 'No matching paths', PREVIEW_STALE: 'Preview again',
            RESOLVE_DB: 'Test all sections', RESOLVE_HOST: 'Host',
            RESOLVE_UNMAPPED: 'Unmapped', RESOLVE_MISMATCH: 'Wrong instrument',
        }, validateUrl: '/validate',
        listTablesUrl: '/tables',
        sciProfileData: {'spirou_v8.yaml': {}},
    }};
    const requests = [];
    // Keep the real editor logic, isolating workflow rendering and bootstrap.
    const marker = '    /* -- Event listeners';
    const end = source.indexOf(marker);
    assert.ok(end > 0);
    const inputStart = source.indexOf('    profileInstrumentSelect.addEventListener');
    const inputEnd = source.indexOf('    DB_TEXT_FIELDS.forEach(', inputStart);
    const unloadStart = source.indexOf("    window.addEventListener('beforeunload'");
    const unloadEnd = source.indexOf('    /* -- Init ', unloadStart);
    assert.ok(inputStart > 0 && inputEnd > inputStart);
    assert.ok(unloadStart > 0 && unloadEnd > unloadStart);
    const handlers = source.slice(inputStart, inputEnd)
        + source.slice(unloadStart, unloadEnd);
    const instrumented = source.slice(0, end) + `
        updateWorkflowState = function () {};
        renderDraftGroups = function () {};
        loadDbDefinitionOptions = function () {};
        syncTunnelVisibility = function () {};
        updateSciPreview = function () {};
        showFieldValidation = function (el, valid, message) {
            el.result = {valid: valid, message: message};
        };
        ${handlers}
        window.editor = {
            updateDefaultTableSuffixes, refreshTablesFromProfileName,
            setDefaultTableFilters, setTableOptions, replaceDataPaths,
            previewDataPaths, invalidatePathReplacementPreview,
            openPathReplacement, closePathReplacement,
            validatePathNow, testPaths, resetPathTools, PATH_FIELDS,
            tableFilterEdited, enterDuplicateMode, collectFormData,
            markDirty, guardUnsaved,
            applyResolvedProfile,
            isDirty() { return formDirty; },
            setCurrentInstrument(value) {
                currentInstrument = value;
                profileInstrumentSelect.value = value;
            },
            setDatabaseOptions(local, tunnels) {
                dbLocalOptions = local;
                dbTunnelOptions = tunnels;
            },
            setPassed() { tablesTestPassed = true; },
            passed() { return tablesTestPassed; },
            allPassed() { return [dbTestPassed, tablesTestPassed, pathsTestPassed]; },
        };
    })();`;
    vm.runInNewContext(instrumented, {
        window, document, Event, setTimeout, clearTimeout,
        confirm() { confirmations++; return false; },
        fetch(url, options) {
            requests.push({url, options});
            return Promise.resolve({json: () => Promise.resolve({
                success: true, valid: true,
                tables: ['calib_new', 'calib_old'],
            })});
        },
    });
    return {editor: window.editor, elements, requests,
        confirmations: () => confirmations,
        beforeUnload: windowListeners.beforeunload,
        get: document.getElementById};
}

test('only an open profile editor tracks unsaved changes', () => {
    const {editor, get, confirmations, beforeUnload} = setup();
    get('form-section').style.display = 'none';
    get('profile-name').dispatchEvent(new Event('input'));
    assert.equal(editor.isDirty(), false);
    assert.equal(editor.guardUnsaved(), true);
    assert.equal(confirmations(), 0);
    const event = {preventDefault() { this.prevented = true; }};
    beforeUnload(event);
    assert.equal(event.prevented, undefined);

    get('form-section').style.display = '';
    get('profile-name').dispatchEvent(new Event('input'));
    assert.equal(editor.isDirty(), true);
    assert.equal(editor.guardUnsaved(), false);
    assert.equal(confirmations(), 1);
    beforeUnload(event);
    assert.equal(event.prevented, true);
});

test('queue-host path guidance allows a distinct RI profile name', () => {
    assert.match(profileTemplate, /RI profile name may differ/);
    assert.doesNotMatch(profileTemplate, /directory name must match/);
});

test('name changes clear stale selections but preserve custom filters', () => {
    const {editor, get} = setup();
    editor.setDefaultTableFilters('old');
    editor.setTableOptions(['calib_old', 'calib_new'], true);
    get('profile-tbl-calib').value = 'calib_old';
    get('profile-tbl-log').value = 'manual_log';
    get('profile-tbl-suffix-log').value = 'manual_log';
    editor.tableFilterEdited.LOG_TABLENAME = true;
    editor.setPassed();
    get('profile-name').value = 'new';
    editor.updateDefaultTableSuffixes();
    assert.equal(get('profile-tbl-calib').value, 'calib_new');
    assert.equal(get('profile-tbl-log').value, 'manual_log');
    assert.equal(get('profile-tbl-suffix-log').value, 'manual_log');
    assert.equal(editor.passed(), false);
    // A sole table with the wrong suffix must not be reselected.
    editor.setTableOptions(['calib_old'], true);
    get('profile-tbl-calib').value = '';
    editor.updateDefaultTableSuffixes();
    assert.equal(get('profile-tbl-calib').value, '');
});

test('explicit refresh reloads tables and resets custom filters', async () => {
    const {editor, get, requests} = setup();
    get('profile-name').value = 'new';
    get('profile-tbl-calib').value = 'calib_old';
    get('profile-tbl-prefix-calib').value = 'custom_';
    editor.tableFilterEdited.CALIB_TABLENAME = true;
    await editor.refreshTablesFromProfileName();
    assert.equal(requests[0].url, '/tables');
    assert.equal(get('profile-tbl-calib').value, 'calib_new');
    assert.equal(get('profile-tbl-prefix-calib').value, 'calib_');
    assert.equal(editor.tableFilterEdited.CALIB_TABLENAME, false);
});

test('replacement is literal, replaces all occurrences, and only edits paths', () => {
    const {editor, get} = setup();
    get('paths-replace-from').value = 'a.*';
    get('paths-replace-to').value = '$&';
    get('profile-path-raw').value = '/a.*/a.*/raw';
    get('profile-path-red').value = '/unchanged/red';
    get('profile-path-critical-check').value = '/a.*/disabled';
    get('profile-path-critical-check').disabled = true;
    get('profile-name').value = 'a.*';
    get('profile-db-name').value = 'a.*';
    editor.previewDataPaths();
    assert.equal(get('profile-path-raw').value, '/a.*/a.*/raw');
    assert.equal(get('paths-replace-count').textContent, '1');
    assert.equal(get('btn-paths-replace').disabled, false);
    editor.replaceDataPaths();
    assert.equal(get('profile-path-raw').value, '/$&/$&/raw');
    assert.equal(get('profile-path-raw').lastEvent, 'input');
    assert.equal(get('profile-path-red').lastEvent, undefined);
    assert.equal(get('profile-path-critical-check').value, '/a.*/disabled');
    assert.equal(get('profile-name').value, 'a.*');
    assert.equal(get('profile-db-name').value, 'a.*');
    get('paths-replace-to').value = '';
    get('paths-replace-from').value = '$&';
    editor.previewDataPaths();
    editor.replaceDataPaths();
    assert.equal(get('profile-path-raw').value, '///raw');
});

test('opening, previewing, and canceling never mutate form paths', () => {
    const {editor, get} = setup();
    get('profile-path-raw').value = '/old/raw';
    get('paths-replace-from').value = 'old';
    get('paths-replace-to').value = 'new';
    editor.openPathReplacement();
    assert.equal(get('paths-advanced').style.display, 'flex');
    assert.equal(get('btn-paths-replace').disabled, true);
    editor.previewDataPaths();
    editor.closePathReplacement();
    editor.replaceDataPaths();
    assert.equal(get('paths-advanced').style.display, 'none');
    assert.equal(get('profile-path-raw').value, '/old/raw');
    editor.openPathReplacement();
    assert.equal(get('btn-paths-replace').disabled, true);
    assert.equal(get('paths-replace-preview').hidden, true);
});

test('changing replacements or paths prevents applying an outdated preview', () => {
    const {editor, get} = setup();
    get('profile-path-raw').value = '/old/raw';
    get('paths-replace-from').value = 'old';
    get('paths-replace-to').value = 'new';
    editor.previewDataPaths();
    get('paths-replace-to').value = 'different';
    editor.replaceDataPaths();
    assert.equal(get('profile-path-raw').value, '/old/raw');
    assert.equal(get('btn-paths-replace').disabled, true);
    assert.equal(get('paths-replace-status').textContent, 'Preview again');
    editor.previewDataPaths();
    get('profile-path-raw').value = '/old/edited';
    editor.replaceDataPaths();
    assert.equal(get('profile-path-raw').value, '/old/edited');
    assert.equal(get('btn-paths-replace').disabled, true);
});

test('empty searches, unchanged replacements, and no matches cannot apply', () => {
    const {editor, get} = setup();
    get('profile-path-raw').value = '/old/raw';
    editor.previewDataPaths();
    assert.equal(get('paths-replace-status').textContent, 'Enter search text');
    assert.equal(get('btn-paths-replace').disabled, true);
    for (const [from, to] of [['old', 'old'], ['absent', 'new']]) {
        get('paths-replace-from').value = from;
        get('paths-replace-to').value = to;
        editor.previewDataPaths();
        assert.equal(get('paths-replace-status').textContent, 'No matching paths');
        assert.equal(get('btn-paths-replace').disabled, true);
    }
    assert.equal(get('profile-path-raw').value, '/old/raw');
});

test('creation is opt-in and never sent for the optional log file', async () => {
    const {editor, requests} = setup();
    await editor.validatePathNow('profile-path-raw', '/raw', false);
    await editor.validatePathNow('profile-path-red', '/red', true);
    await editor.validatePathNow('profile-path-trigger-log', '/log.txt', true);
    assert.equal(requests[0].url, '/validate?path=%2Fraw');
    assert.equal(requests[0].options, undefined);
    assert.equal(requests[1].options.method, 'POST');
    assert.deepEqual(JSON.parse(requests[1].options.body),
        {path: '/red', create: true});
    assert.equal(requests[2].url, '/validate?path=%2Flog.txt&kind=file');
    assert.equal(requests[2].options, undefined);
});

test('duplicate mode can target another instrument', () => {
    const {editor, get} = setup();
    const profile = {
        name: 'default', groups: ['staff'], apero_version: '0.8.001',
        reduction_server: 'maestria', DATABASE_SOURCE: 'local',
        queue_drs_uconfig: '/remote/default',
        DATABASE_LOCAL_NAME: 'main', DATABASE_USERNAME: 'user',
        DATABASE_PASSWORD: 'secret', DATABASE_NAME: 'database',
    };
    editor.setCurrentInstrument('SPIROU');
    editor.enterDuplicateMode(profile, 'default_copy');
    assert.equal(get('profile-instrument-field').style.display, '');
    assert.equal(get('profile-queue-uconfig').value, '');
    get('profile-queue-uconfig').value = '/remote/default_copy';
    assert.equal(editor.collectFormData().queue_drs_uconfig,
        '/remote/default_copy');
    get('profile-instrument').value = 'NIRPS';
    assert.equal(editor.collectFormData().instrument, 'NIRPS');
});

test('resolver fills editable fields without bypassing tests or raw selection', () => {
    const {editor, get} = setup();
    editor.setCurrentInstrument('SPIROU');
    get('form-section').style.display = '';
    get('profile-path-raw').value = '/manual/raw';
    editor.setPassed();
    editor.applyResolvedProfile({
        name: 'science', version: '0.9.1', instrument: 'SPIROU',
        queue_drs_uconfig: '/remote/science',
        database: {username: 'user', password: 'pass', name: 'db', host: 'dbhost'},
        tables: {CALIB: 'calib_science'}, paths: {RAW: '/ignore', RED: '/local/red'},
        unmapped: ['PP'],
    });
    assert.equal(get('profile-name').value, 'science');
    assert.equal(get('profile-path-raw').value, '/manual/raw');
    assert.equal(get('profile-path-red').value, '/local/red');
    assert.equal(get('profile-tbl-calib').value, 'calib_science');
    assert.equal(get('profile-queue-uconfig').value, '');
    assert.equal(get('profile-instrument-profile').value, 'spirou_v8.yaml');
    assert.deepEqual(Array.from(editor.allPassed()), [false, false, false]);
    assert.match(get('resolve-summary').textContent, /Unmapped: PP/);
    assert.equal(editor.isDirty(), true);
    get('resolve-queue').checked = true;
    editor.applyResolvedProfile({name: 'science', version: '0.8',
        instrument: 'SPIROU', queue_drs_uconfig: '/remote/science'});
    assert.equal(get('profile-queue-uconfig').value, '/remote/science');
});

test('resolver selects only an unambiguous non-local database definition', () => {
    const {editor, get} = setup();
    editor.setCurrentInstrument('SPIROU');
    editor.setDatabaseOptions([
        {name: 'main', DATABASE_HOST: 'dbhost', DATABASE_NAME: 'db'},
    ], []);
    editor.applyResolvedProfile({name: 'science', version: '0.8',
        instrument: 'SPIROU', database: {host: 'dbhost', name: 'db'}});
    assert.equal(get('profile-db-definition-name').value, 'main');
    get('profile-db-definition-name').value = '';
    editor.applyResolvedProfile({name: 'science', version: '0.8',
        instrument: 'SPIROU', database: {host: 'localhost', name: 'db'}});
    assert.equal(get('profile-db-definition-name').value, '');
});

test('incomplete forms never begin creating directories', () => {
    const {editor, get, requests} = setup();
    get('paths-create-missing').checked = true;
    get('profile-path-raw').value = '/raw';
    editor.testPaths();
    assert.equal(requests.length, 0);
    editor.resetPathTools();
    assert.equal(get('paths-create-missing').checked, false);
    assert.equal(get('paths-advanced').style.display, 'none');
});

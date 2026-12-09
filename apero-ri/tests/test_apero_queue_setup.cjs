const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const template = fs.readFileSync(path.join(__dirname,
    '../apero_ri/templates/admin/apero_queue_setup.html'), 'utf8');

function setup() {
    const nodes = new Map();
    const radios = {};
    function element(id) {
        if (!nodes.has(id)) nodes.set(id, {
            value: '', checked: false, hidden: false, style: {},
            appendChild() {}, scrollIntoView() {},
        });
        return nodes.get(id);
    }
    for (const name of ['single', 'shared', 'standard', 'alliance']) {
        const group = name === 'single' || name === 'shared' ? 'queue' : 'net';
        let checked = name === 'single' || name === 'standard';
        radios[name] = {
            value: name,
            get checked() { return checked; },
            set checked(value) {
                checked = value;
                if (value) {
                    for (const [other, radio] of Object.entries(radios)) {
                        if (other !== name && radio.group === group) {
                            radio.checked = false;
                        }
                    }
                }
            },
            group,
        };
    }
    const document = {
        getElementById: element,
        createElement: () => ({}),
        querySelector(selector) {
            const names = selector.includes('aqsQueueMode')
                ? ['single', 'shared'] : ['standard', 'alliance'];
            return names.map(name => radios[name]).find(radio =>
                selector.includes(':checked') ? radio.checked
                    : selector.includes('value="' + radio.value + '"'));
        },
        querySelectorAll: () => [],
    };
    const context = {document, window: {}, aqsRenderBlocked() {},
        aqsUpdateNetworkMode() {}, aqsDefaultBlocked: []};
    vm.createContext(context);
    const profiles = template.slice(template.indexOf('function aqsRenderProfiles('),
        template.indexOf('function aqsRenderHosts('));
    const form = template.slice(template.indexOf('function aqsPayload('),
        template.indexOf('async function aqsSimple('));
    vm.runInContext(`let aqsProfiles = [], aqsRows = [], aqsEditingName = '',
        aqsLegacyConfig = '', aqsLegacyProfile = '';
        ${profiles}\n${form}\nwindow.editor = {aqsRenderProfiles,
        aqsProfileChanged, aqsPayload, aqsEdit, aqsResetForm,
        setRows(rows) { aqsRows = rows; }};`, context);
    return {editor: context.window.editor, element, radios};
}

test('new shared queue uses the selected profile path', () => {
    const {editor, element, radios} = setup();
    editor.aqsRenderProfiles([{instrument: 'SPIROU', profile_id: 'p',
        queue_drs_uconfig: '/remote/p'}]);
    element('aqsProfile').value = 'SPIROU|p';
    editor.aqsProfileChanged();
    assert.equal(radios.shared.checked, true);
    assert.equal(element('aqsDrsUconfig').value, '/remote/p');
    assert.equal(element('aqsDrsUconfigField').hidden, false);
    assert.equal(editor.aqsPayload().use_profile_uconfig, true);
    assert.equal(editor.aqsPayload().drs_uconfig, '');
    radios.single.checked = true;
    assert.equal(editor.aqsPayload().use_profile_uconfig, false);
});

test('editing a legacy shared queue preserves it until profile migration', () => {
    const {editor, element} = setup();
    const profile = {instrument: 'SPIROU', profile_id: 'p'};
    editor.aqsRenderProfiles([profile]);
    editor.setRows([{name: 'q', definition: {...profile,
        drs_uconfig: '/old/p', use_profile_uconfig: false}}]);
    editor.aqsEdit(0);
    assert.equal(element('aqsDrsUconfig').value, '/old/p');
    assert.equal(editor.aqsPayload().drs_uconfig, '/old/p');
    assert.equal(editor.aqsPayload().use_profile_uconfig, false);
    profile.queue_drs_uconfig = '/new/p';
    editor.aqsRenderProfiles([profile]);
    assert.equal(element('aqsDrsUconfig').value, '/new/p');
    assert.equal(editor.aqsPayload().use_profile_uconfig, true);
    assert.equal(editor.aqsPayload().drs_uconfig, '');
});
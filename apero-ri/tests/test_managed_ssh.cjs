const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {test} = require('node:test');

function client(response) {
    const window = {
        managedSshUrl: '/api/admin/ssh/list', addEventListener() {},
        managedSshMessages: {
            HTTP_ERROR: 'HTTP {status} for {action}: {detail}',
            SESSION_EXPIRED: 'Sign in again'
        }
    };
    const document = {getElementById() {}, addEventListener() {}};
    let source = fs.readFileSync(path.join(__dirname,
        '../apero_ri/static/js/admin_managed_ssh.js'), 'utf8');
    const end = source.indexOf('    function report(error)');
    assert.ok(end > 0);
    source = source.slice(0, end) + 'window.testApi = api;})();';
    class DOMParser {
        parseFromString() {
            return {querySelector: () => ({textContent: 'Gateway Timeout'})};
        }
    }
    vm.runInNewContext(source, {
        window, document, DOMParser,
        fetch: async () => ({ok: true, status: 200, statusText: 'OK',
            text: async () => '{"ok":true}', ...response})
    });
    return window.testApi;
}

test('successful JSON responses remain usable', async () => {
    const result = await client()('list');
    assert.equal(result.ok, true);
});

test('HTML proxy errors retain the HTTP status instead of JSON syntax errors', async () => {
    const api = client({ok: false, status: 504, statusText: 'Gateway Timeout',
        text: async () => '<!doctype html><h1>Gateway Timeout</h1>'});
    await assert.rejects(api('test', {name: 'venus'}), error => {
        assert.match(error.message, /HTTP 504 for test: Gateway Timeout/);
        assert.doesNotMatch(error.message, /Unexpected token/);
        return true;
    });
});

test('redirected login pages explain session expiry', async () => {
    const api = client({redirected: true, url: 'https://ari.example/login',
        text: async () => '<!doctype html><title>Login</title>'});
    await assert.rejects(api('test', {name: 'venus'}), /Sign in again/);
});

test('JSON backend errors expose the logged reference', async () => {
    const api = client({ok: false, status: 500,
        text: async () => JSON.stringify({ok: false,
            message: 'SSH operation failed', reference: 'error-123'})});
    await assert.rejects(api('test', {name: 'venus'}),
                         /SSH operation failed \[error-123\]/);
});

test('HTTPS errors retain the code for the manual setup action', async () => {
    const api = client({ok: false, status: 400,
        text: async () => JSON.stringify({ok: false,
            error: 'ssh_https_required',
            message: 'Use manual setup commands.'})});
    await assert.rejects(api('trust', {name: 'venus'}), error => {
        assert.equal(error.code, 'ssh_https_required');
        return true;
    });
});
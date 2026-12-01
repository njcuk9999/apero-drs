/* ==========================================================================
   aperocore gui - state summary buttons

   GUI.summary(container, rows, opts) draws one row of "STATE: count"
   buttons per entry of rows (e.g. apero_queue: groups and tasks; pogos_gui:
   runs). A click calls opts.onPick(state, row) - pages use it to filter to
   that state. Self-contained (needs only gui_summary.css) so pages with
   their own scripts can load it on its own.

   rows: list of {label, states (list, 'all' = every item), counts
         (state -> count), total (the 'all' count), unit (e.g. 'task',
         pluralised; optional), outline (bool, outlined buttons), kind (any
         value passed back to onPick)}
   opts: {active: the highlighted state or '' (none), onPick: function}
   ========================================================================== */
var GUI = window.GUI || {};
window.GUI = GUI;

GUI.summaryEsc = function (text) {
    return String(text).replace(/[&<>"']/g, function (ch) {
        return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
                "'": '&#39;'}[ch];
    });
};

GUI.summary = function (container, rows, opts) {
    if (typeof container === 'string') {
        container = document.getElementById(container);
    }
    if (!container) { return; }
    opts = opts || {};
    var esc = GUI.summaryEsc;
    var ncol = 0;
    var html = '';
    rows.forEach(function (row, rowIndex) {
        ncol = Math.max(ncol, row.states.length);
        html += '<span class="gui-summary-label">' + esc(row.label) +
            '</span>';
        row.states.forEach(function (state, index) {
            var count = state === 'all' ? (row.total || 0) :
                ((row.counts || {})[state] || 0);
            var unit = row.unit ? ' ' + row.unit + (count === 1 ? '' : 's') :
                '';
            var cls = 'gui-summary-btn s-' + state.replace(/\s+/g, '-') +
                (row.outline ? ' outline' : '') +
                (opts.active === state ? ' active' : '');
            html += '<button type="button" class="' + cls +
                '" data-row="' + rowIndex + '" data-state="' + esc(state) +
                '">' + esc(state.toUpperCase()) + ': ' + count + esc(unit) +
                '</button>';
        });
        // pad short rows so the next row starts on its own line
        for (var pad = row.states.length; pad < ncol; pad++) {
            html += '<span></span>';
        }
    });
    container.classList.add('gui-summary');
    container.style.gridTemplateColumns = 'auto repeat(' + ncol +
        ', max-content)';
    container.innerHTML = html;
    container.querySelectorAll('.gui-summary-btn').forEach(function (btn) {
        btn.onclick = function () {
            if (opts.onPick) {
                opts.onPick(btn.getAttribute('data-state'),
                            rows[parseInt(btn.getAttribute('data-row'), 10)]);
            }
        };
    });
};

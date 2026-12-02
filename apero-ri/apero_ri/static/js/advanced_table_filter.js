/* Shared editable multi-column advanced filtering for ARI tables. */
(function () {
    'use strict';

    var instanceCount = 0;

    function normalizeColumns(columns) {
        return (columns || []).filter(function (column) {
            return column && String(column.key || column.id || '').trim();
        }).map(function (column) {
            var key = String(column.key || column.id).trim();
            return {
                key: key,
                label: String(column.label || key),
                type: String(column.type || 'string').toLowerCase()
            };
        });
    }

    function cloneConditions(conditions) {
        return (conditions || []).map(function (condition) {
            return {
                column: String(condition.column || ''),
                mode: String(condition.mode || 'value'),
                value: String(condition.value || ''),
                value2: String(condition.value2 || '')
            };
        });
    }

    function isRangeType(type) {
        return ['number', 'int', 'float', 'date', 'datetime', 'night']
            .indexOf(String(type || '').toLowerCase()) !== -1;
    }

    function numericValue(value) {
        if (value === null || value === undefined || value === '') {
            return null;
        }
        var parsed = Number(value);
        return isFinite(parsed) ? parsed : null;
    }

    function dateValue(value, endOfDay) {
        var raw = String(value || '').trim();
        if (!raw) return null;
        var timestamp = Date.parse(raw.length === 10
            ? raw + (endOfDay ? 'T23:59:59Z' : 'T00:00:00Z')
            : raw);
        return isNaN(timestamp) ? null : timestamp;
    }

    function createButton(className, label, icon) {
        var button = document.createElement('button');
        button.type = 'button';
        button.className = className;
        if (icon) {
            var glyph = document.createElement('i');
            glyph.className = icon;
            button.appendChild(glyph);
            button.appendChild(document.createTextNode(' '));
        }
        button.appendChild(document.createTextNode(label));
        return button;
    }

    function create(options) {
        options = options || {};
        var id = 'ari-advanced-filter-' + (++instanceCount);
        var columns = normalizeColumns(
            typeof options.columns === 'function'
                ? options.columns()
                : options.columns
        );
        var conditions = [];
        var appliedConditions = [];
        var openButton = options.openButton || null;
        var clearButton = options.clearButton || null;
        var ownsOpenButton = false;
        var ownsClearButton = false;
        var controls = options.controls || null;
        var label = options.label || 'Advanced filter';
        var onChange = typeof options.onChange === 'function'
            ? options.onChange
            : function () {};
        var overlay = null;
        var list = null;
        var error = null;

        if (!openButton && controls) {
            openButton = createButton(
                'ari-btn ari-btn--sm ari-btn--secondary',
                label,
                'fa-solid fa-sliders'
            );
            controls.appendChild(openButton);
            ownsOpenButton = true;
        }
        if (!clearButton && controls) {
            clearButton = createButton(
                'ari-btn ari-btn--sm ari-btn--secondary',
                'Clear advanced filter',
                'fa-solid fa-filter-circle-xmark'
            );
            clearButton.style.display = 'none';
            controls.appendChild(clearButton);
            ownsClearButton = true;
        }

        function columnByKey(key) {
            for (var index = 0; index < columns.length; index += 1) {
                if (columns[index].key === key) return columns[index];
            }
            return null;
        }

        function syncControls() {
            var active = appliedConditions.length > 0;
            if (clearButton) clearButton.style.display = active ? '' : 'none';
            if (openButton) {
                openButton.setAttribute('aria-expanded', overlay
                    && overlay.style.display !== 'none' ? 'true' : 'false');
                openButton.title = active
                    ? 'Edit ' + appliedConditions.length
                        + ' advanced filter condition(s)'
                    : label;
                var text = active
                    ? 'Edit advanced filter (' + appliedConditions.length + ')'
                    : label;
                if (openButton.dataset.advancedManaged === '1'
                        || ownsOpenButton) {
                    openButton.innerHTML = '<i class="fa-solid fa-sliders"></i> ';
                    openButton.appendChild(document.createTextNode(text));
                }
            }
        }

        function showError(message) {
            if (!error) return;
            error.textContent = message || '';
            error.style.display = message ? '' : 'none';
        }

        function addSelect(className) {
            var select = document.createElement('select');
            select.className = className;
            return select;
        }

        function bindConditionRow(condition, row) {
            var columnField = document.createElement('label');
            columnField.className = 'ari-adv-filter__field';
            var columnLabel = document.createElement('span');
            columnLabel.textContent = 'Column';
            columnField.appendChild(columnLabel);
            var columnSelect = addSelect('ari-input ari-input--sm');
            var placeholder = document.createElement('option');
            placeholder.value = '';
            placeholder.textContent = 'Select a column';
            columnSelect.appendChild(placeholder);
            columns.forEach(function (column) {
                var option = document.createElement('option');
                option.value = column.key;
                option.textContent = column.label;
                option.selected = condition.column === column.key;
                columnSelect.appendChild(option);
            });
            columnField.appendChild(columnSelect);
            row.appendChild(columnField);

            var dynamic = document.createElement('div');
            dynamic.className = 'ari-adv-filter__dynamic';
            row.appendChild(dynamic);

            function renderDynamic() {
                dynamic.innerHTML = '';
                condition.column = String(columnSelect.value || '');
                var column = columnByKey(condition.column);
                if (!column) return;
                var rangeType = isRangeType(column.type);
                var modeLabel = document.createElement('label');
                modeLabel.className = 'ari-adv-filter__field';
                var modeText = document.createElement('span');
                modeText.textContent = 'Match';
                modeLabel.appendChild(modeText);
                var modeSelect = addSelect('ari-input ari-input--sm');
                var modes = rangeType
                    ? [['value', 'Value'], ['between', 'Between']]
                    : [['contains', 'Contains'], ['value', 'Exact value']];
                modes.forEach(function (entry) {
                    var option = document.createElement('option');
                    option.value = entry[0];
                    option.textContent = entry[1];
                    modeSelect.appendChild(option);
                });
                if (!modes.some(function (entry) {
                    return entry[0] === condition.mode;
                })) {
                    condition.mode = modes[0][0];
                }
                modeSelect.value = condition.mode;
                modeLabel.appendChild(modeSelect);
                dynamic.appendChild(modeLabel);

                function appendValue(labelText, property) {
                    var field = document.createElement('label');
                    field.className = 'ari-adv-filter__field';
                    var text = document.createElement('span');
                    text.textContent = labelText;
                    field.appendChild(text);
                    var input = document.createElement('input');
                    input.className = 'ari-input ari-input--sm';
                    input.type = column.type === 'date'
                            || column.type === 'datetime'
                            || column.type === 'night'
                        ? 'date' : rangeType ? 'number' : 'text';
                    if (rangeType && input.type === 'number') {
                        input.step = 'any';
                    }
                    input.value = condition[property];
                    input.addEventListener('input', function () {
                        condition[property] = String(input.value || '');
                    });
                    field.appendChild(input);
                    dynamic.appendChild(field);
                }

                appendValue(condition.mode === 'between' ? 'From' : 'Value',
                            'value');
                if (condition.mode === 'between') {
                    appendValue('To', 'value2');
                }
                modeSelect.addEventListener('change', function () {
                    condition.mode = String(modeSelect.value || 'value');
                    renderDynamic();
                });
            }

            columnSelect.addEventListener('change', renderDynamic);
            renderDynamic();
        }

        function renderConditions() {
            if (!list) return;
            list.innerHTML = '';
            if (!conditions.length) {
                conditions.push({
                    column: '', mode: 'value', value: '', value2: ''
                });
            }
            conditions.forEach(function (condition, index) {
                var row = document.createElement('div');
                row.className = 'ari-adv-filter__condition';
                bindConditionRow(condition, row);
                var remove = createButton(
                    'ari-btn ari-btn--sm ari-btn--secondary '
                        + 'ari-adv-filter__remove',
                    '',
                    'fa-solid fa-trash-can'
                );
                remove.title = 'Remove condition';
                remove.setAttribute('aria-label', 'Remove condition');
                remove.addEventListener('click', function () {
                    conditions.splice(index, 1);
                    renderConditions();
                });
                row.appendChild(remove);
                list.appendChild(row);
            });
        }

        function buildOverlay() {
            overlay = document.createElement('div');
            overlay.className = 'ari-adv-filter-overlay';
            overlay.id = id;
            overlay.style.display = 'none';
            overlay.setAttribute('role', 'dialog');
            overlay.setAttribute('aria-modal', 'true');
            overlay.setAttribute('aria-labelledby', id + '-title');

            var backdrop = document.createElement('div');
            backdrop.className = 'ari-adv-filter-overlay__backdrop';
            overlay.appendChild(backdrop);

            var dialog = document.createElement('div');
            dialog.className = 'ari-adv-filter-overlay__dialog';
            overlay.appendChild(dialog);

            var header = document.createElement('header');
            header.className = 'ari-adv-filter-overlay__header';
            var title = document.createElement('h3');
            title.id = id + '-title';
            title.innerHTML = '<i class="fa-solid fa-sliders"></i> ';
            title.appendChild(document.createTextNode(label));
            header.appendChild(title);
            var close = createButton(
                'ari-adv-filter-overlay__close',
                '',
                'fa-solid fa-xmark'
            );
            close.title = 'Close';
            close.setAttribute('aria-label', 'Close advanced filter');
            header.appendChild(close);
            dialog.appendChild(header);

            var body = document.createElement('div');
            body.className = 'ari-adv-filter-overlay__body';
            var intro = document.createElement('p');
            intro.className = 'ari-adv-filter__intro';
            intro.textContent = 'Add any number of column conditions. All conditions must match.';
            body.appendChild(intro);
            list = document.createElement('div');
            list.className = 'ari-adv-filter__list';
            body.appendChild(list);
            var add = createButton(
                'ari-btn ari-btn--sm ari-btn--secondary',
                'Add condition',
                'fa-solid fa-plus'
            );
            add.className += ' ari-adv-filter__add';
            body.appendChild(add);
            error = document.createElement('div');
            error.className = 'ari-adv-filter__error';
            error.style.display = 'none';
            error.setAttribute('role', 'alert');
            body.appendChild(error);
            dialog.appendChild(body);

            var footer = document.createElement('footer');
            footer.className = 'ari-adv-filter-overlay__footer';
            var cancel = createButton(
                'ari-btn ari-btn--secondary', 'Cancel', null
            );
            var apply = createButton(
                'ari-btn ari-btn--primary', 'Apply filter', null
            );
            footer.appendChild(cancel);
            footer.appendChild(apply);
            dialog.appendChild(footer);
            document.body.appendChild(overlay);

            function closeOverlay() {
                overlay.style.display = 'none';
                syncControls();
                if (openButton) openButton.focus();
            }
            close.addEventListener('click', closeOverlay);
            cancel.addEventListener('click', closeOverlay);
            backdrop.addEventListener('click', closeOverlay);
            add.addEventListener('click', function () {
                conditions.push({
                    column: '', mode: 'value', value: '', value2: ''
                });
                renderConditions();
            });
            apply.addEventListener('click', function () {
                var next = cloneConditions(conditions).filter(function (item) {
                    var valueMissing = !String(item.value || '').trim();
                    return item.column && !valueMissing
                        && (item.mode !== 'between'
                            || String(item.value2 || '').trim());
                });
                if (!next.length) {
                    showError('Enter at least one complete condition.');
                    return;
                }
                appliedConditions = next;
                closeOverlay();
                onChange(appliedConditions.slice());
            });
            document.addEventListener('keydown', function (event) {
                if (event.key === 'Escape'
                        && overlay.style.display !== 'none') {
                    closeOverlay();
                }
            });
        }

        function conditionMatches(row, condition) {
            var column = columnByKey(condition.column);
            if (!column) return true;
            var raw = row[condition.column];
            var type = column.type;
            if (isRangeType(type)) {
                var cell = ['date', 'datetime', 'night'].indexOf(type) !== -1
                    ? dateValue(raw, false)
                    : numericValue(raw);
                if (cell === null) return false;
                var first = type === 'date' || type === 'datetime'
                        || type === 'night'
                    ? dateValue(condition.value, false)
                    : numericValue(condition.value);
                if (first === null) return false;
                if (condition.mode === 'between') {
                    var second = type === 'date' || type === 'datetime'
                            || type === 'night'
                        ? dateValue(condition.value2, true)
                        : numericValue(condition.value2);
                    if (second === null) return false;
                    var lower = Math.min(first, second);
                    var upper = Math.max(first, second);
                    return cell >= lower && cell <= upper;
                }
                return cell === first;
            }
            var haystack = raw === null || raw === undefined
                ? '' : String(raw).toLowerCase();
            var needle = String(condition.value || '').toLowerCase();
            return condition.mode === 'value'
                ? haystack === needle
                : haystack.indexOf(needle) !== -1;
        }

        function matches(row) {
            return appliedConditions.every(function (condition) {
                return conditionMatches(row, condition);
            });
        }

        function open() {
            if (typeof options.columns === 'function') {
                columns = normalizeColumns(options.columns());
            }
            conditions = cloneConditions(appliedConditions);
            showError('');
            overlay.style.display = '';
            renderConditions();
            syncControls();
            var first = overlay.querySelector('select, input, button');
            if (first) first.focus();
        }

        function clear() {
            appliedConditions = [];
            conditions = [];
            syncControls();
            onChange(appliedConditions.slice());
        }

        if (ownsClearButton || clearButton) {
            clearButton.addEventListener('click', clear);
        }
        buildOverlay();
        if (openButton) {
            if (!openButton.getAttribute('aria-controls')) {
                openButton.setAttribute('aria-controls', id);
            }
            openButton.addEventListener('click', open);
        }
        syncControls();

        return {
            matches: matches,
            open: open,
            clear: clear,
            setColumns: function (next) {
                columns = normalizeColumns(next);
            },
            getConditions: function () {
                return cloneConditions(appliedConditions);
            }
        };
    }

    window.AriAdvancedTableFilter = { create: create };
}());

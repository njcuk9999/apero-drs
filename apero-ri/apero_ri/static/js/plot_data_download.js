/* Add CSV data exports to Bokeh and Plotly figures without changing them. */
(function () {
    'use strict';

    function arrayLike(value) {
        return Array.isArray(value)
            || (value && typeof value === 'object'
                && typeof value.length === 'number'
                && Object.prototype.toString.call(value).indexOf('Array') !== -1);
    }

    function csvValue(value) {
        if (value === null || value === undefined) return '';
        var text = typeof value === 'object' ? JSON.stringify(value)
            : String(value);
        return '"' + text.replace(/"/g, '""') + '"';
    }

    function downloadCsv(rows, filename) {
        if (!rows.length) return;
        var columns = [];
        rows.forEach(function (row) {
            Object.keys(row).forEach(function (key) {
                if (columns.indexOf(key) === -1) columns.push(key);
            });
        });
        var lines = [columns.map(csvValue).join(',')];
        rows.forEach(function (row) {
            lines.push(columns.map(function (key) {
                return csvValue(row[key]);
            }).join(','));
        });
        var blob = new Blob([lines.join('\n') + '\n'], {
            type: 'text/csv;charset=utf-8'
        });
        var link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        setTimeout(function () { URL.revokeObjectURL(link.href); }, 1000);
    }

    function safeName(text) {
        var name = String(text || 'plot')
            .replace(/[^A-Za-z0-9._-]+/g, '_')
            .replace(/^[_-]+|[_-]+$/g, '');
        return (name || 'plot') + '_data.csv';
    }

    function figureViewsFor(host) {
        var views = [];
        var seen = {};
        if (!window.Bokeh || !Bokeh.index) return views;
        function visit(view) {
            if (!view || !view.model) return;
            var model = view.model;
            var id = String(model.id || '');
            if (id && seen[id]) return;
            if (id) seen[id] = true;
            if (model.y_range && model.renderers) {
                views.push(model);
                return;
            }
            var children = view.child_views || view.views;
            if (!children || typeof children !== 'object') return;
            Object.keys(children).forEach(function (key) {
                visit(children[key]);
            });
        }
        Object.keys(Bokeh.index).forEach(function (key) {
            var view = Bokeh.index[key];
            if (view && view.el && host.contains(view.el)) visit(view);
        });
        return views;
    }

    function bokehRows(host) {
        var rows = [];
        var sources = {};
        figureViewsFor(host).forEach(function (figure, figureIndex) {
            (figure.renderers || []).forEach(function (renderer) {
                var source = renderer && renderer.data_source;
                var data = source && source.data;
                if (!data || typeof data !== 'object') return;
                var sourceId = String(source.id || figureIndex + '_' + rows.length);
                if (sources[sourceId]) return;
                sources[sourceId] = true;
                var keys = Object.keys(data).filter(function (key) {
                    return arrayLike(data[key]);
                });
                var length = keys.reduce(function (maximum, key) {
                    return Math.max(maximum, data[key].length || 0);
                }, 0);
                for (var index = 0; index < length; index += 1) {
                    var row = {
                        series: String(renderer.name || 'series_' + (figureIndex + 1)),
                        point: index
                    };
                    keys.forEach(function (key) {
                        var value = data[key][index];
                        row[key] = value;
                    });
                    rows.push(row);
                }
            });
        });
        return rows;
    }

    function plotlyRows(host) {
        var rows = [];
        var traces = host.data || [];
        traces.forEach(function (trace, traceIndex) {
            var data = trace || {};
            var keys = Object.keys(data).filter(function (key) {
                if (typeof data[key] === 'function') return false;
                if (arrayLike(data[key])) return true;
                return ['labels', 'text'].indexOf(key) !== -1
                    && data[key] !== null;
            });
            var length = keys.reduce(function (maximum, key) {
                return Math.max(maximum, data[key].length || 0);
            }, 0);
            for (var index = 0; index < length; index += 1) {
                var row = {
                    series: String(data.name || 'trace_' + (traceIndex + 1)),
                    point: index
                };
                keys.forEach(function (key) {
                    row[key] = data[key][index];
                });
                rows.push(row);
            }
        });
        return rows;
    }

    function plotTitle(host) {
        var card = host.closest('.at-section-card, .ari-card, section');
        if (card) {
            var heading = card.querySelector(
                '.at-section-card__header, .ari-card__title, h1, h2, h3'
            );
            if (heading && heading.textContent.trim()) {
                return heading.textContent.trim();
            }
        }
        return host.id || document.title || 'plot';
    }

    function addButton(host, kind) {
        if (host.getAttribute('data-ari-plot-data-download') === '1') return;
        var card = host.closest('[data-op-section-id], .at-section-card');
        if (card && card.querySelector('[data-op-download]')) return;
        var toolbar = document.createElement('div');
        toolbar.className = 'ari-plot-data-toolbar';
        var button = document.createElement('button');
        button.type = 'button';
        button.className = 'ari-btn ari-btn--sm ari-btn--secondary';
        button.title = 'Download plotted data as CSV';
        button.innerHTML = '<i class="fa-solid fa-download"></i>'
            + ' Data';
        button.addEventListener('click', function () {
            var rows = kind === 'plotly'
                ? plotlyRows(host)
                : bokehRows(host);
            downloadCsv(rows, safeName(plotTitle(host)));
        });
        toolbar.appendChild(button);
        host.parentNode.insertBefore(toolbar, host);
        host.setAttribute('data-ari-plot-data-download', '1');
    }

    function scan() {
        document.querySelectorAll('.bk-root').forEach(function (root) {
            addButton(root, 'bokeh');
        });
        document.querySelectorAll('.js-plotly-plot').forEach(function (plot) {
            addButton(plot, 'plotly');
        });
    }

    function init() {
        scan();
        var observer = new MutationObserver(function () { scan(); });
        observer.observe(document.body, {childList: true, subtree: true});
        setTimeout(scan, 500);
        setTimeout(scan, 2000);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
}());

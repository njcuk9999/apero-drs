(function () {
    "use strict";

    var text = window.ARI_LARGE_DATA_SHARE_TEXT;
    var list = document.getElementById("lds-shares");
    var status = document.getElementById("lds-status");
    var editor = document.getElementById("lds-editor");
    var editorStatus = document.getElementById("lds-editor-status");
    var picker = document.getElementById("lds-picker");
    var pathInput = document.getElementById("lds-path");
    var slugInput = document.getElementById("lds-slug");
    var idInput = document.getElementById("lds-share-id");
    var saveButton = document.getElementById("lds-save");
    var saving = false;
    var publicBase = window.location.origin + "/share/";
    var pickerPath = "";
    var pickerParent = "";
    var shares = [];

    function icon(name) {
        return '<i class="fa-solid fa-' + name + '" aria-hidden="true"></i>';
    }

    function escapeHtml(value) {
        return String(value).replace(/[&<>'"]/g, function (character) {
            return {
                "&": "&amp;", "<": "&lt;", ">": "&gt;",
                "'": "&#39;", '"': "&quot;"
            }[character];
        });
    }

    function formatBytes(value) {
        if (value === null || typeof value === "undefined") {
            return "...";
        }
        var units = ["B", "KB", "MB", "GB", "TB"];
        var size = Number(value) || 0;
        var unit = 0;
        while (size >= 1024 && unit < units.length - 1) {
            size /= 1024;
            unit += 1;
        }
        return (unit ? size.toFixed(1) : String(size)) + " " + units[unit];
    }

    function setStatus(message, isError) {
        status.textContent = message || "";
        status.classList.toggle("lds-status--error", Boolean(isError));
    }

    async function request(action, options) {
        var response = await fetch(list.dataset.apiBase + "/" + action,
            options || {});
        var body = await response.json();
        if (!response.ok || !body.success) {
            var error = new Error(body.error || text.FAILED);
            error.code = body.code || "";
            throw error;
        }
        return body;
    }

    function actionButton(share, action, label, iconName, danger) {
        var classes = "lds-icon-button ari-btn ari-btn--secondary";
        if (danger) {
            classes += " ari-btn--danger";
        }
        return '<button class="' + classes + '" data-action="' + action +
            '" data-id="' + escapeHtml(share.id) + '" title="' + label +
            '" aria-label="' + label + '">' + icon(iconName) + "</button>";
    }

    function summaryMarkup(share) {
        if (share.summaryState === "scanning" ||
                typeof share.summaryState === "undefined") {
            return '<div class="lds-card__progress" role="status">' +
                '<span>' + icon("spinner fa-spin") + ' ' + text.SCANNING +
                ': ' + (share.file_count || 0) + ' ' + text.FILES + ', ' +
                (share.directory_count || 0) + ' ' + text.DIRECTORIES +
                ', ' + formatBytes(share.size_bytes || 0) + '</span>' +
                '<progress aria-label="' + text.SCANNING + '"></progress>' +
                '</div>';
        }
        if (share.summaryState === "failed") {
            return '<div class="lds-card__summary lds-status--error">' +
                text.SUMMARY_FAILED + '</div>';
        }
        return '<div class="lds-card__summary"><span>' + share.file_count +
            ' ' + text.FILES + '</span><span>' + share.directory_count + ' ' +
            text.DIRECTORIES + '</span><span>' +
            formatBytes(share.size_bytes) + '</span></div>';
    }

    function shareCard(share) {
        var url = publicBase + encodeURIComponent(share.slug);
        var availability = share.available ? "" :
            '<span class="lds-unavailable">' + text.UNAVAILABLE + '</span>';
        return '<article class="lds-card">' +
            '<div class="lds-card__body"><div class="lds-card__title">' +
            '<a href="' + url + '" target="_blank" rel="noopener">/' +
            escapeHtml(share.slug) + '</a>' + availability + '</div>' +
            '<code class="lds-card__path">' + escapeHtml(share.path) + '</code>' +
            summaryMarkup(share) +
            '<div class="lds-card__url"><input readonly value="' +
            escapeHtml(url) + '" aria-label="' + text.URL + '">' +
            '<button class="ari-btn ari-btn--secondary lds-icon-button" ' +
            'data-action="copy" data-url="' + escapeHtml(url) + '" title="' +
            text.COPY + '">' + icon("copy") + '</button></div></div>' +
            '<div class="lds-card__actions">' +
            actionButton(share, "edit", text.EDIT_ACTION, "pen") +
            actionButton(share, "duplicate", text.DUPLICATE_ACTION, "copy") +
            actionButton(share, "remove", text.REMOVE_ACTION, "trash", true) +
            '</div></article>';
    }

    function render() {
        var add = '<button class="lds-add-card" id="lds-add" type="button">' +
            '<span class="lds-add-card__icon">' + icon("plus") + '</span>' +
            '<strong>' + text.ADD + '</strong></button>';
        list.innerHTML = add + shares.map(shareCard).join("");
        if (!shares.length) {
            list.insertAdjacentHTML("beforeend",
                '<p class="lds-empty">' + text.EMPTY + '</p>');
        }
    }

    async function loadSummary(shareId) {
        try {
            var query = "?id=" + encodeURIComponent(shareId);
            var body = await request("summary" + query);
            var share = shares.find(function (row) { return row.id === shareId; });
            if (share) {
                Object.assign(share, body.summary);
                share.summaryState = body.summary.state;
                render();
                if (body.summary.state === "scanning") {
                    window.setTimeout(function () {
                        loadSummary(shareId);
                    }, 1000);
                }
            }
        } catch (error) {
            setStatus(error.message, true);
        }
    }

    function loadSummaries(ids) {
        ids.forEach(function (shareId) { loadSummary(shareId); });
    }

    async function load() {
        try {
            setStatus("");
            var body = await request("overview");
            shares = body.shares || [];
            publicBase = body.public_base;
            render();
            loadSummaries(shares.map(function (share) { return share.id; }));
        } catch (error) {
            list.innerHTML = "";
            setStatus(error.message, true);
        }
    }

    function openEditor(share) {
        idInput.value = share ? share.id : "";
        pathInput.value = share ? share.path : "";
        slugInput.value = share ? share.slug : "";
        document.getElementById("lds-editor-title").textContent =
            share ? text.EDIT : text.ADD;
        editorStatus.textContent = "";
        editorStatus.classList.remove("lds-status--error");
        editor.showModal();
        pathInput.focus();
    }

    async function saveEditor() {
        var payload = {
            id: idInput.value,
            path: pathInput.value.trim(),
            slug: slugInput.value.trim()
        };
        if (!/^[a-z0-9]+$/.test(payload.slug)) {
            slugInput.setCustomValidity(text.SLUG_HELP);
            slugInput.reportValidity();
            return;
        }
        slugInput.setCustomValidity("");
        if (saving) {
            return;
        }
        saving = true;
        saveButton.disabled = true;
        try {
            var body = await request("save", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            shares = shares.filter(function (share) {
                return share.id !== body.share.id;
            });
            body.share.file_count = "...";
            body.share.directory_count = "...";
            body.share.size_bytes = 0;
            body.share.available = true;
            shares.unshift(body.share);
            render();
            editor.close();
            load();
            setStatus(text.SAVED);
        } catch (error) {
            var message = error.code === "slug_exists" ?
                text.SLUG_EXISTS : error.message;
            setStatus(message, true);
            editorStatus.textContent = message;
            editorStatus.classList.add("lds-status--error");
        } finally {
            saving = false;
            saveButton.disabled = false;
        }
    }

    async function mutate(action, payload, message) {
        try {
            setStatus("");
            editorStatus.textContent = "";
            await request(action, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            await load();
            setStatus(message);
            return true;
        } catch (error) {
            setStatus(error.message, true);
            if (editor.open) {
                editorStatus.textContent = error.message;
                editorStatus.classList.add("lds-status--error");
            }
            return false;
        }
    }

    async function copyUrl(url) {
        try {
            await navigator.clipboard.writeText(url);
            setStatus(text.COPIED);
        } catch (error) {
            setStatus(text.COPY_FAILED, true);
        }
    }

    async function loadDirectories(path) {
        try {
            var query = path ? "?path=" + encodeURIComponent(path) : "";
            var body = await request("browse" + query);
            pickerPath = body.path;
            pickerParent = body.parent;
            document.getElementById("lds-picker-path").textContent = body.path;
            var container = document.getElementById("lds-directories");
            container.innerHTML = body.directories.map(function (directory) {
                return '<button type="button" class="lds-directory" data-path="' +
                    escapeHtml(directory.path) + '">' + icon("folder") +
                    '<span>' + escapeHtml(directory.name) + '</span>' +
                    icon("chevron-right") + '</button>';
            }).join("");
        } catch (error) {
            setStatus(error.message, true);
        }
    }

    list.addEventListener("click", async function (event) {
        var add = event.target.closest("#lds-add");
        if (add) {
            openEditor(null);
            return;
        }
        var button = event.target.closest("button[data-action]");
        if (!button) {
            return;
        }
        var action = button.dataset.action;
        if (action === "copy") {
            await copyUrl(button.dataset.url);
            return;
        }
        var share = shares.find(function (row) {
            return row.id === button.dataset.id;
        });
        if (!share) {
            return;
        }
        if (action === "edit") {
            openEditor(share);
        } else if (action === "duplicate") {
            await mutate("duplicate", {id: share.id}, text.DUPLICATED);
        } else if (action === "remove" && window.confirm(text.REMOVE_CONFIRM)) {
            await mutate("remove", {id: share.id}, text.REMOVED);
        }
    });

    document.getElementById("lds-editor-form").addEventListener(
        "submit", async function (event) {
            if (event.submitter && event.submitter.value === "cancel") {
                return;
            }
            event.preventDefault();
            await saveEditor();
        });
    slugInput.addEventListener("input", function () {
        slugInput.setCustomValidity("");
    });
    document.getElementById("lds-browse").addEventListener("click", function () {
        picker.showModal();
        loadDirectories(pathInput.value || "");
    });
    document.getElementById("lds-directories").addEventListener(
        "click", function (event) {
            var button = event.target.closest("button[data-path]");
            if (button) {
                loadDirectories(button.dataset.path);
            }
        });
    document.getElementById("lds-picker-parent").addEventListener(
        "click", function () { loadDirectories(pickerParent); });
    document.getElementById("lds-picker-select").addEventListener(
        "click", function () {
            pathInput.value = pickerPath;
            picker.close();
        });
    ["lds-picker-close", "lds-picker-cancel"].forEach(function (id) {
        document.getElementById(id).addEventListener("click", function () {
            picker.close();
        });
    });

    load();
}());

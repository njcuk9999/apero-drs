(function () {
    "use strict";

    function formatBytes(value) {
        var units = ["B", "KB", "MB", "GB", "TB"];
        var size = Number(value) || 0;
        var unit = 0;
        while (size >= 1024 && unit < units.length - 1) {
            size /= 1024;
            unit += 1;
        }
        return (unit ? size.toFixed(1) : String(size)) + " " + units[unit];
    }

    document.querySelectorAll("[data-bytes]").forEach(function (element) {
        element.textContent = formatBytes(element.dataset.bytes);
    });
}());

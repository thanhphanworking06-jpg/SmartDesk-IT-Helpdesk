// SmartDesk resolution SLA. Flask supplies signed seconds for active tickets only.
(() => {
    "use strict";

    const timers = [];
    for (const row of document.querySelectorAll(".sla-line[data-seconds]")) {
        const initial = Number(row.dataset.seconds);
        const badge = row.querySelector(".sla-chip");
        const clock = row.querySelector("small");
        if (!badge || !clock || !Number.isFinite(initial)) continue;
        timers.push({ initial, badge, clock });
    }
    if (!timers.length) return;

    // Anchor to the HTML response, so a slow script download does not restart the timer.
    const navigation = performance.getEntriesByType("navigation")[0];
    const start = navigation?.responseStart || performance.now();
    const pad = value => String(value).padStart(2, "0");

    function tick() {
        const elapsed = Math.floor((performance.now() - start) / 1000);
        for (const { initial, badge, clock } of timers) {
            const left = initial - elapsed;
            const state = left < 0 ? "Overdue" : left <= 3600 ? "Due Soon" : "On Track";
            if (badge.dataset.state !== state) {
                badge.dataset.state = state;
                badge.textContent = state;
            }

            const seconds = Math.abs(left);
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor(seconds / 60) % 60;
            const time = hours >= 24
                ? Math.floor(hours / 24) + "d " + (hours % 24) + "h " + minutes + "m"
                : [hours, minutes, seconds % 60].map(pad).join(":");
            const text = time + (left < 0 ? " overdue" : " left");
            if (clock.textContent !== text) clock.textContent = text;
        }
    }

    let interval;
    function resume() {
        clearInterval(interval);
        if (document.hidden) return;
        tick();
        interval = setInterval(tick, 1000);
    }

    document.addEventListener("visibilitychange", resume);
    window.addEventListener("pageshow", resume);
    window.addEventListener("pagehide", () => clearInterval(interval));
    resume();
})();

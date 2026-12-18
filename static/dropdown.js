/* ==========================================
   SMARTDESK - DAY 9
   CUSTOM DROPDOWN CONTROLLER

   Features:
   - Support Critical Priority
   - Preserve saved values
   - Keyboard navigation
   - Automatic dropdown closing
   - Accessibility support
   - Synchronise selected values with Flask
   ========================================== */

(() => {

    function initDropdowns() {

        let active = null;

        // Find all custom dropdown components
        document.querySelectorAll("[data-select]").forEach((root) => {

            const trigger = root.querySelector(
                ".custom-select-trigger"
            );

            const menu = root.querySelector(
                ".custom-select-menu"
            );

            const input = root.querySelector(
                'input[type="hidden"]'
            );

            const label = root.querySelector(
                ".custom-select-value"
            );

            // Skip incomplete dropdown components
            if (!trigger || !menu || !input || !label) {
                return;
            }

            const options = Array.from(
                menu.querySelectorAll("[data-value]")
            );

            // Prevent duplicate initialization
            if (!options.length || root.dataset.dropdownReady) {
                return;
            }

            root.dataset.dropdownReady = "true";

            // Find the currently selected option
            function selected() {

                return options.find(
                    option => option.dataset.value === input.value
                );
            }

            // Synchronise displayed text and selected values
            function sync() {

                const current = selected();

                // Preserve existing database values
                label.textContent = current
                    ? current.textContent.trim()
                    : input.value;

                for (const option of options) {

                    const chosen = option === current;

                    option.classList.toggle(
                        "selected",
                        chosen
                    );

                    option.setAttribute(
                        "aria-selected",
                        String(chosen)
                    );

                    option.tabIndex = -1;
                }
            }

            // Close the dropdown
            function close() {

                root.classList.remove("open");

                trigger.setAttribute(
                    "aria-expanded",
                    "false"
                );

                if (active?.root === root) {
                    active = null;
                }
            }

            // Open the dropdown
            function open() {

                // Close any previously opened dropdown
                active?.close();

                active = { root, close };

                root.classList.add("open");

                trigger.setAttribute(
                    "aria-expanded",
                    "true"
                );

                // Focus the currently selected option
                (selected() || options[0]).focus();
            }

            // Toggle dropdown when clicking the trigger
            trigger.addEventListener("click", () => {

                if (active?.root === root) {
                    close();
                } else {
                    open();
                }
            });

            // Keyboard controls for opening the dropdown
            trigger.addEventListener("keydown", event => {

                if (
                    ["ArrowDown", "ArrowUp", "Enter", " "]
                        .includes(event.key)
                ) {

                    event.preventDefault();

                    open();
                }
            });

            // Handle dropdown options
            options.forEach((option, index) => {

                // Select an option
                option.addEventListener("click", () => {

                    const changed =
                        input.value !== option.dataset.value;

                    // Update the value submitted to Flask
                    input.value = option.dataset.value;

                    // Update the displayed selection
                    sync();

                    close();

                    trigger.focus();

                    // Notify other scripts when the value changes
                    if (changed) {

                        input.dispatchEvent(
                            new Event("change", {
                                bubbles: true
                            })
                        );
                    }
                });

                // Keyboard navigation inside the dropdown
                option.addEventListener("keydown", event => {

                    let next;

                    switch (event.key) {

                        case "ArrowDown":

                            next = (index + 1) % options.length;
                            break;

                        case "ArrowUp":

                            next = (
                                index + options.length - 1
                            ) % options.length;
                            break;

                        case "Home":

                            next = 0;
                            break;

                        case "End":

                            next = options.length - 1;
                            break;

                        default:
                            return;
                    }

                    event.preventDefault();

                    options[next].focus();
                });
            });

            // Close dropdown when Escape is pressed
            root.addEventListener("keydown", event => {

                if (
                    event.key === "Escape" &&
                    active?.root === root
                ) {

                    event.preventDefault();

                    close();

                    trigger.focus();
                }
            });

            // Close dropdown when focus moves outside
            root.addEventListener("focusout", event => {

                if (
                    event.relatedTarget &&
                    !root.contains(event.relatedTarget)
                ) {
                    close();
                }
            });

            // Synchronise externally changed values
            input.addEventListener("change", sync);

            // Restore selections when returning to the page
            window.addEventListener("pageshow", () => {

                close();

                sync();
            });

            // Initialize dropdown
            close();

            sync();
        });

        // Close active dropdown when clicking outside
        document.addEventListener("click", event => {

            if (
                active &&
                !active.root.contains(event.target)
            ) {
                active.close();
            }
        });
    }

    // Initialize after the HTML document is ready
    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            initDropdowns,
            { once: true }
        );

    } else {

        initDropdowns();
    }

})();
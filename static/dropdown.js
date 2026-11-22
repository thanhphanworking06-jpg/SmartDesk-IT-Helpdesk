
/* ==========================================
   SMARTDESK - CUSTOM DROPDOWN CONTROLLER
   ==========================================

   Features:
   - Open and close dropdown menus
   - Update selected values
   - Preserve values after page reload
   - Close menus when clicking outside
   - Support keyboard navigation
   - Submit selected values to Flask

   ========================================== */

document.addEventListener("DOMContentLoaded", function () {

    // Find all custom dropdown components
    const dropdowns = document.querySelectorAll("[data-select]");

    // Close a dropdown menu
    function closeDropdown(dropdown) {
        dropdown.classList.remove("open");

        const trigger = dropdown.querySelector(
            ".custom-select-trigger"
        );

        if (trigger) {
            trigger.setAttribute("aria-expanded", "false");
        }
    }

    // Close all dropdown menus
    function closeAllDropdowns() {
        dropdowns.forEach(function (dropdown) {
            closeDropdown(dropdown);
        });
    }

    // Initialize each dropdown
    dropdowns.forEach(function (dropdown) {

        const trigger = dropdown.querySelector(
            ".custom-select-trigger"
        );

        const menu = dropdown.querySelector(
            ".custom-select-menu"
        );

        const hiddenInput = dropdown.querySelector(
            'input[type="hidden"]'
        );

        const display = dropdown.querySelector(
            ".custom-select-value"
        );

        const options = Array.from(
            dropdown.querySelectorAll("[data-value]")
        );

        // Skip incomplete dropdown components
        if (!trigger || !menu || !hiddenInput ||
            !display || options.length === 0) {
            return;
        }

        // Find the option matching the current value
        function getSelectedOption() {
            return options.find(function (option) {
                return option.dataset.value === hiddenInput.value;
            }) || options[0];
        }

        // Update the selected option and display
        function updateSelection(option) {

            hiddenInput.value = option.dataset.value;

            display.textContent = option.textContent.trim();

            options.forEach(function (item) {

                const isSelected = item === option;

                item.classList.toggle(
                    "selected",
                    isSelected
                );

                item.setAttribute(
                    "aria-selected",
                    String(isSelected)
                );
            });
        }

        // Open the dropdown menu
        function openDropdown() {

            closeAllDropdowns();

            dropdown.classList.add("open");

            trigger.setAttribute(
                "aria-expanded",
                "true"
            );
        }

        // Select an option
        function selectOption(option) {

            updateSelection(option);

            closeDropdown(dropdown);

            trigger.focus();
        }

        // Restore selected value on page load
        updateSelection(getSelectedOption());

        // Toggle dropdown when trigger is clicked
        trigger.addEventListener("click", function () {

            const isOpen = dropdown.classList.contains("open");

            if (isOpen) {
                closeDropdown(dropdown);
            } else {
                openDropdown();
            }
        });

        // Handle option clicks
        options.forEach(function (option, index) {

            option.addEventListener("click", function () {
                selectOption(option);
            });

            // Keyboard navigation inside the menu
            option.addEventListener("keydown", function (event) {

                let nextIndex = index;

                if (event.key === "ArrowDown") {

                    nextIndex = (index + 1) % options.length;

                } else if (event.key === "ArrowUp") {

                    nextIndex = (
                        index - 1 + options.length
                    ) % options.length;

                } else if (event.key === "Home") {

                    nextIndex = 0;

                } else if (event.key === "End") {

                    nextIndex = options.length - 1;

                } else if (event.key === "Escape") {

                    event.preventDefault();

                    closeDropdown(dropdown);

                    trigger.focus();

                    return;

                } else {

                    return;
                }

                event.preventDefault();

                options[nextIndex].focus();
            });
        });

        // Keyboard navigation from the trigger
        trigger.addEventListener("keydown", function (event) {

            if (
                event.key === "ArrowDown" ||
                event.key === "ArrowUp"
            ) {

                event.preventDefault();

                openDropdown();

                const selectedOption = getSelectedOption();

                selectedOption.focus();
            }

            if (event.key === "Escape") {

                closeDropdown(dropdown);
            }
        });

    });

    // Close menus when clicking outside
    document.addEventListener("click", function (event) {

        dropdowns.forEach(function (dropdown) {

            if (!dropdown.contains(event.target)) {
                closeDropdown(dropdown);
            }
        });
    });

    // Close menus when pressing Escape
    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {
            closeAllDropdowns();
        }
    });

});

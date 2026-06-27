// GeoNexus Dynamic Interactions

document.addEventListener('DOMContentLoaded', () => {
    // 1. Auto-dismiss flash alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert');
    alerts.forEach(alert => {
        setTimeout(() => {
            alert.style.transition = 'opacity 0.5s ease, transform 0.5s ease';
            alert.style.opacity = '0';
            alert.style.transform = 'translateY(-10px)';
            setTimeout(() => {
                alert.remove();
            }, 500);
        }, 5000);
    });

    // 2. Client-side Form Validation & Double-Submission Prevention
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        // Prevent double submit on success
        form.addEventListener('submit', (event) => {
            if (!form.checkValidity()) {
                // If invalid, let browser display standard error cues
                return;
            }
            // If valid, disable the submit button to prevent duplicate entries
            const submitBtn = form.querySelector('.btn-submit');
            if (submitBtn) {
                // Store original text
                submitBtn.dataset.originalText = submitBtn.innerHTML;
                submitBtn.innerHTML = '<span class="spinner">Processing...</span>';
                submitBtn.disabled = true;
                
                // Allow a small delay for safety, in case of local handling
                setTimeout(() => {
                    if (form.getAttribute('method') !== 'dialog') {
                        // Regular submit
                    } else {
                        submitBtn.disabled = false;
                        submitBtn.innerHTML = submitBtn.dataset.originalText;
                    }
                }, 50);
            }
        });

        // 3. Accessibility & UX event-based validations
        const inputs = form.querySelectorAll('.form-input');
        inputs.forEach(input => {
            // Validate on blur: highlight issues when user leaves a field
            input.addEventListener('blur', () => {
                if (!input.checkValidity()) {
                    input.classList.add('invalid-touched');
                }
            });

            // Clear errors on typing: don't yell at the user
            input.addEventListener('input', () => {
                if (input.checkValidity()) {
                    input.classList.remove('invalid-touched');
                }
            });
        });
    });

    // 4. Tab Swapper Logic (Single-page auth layout)
    const tabs = document.querySelectorAll('.sidebar-tab');
    const panels = document.querySelectorAll('.content-panel');
    const tabTriggers = document.querySelectorAll('.tab-trigger');

    function switchTab(tabName) {
        // Deactivate all tabs
        tabs.forEach(t => t.classList.remove('active'));
        // Hide all panels
        panels.forEach(p => p.classList.remove('active'));

        // Activate selected tab
        const activeTab = document.querySelector(`.sidebar-tab[data-tab="${tabName}"]`);
        if (activeTab) {
            activeTab.classList.add('active');
        }

        // Show selected panel
        const activePanel = document.getElementById(`panel-${tabName}`);
        if (activePanel) {
            activePanel.classList.add('active');
        }

        // Update URL parameter dynamically without refreshing the page
        const newUrl = new URL(window.location);
        newUrl.searchParams.set('tab', tabName);
        window.history.pushState({}, '', newUrl);
    }

    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            const targetTab = tab.dataset.tab;
            switchTab(targetTab);
        });
    });

    tabTriggers.forEach(trigger => {
        trigger.addEventListener('click', (e) => {
            e.preventDefault();
            const targetTab = trigger.dataset.target;
            switchTab(targetTab);
        });
    });
});

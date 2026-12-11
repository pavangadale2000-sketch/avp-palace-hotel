/**
 * AVP PALACE HOTEL MANAGEMENT SYSTEM
 * Form Validation Helpers
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Date Range Validation (Check-in < Check-out)
    const checkinInput = document.getElementById('check_in_date');
    const checkoutInput = document.getElementById('check_out_date');

    if (checkinInput && checkoutInput) {
        // Enforce minimum check-in date = today if creating a new booking
        if (!checkinInput.value && !checkinInput.readOnly) {
            const todayStr = new Date().toISOString().split('T')[0];
            checkinInput.min = todayStr;
        }

        checkinInput.addEventListener('change', function () {
            if (checkinInput.value) {
                checkoutInput.min = checkinInput.value;
                if (checkoutInput.value && checkoutInput.value <= checkinInput.value) {
                    // Automatically bump checkout to checkin + 1 day
                    const nextDay = new Date(checkinInput.value);
                    nextDay.setDate(nextDay.getDate() + 1);
                    checkoutInput.value = nextDay.toISOString().split('T')[0];
                }
            }
        });

        checkoutInput.addEventListener('change', function () {
            if (checkinInput.value && checkoutInput.value <= checkinInput.value) {
                alert('Check-out date must be after check-in date.');
                checkoutInput.value = '';
            }
        });
    }

    // 2. Prevent Double Submissions on Forms
    const forms = document.querySelectorAll('form:not([data-no-disable])');
    forms.forEach(function (form) {
        form.addEventListener('submit', function () {
            const submitBtn = form.querySelector('button[type="submit"]');
            if (submitBtn && !submitBtn.disabled) {
                // Short timeout to allow browser validation to finish
                setTimeout(() => {
                    submitBtn.disabled = true;
                    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>Processing...';
                }, 10);
            }
        });
    });
});


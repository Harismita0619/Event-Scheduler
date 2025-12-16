// Global utility functions
document.addEventListener('DOMContentLoaded', function() {
    // Auto-hide alerts after 5 seconds
    setTimeout(() => {
        const alerts = document.querySelectorAll('.alert');
        alerts.forEach(alert => {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Form validation enhancement
    const forms = document.querySelectorAll('form');
    forms.forEach(form => {
        form.addEventListener('submit', function(e) {
            const requiredFields = form.querySelectorAll('[required]');
            let isValid = true;
            
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    isValid = false;
                    field.classList.add('is-invalid');
                    
                    // Create error message if not exists
                    if (!field.nextElementSibling || !field.nextElementSibling.classList.contains('invalid-feedback')) {
                        const errorDiv = document.createElement('div');
                        errorDiv.className = 'invalid-feedback';
                        errorDiv.textContent = 'This field is required';
                        field.parentNode.insertBefore(errorDiv, field.nextSibling);
                    }
                } else {
                    field.classList.remove('is-invalid');
                }
            });
            
            if (!isValid) {
                e.preventDefault();
                e.stopPropagation();
            }
        });
    });

    // Time validation for event forms
    const startTimeInputs = document.querySelectorAll('input[name="start_time"]');
    const endTimeInputs = document.querySelectorAll('input[name="end_time"]');
    
    startTimeInputs.forEach(input => {
        input.addEventListener('change', function() {
            const endTimeInput = this.closest('.row').querySelector('input[name="end_time"]');
            if (endTimeInput.value && new Date(this.value) >= new Date(endTimeInput.value)) {
                this.classList.add('is-invalid');
                alert('Start time must be before end time');
            } else {
                this.classList.remove('is-invalid');
            }
        });
    });

    endTimeInputs.forEach(input => {
        input.addEventListener('change', function() {
            const startTimeInput = this.closest('.row').querySelector('input[name="start_time"]');
            if (startTimeInput.value && new Date(this.value) <= new Date(startTimeInput.value)) {
                this.classList.add('is-invalid');
                alert('End time must be after start time');
            } else {
                this.classList.remove('is-invalid');
            }
        });
    });

    // Tooltip initialization
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });

    // Popover initialization
    const popoverTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popoverTriggerList.map(function (popoverTriggerEl) {
        return new bootstrap.Popover(popoverTriggerEl);
    });
});

// Conflict checker function (can be called from event forms)
async function checkEventConflicts(eventId, resourceIds, startTime, endTime) {
    try {
        const response = await fetch('/api/check_conflicts', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                event_id: eventId,
                resource_ids: resourceIds,
                start_time: startTime,
                end_time: endTime
            })
        });
        
        const data = await response.json();
        return data.conflicts;
    } catch (error) {
        console.error('Error checking conflicts:', error);
        return [];
    }
}

// Date formatting utility
function formatDateTime(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

// Export data function
function exportToCSV(data, filename) {
    const csvRows = [];
    const headers = Object.keys(data[0]);
    csvRows.push(headers.join(','));
    
    for (const row of data) {
        const values = headers.map(header => {
            const escaped = ('' + row[header]).replace(/"/g, '\\"');
            return `"${escaped}"`;
        });
        csvRows.push(values.join(','));
    }
    
    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
}
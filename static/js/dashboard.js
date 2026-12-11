/**
 * AVP PALACE HOTEL MANAGEMENT SYSTEM
 * Dashboard Visualizations (Chart.js)
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Room Occupancy Doughnut Chart
    const occupancyCanvas = document.getElementById('roomOccupancyChart');
    if (occupancyCanvas) {
        const available = parseInt(occupancyCanvas.getAttribute('data-available') || '0');
        const booked = parseInt(occupancyCanvas.getAttribute('data-booked') || '0');
        const occupied = parseInt(occupancyCanvas.getAttribute('data-occupied') || '0');
        const maintenance = parseInt(occupancyCanvas.getAttribute('data-maintenance') || '0');

        new Chart(occupancyCanvas, {
            type: 'doughnut',
            data: {
                labels: ['Available', 'Booked', 'Occupied', 'Maintenance'],
                datasets: [{
                    data: [available, booked, occupied, maintenance],
                    backgroundColor: [
                        '#198754', // Available: Green
                        '#0DCAF0', // Booked: Blue
                        '#6F42C1', // Occupied: Purple
                        '#DC3545'  // Maintenance: Red
                    ],
                    borderWidth: 2,
                    borderColor: '#FFFFFF'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            boxWidth: 14,
                            font: { size: 12, weight: '500' }
                        }
                    }
                },
                cutout: '70%'
            }
        });
    }

    // 2. Monthly Revenue Bar / Line Chart
    const revenueCanvas = document.getElementById('monthlyRevenueChart');
    if (revenueCanvas) {
        let labels = [];
        let data = [];
        try {
            labels = JSON.parse(revenueCanvas.getAttribute('data-months') || '[]');
            data = JSON.parse(revenueCanvas.getAttribute('data-revenue') || '[]');
        } catch (e) {
            console.error('Error parsing revenue data:', e);
        }

        if (labels.length === 0) {
            labels = ['Past 6 Mo', 'Past 5 Mo', 'Past 4 Mo', 'Past 3 Mo', 'Last Mo', 'This Mo'];
            data = [0, 0, 0, 0, 0, 0];
        }

        new Chart(revenueCanvas, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Revenue (₹)',
                    data: data,
                    backgroundColor: 'rgba(196, 154, 69, 0.85)',
                    borderColor: '#C49A45',
                    borderWidth: 1,
                    borderRadius: 6,
                    hoverBackgroundColor: '#B38938'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            label: function (context) {
                                return ' ₹ ' + Number(context.raw).toLocaleString('en-IN');
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: function (val) {
                                return '₹ ' + Number(val).toLocaleString('en-IN');
                            }
                        },
                        grid: { color: 'rgba(0, 0, 0, 0.05)' }
                    },
                    x: {
                        grid: { display: false }
                    }
                }
            }
        });
    }
});


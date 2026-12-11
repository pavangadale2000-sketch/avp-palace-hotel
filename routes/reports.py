from flask import Blueprint, render_template, request, make_response, flash
from database.db import get_db_connection
from routes.auth import login_required, roles_required
from services.reporting_service import get_report_data, export_to_csv
from config import Config

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

@reports_bp.route('/')
@login_required
@roles_required('Admin', 'Manager')
def index():
    report_type = request.args.get('type', 'room_occupancy')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    filter_param = request.args.get('filter_param', '')

    data = get_report_data(report_type, start_date, end_date, filter_param)

    report_titles = {
        'room_inventory': 'Room Inventory & Pricing Report',
        'room_availability': 'Real-Time Room Availability Report',
        'room_occupancy': 'Hotel Occupancy & In-House Guests Report',
        'bookings': 'Comprehensive Booking Reservations Report',
        'cancellations': 'Reservation Cancellations Report',
        'payments': 'Payment Collections & Settlement Report',
        'outstanding': 'Outstanding Folios & Accounts Receivable Report',
        'dining_sales': 'Restaurant & Room Service Dining Sales Report',
        'housekeeping': 'Housekeeping Operations & Cleanliness Report'
    }

    current_title = report_titles.get(report_type, 'Hotel Operations Report')

    return render_template(
        'reports/index.html',
        report_type=report_type,
        current_title=current_title,
        data=data,
        start_date=start_date,
        end_date=end_date,
        filter_param=filter_param,
        config=Config
    )

@reports_bp.route('/export')
@login_required
@roles_required('Admin', 'Manager')
def export():
    report_type = request.args.get('type', 'room_occupancy')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    filter_param = request.args.get('filter_param', '')

    data = get_report_data(report_type, start_date, end_date, filter_param)
    csv_content = export_to_csv(data['headers'], data['rows'])

    response = make_response(csv_content)
    filename = f"AVP_Palace_Report_{report_type}_{request.args.get('date', 'export')}.csv"
    response.headers["Content-Disposition"] = f"attachment; filename={filename}"
    response.headers["Content-type"] = "text/csv; charset=utf-8"
    return response


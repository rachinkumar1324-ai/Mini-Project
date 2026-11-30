"""
views_reports.py - Attendance Reports and Visual Chart Generation Views.

Project: AttendEase – Student Attendance System
Student: Rachin Manoj Singh (MCA - Sem I)

This module handles:
  1. Filterable Attendance Reports (Module 4.5 of the synopsis).
  2. Aggregated summaries: Student-wise, Subject-wise, Class-wise, Staff-wise.
  3. Visual Chart Generation: Generates graphical horizontal bar charts
     using Python's 'matplotlib' library, marking low attendance below 75% in red.
"""

import io
import matplotlib

# Set matplotlib backend to 'Agg' so it generates image bytes without opening a GUI window
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import render
from .decorators import admin_or_staff_required, current_account
from .forms import ReportFilterForm
from .helpers import apply_filters, scoped_attendance, summarize

# Limits to keep page loading and charts fast
MAX_RECORDS_SHOWN = 500
MAX_BARS_IN_CHART = 25


def run_report(request, account):
    """
    Parses filter criteria from the request and generates attendance records or summaries.

    Workflow:
      1. Initializes ReportFilterForm with GET parameters and current user's role.
      2. Obtains base QuerySet of attendance records permitted for the user (scoped_attendance).
      3. If filters are submitted and valid, applies class, subject, date, and search filters.
      4. If a summary report type is selected ('student', 'subject', 'class', 'staff'),
         calls summarize() to aggregate present/absent counts.
      5. Filters for low-attendance records if 'low_only' is checked.

    Parameters:
      request: The HTTP GET request.
      account (UserAccount): Current logged-in user.

    Returns:
      tuple: (form, report_type, records, rows)
    """
    form = ReportFilterForm(request.GET or None, account=account)
    records = scoped_attendance(account)
    report_type = "records"

    # If the user has applied filter parameters in the URL
    if form.is_bound:
        if form.is_valid():
            records = apply_filters(records, form.cleaned_data)
            report_type = form.cleaned_data.get("report_type") or "records"
        else:
            # Form errors -> display empty records
            records = records.none()

    summary_rows = []
    # If the user requested an aggregated summary rather than raw lecture records
    if report_type != "records":
        summary_rows = summarize(records, report_type)
        if form.is_bound and form.is_valid() and form.cleaned_data.get("low_only"):
            # Filter rows where attendance percentage is below the threshold (e.g. 75%)
            summary_rows = [row for row in summary_rows if row["is_low"]]

    return form, report_type, records, summary_rows


@admin_or_staff_required
def reports(request):
    """
    Displays the Attendance Reports page.

    Includes:
      - Filter form (filter by class, subject, date range, student search, summary type).
      - Table of raw lecture records OR summary table with attendance percentage.
      - Embedded graphical chart representation.
    """
    account = current_account(request)
    form, report_type, records, rows = run_report(request, account)

    context = {
        "form": form,
        "report_type": report_type,
        "records": records[:MAX_RECORDS_SHOWN],
        "record_count": records.count(),
        "rows": rows,
        "query_string": request.GET.urlencode(),
        "low_limit": getattr(settings, "LOW_ATTENDANCE_LIMIT", 75),
    }
    return render(request, "attendance/reports.html", context)


@admin_or_staff_required
def report_chart(request):
    """
    Dynamically generates a PNG bar chart of attendance percentages.

    Workflow:
      1. Runs the report filters to obtain summary rows.
      2. Creates a horizontal bar chart using matplotlib:
         - Each bar represents a student, subject, class, or teacher.
         - Green/Purple indicates healthy attendance.
         - Red indicates low attendance (< 75%).
         - Dashed vertical line indicates the 75% minimum threshold.
      3. Saves the plot to an in-memory byte buffer (io.BytesIO).
      4. Returns the image directly with Content-Type 'image/png'.
    """
    account = current_account(request)
    form, report_type, records, rows = run_report(request, account)
    rows = rows[:MAX_BARS_IN_CHART]

    # Calculate dynamic figure height based on the number of bars
    fig_height = max(2.5, 0.4 * len(rows) + 1.2)
    fig, ax = plt.subplots(figsize=(7, fig_height))

    if rows:
        labels = [row["label"] for row in rows]
        percentages = [row["percentage"] for row in rows]
        # Red bar for low attendance, purple for acceptable attendance
        colors = ["#df6b6b" if row["is_low"] else "#6558e8" for row in rows]

        # Draw horizontal bars
        ax.barh(labels, percentages, color=colors)

        # Draw vertical reference line at the minimum attendance requirement (75%)
        low_limit = getattr(settings, "LOW_ATTENDANCE_LIMIT", 75)
        ax.axvline(low_limit, color="#999999", linestyle="--", linewidth=1)

        ax.set_xlim(0, 100)
        ax.set_xlabel(f"Attendance %  (dashed line = minimum {low_limit}% required)")
        # Invert y-axis so the first row appears at the top
        ax.invert_yaxis()
    else:
        # Display a clean placeholder if no data is available
        ax.text(0.5, 0.5, "No data to chart", ha="center", va="center")
        ax.axis("off")

    fig.tight_layout()

    # Save figure to an in-memory buffer
    image_buffer = io.BytesIO()
    fig.savefig(image_buffer, format="png", dpi=110)
    plt.close(fig)  # Release matplotlib memory

    # Return the raw image bytes in HTTP response
    return HttpResponse(image_buffer.getvalue(), content_type="image/png")

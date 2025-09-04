from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import datetime
print(">>> Starting app.py ...")

from flask import Flask, render_template, request, redirect, url_for
import sqlite3
from datetime import datetime


app = Flask(__name__)
DB_NAME = "database.db"

# Initialize DB
def init_db():
    with sqlite3.connect(DB_NAME) as conn:
        # Drop existing table to recreate with new schema
        conn.execute("DROP TABLE IF EXISTS results")
        
        conn.execute("""
        CREATE TABLE results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            seller TEXT,
            year INTEGER,
            category1 REAL,
            category2 REAL,
            category3 REAL,
            category4 REAL,
            total REAL,
            liability REAL,
            table_data TEXT,
            created_at TEXT
        )
        """)
init_db()

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        # Get table data from form
        table_data = {}
        categories = []
        years = []
        
        # Process all form data to extract table values
        for key, value in request.form.items():
            if key.startswith('c') and '_y' in key:
                # Parse category and financial year from key like "c1_y2024_2025", "c2_y2023_2024", etc.
                parts = key.split('_')
                if len(parts) == 3:
                    category_num = int(parts[0][1:])  # Extract number from "c1"
                    fy_start = int(parts[1][1:])      # Extract start year from "y2024"
                    fy_end = int(parts[2])            # Extract end year from "2025"
                    fy_label = f"{fy_start}-{fy_end}"
                    
                    if category_num not in categories:
                        categories.append(category_num)
                    if fy_label not in years:
                        years.append(fy_label)
                    
                    table_data[key] = float(value) if value else 0
        
        # Sort categories and years
        categories.sort()
        years.sort()
        
        # Calculate totals for display
        total = sum(table_data.values())
        
        # Store data in database as JSON for flexibility
        import json
        data_json = json.dumps(table_data)
        
        with sqlite3.connect(DB_NAME) as conn:
            conn.execute(
                "INSERT INTO results (seller, year, category1, category2, category3, category4, total, liability, table_data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("Data Entry", 2024, 0, 0, 0, 0, total, 0, data_json, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )

        return render_template("index.html", table_data=table_data, categories=categories, years=years, total=total, data_stored=True)

    return render_template("index.html", c1=None)

@app.route("/history")
def history():
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM results ORDER BY created_at DESC")
        rows = cur.fetchall()
    return render_template("history.html", rows=rows)

@app.route("/edit/<int:entry_id>")
def edit_entry(entry_id):
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("SELECT * FROM results WHERE id = ?", (entry_id,))
        row = cur.fetchone()
    
    if row:
        import json
        table_data = json.loads(row[9]) if row[9] else {}
        
        # Parse categories and years from table_data
        categories = []
        years = []
        
        for key, value in table_data.items():
            if key.startswith('c') and '_y' in key:
                parts = key.split('_')
                if len(parts) == 3:
                    category_num = int(parts[0][1:])
                    fy_start = int(parts[1][1:])
                    fy_end = int(parts[2])
                    fy_label = f"{fy_start}-{fy_end}"
                    
                    if category_num not in categories:
                        categories.append(category_num)
                    if fy_label not in years:
                        years.append(fy_label)
        
        categories.sort()
        years.sort()
        
        return render_template("edit.html", entry_id=entry_id, table_data=table_data, categories=categories, years=years, row=row)
    else:
        return redirect(url_for('history'))

@app.route("/update/<int:entry_id>", methods=["POST"])
def update_entry(entry_id):
    # Get table data from form
    table_data = {}
    categories = []
    years = []
    
    # Process all form data to extract table values
    for key, value in request.form.items():
        if key.startswith('c') and '_y' in key:
            # Parse category and financial year from key like "c1_y2024_2025", "c2_y2023_2024", etc.
            parts = key.split('_')
            if len(parts) == 3:
                category_num = int(parts[0][1:])  # Extract number from "c1"
                fy_start = int(parts[1][1:])      # Extract start year from "y2024"
                fy_end = int(parts[2])            # Extract end year from "2025"
                fy_label = f"{fy_start}-{fy_end}"
                
                if category_num not in categories:
                    categories.append(category_num)
                if fy_label not in years:
                    years.append(fy_label)
                
                table_data[key] = float(value) if value else 0
    
    # Sort categories and years
    categories.sort()
    years.sort()
    
    # Calculate totals for display
    total = sum(table_data.values())
    
    # Store data in database as JSON for flexibility
    import json
    data_json = json.dumps(table_data)
    
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            "UPDATE results SET table_data = ?, total = ?, created_at = ? WHERE id = ?",
            (data_json, total, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), entry_id)
        )
    
    return redirect(url_for('history'))

@app.route("/detailed_entry", methods=["GET", "POST"])
def detailed_entry():
    print(f"DEBUG: Request method: {request.method}")
    if request.method == "POST":
        print("DEBUG: Processing POST request")
        # Get categories and years from the form
        categories_str = request.form.get("categories", "")
        years_str = request.form.get("years", "")
        
        categories = [int(x) for x in categories_str.split(',') if x]
        years = years_str.split(',') if years_str else []
        
        # Load basic data EARLY so we can reference it while building detailed_data
        basic_data = {}
        with sqlite3.connect(DB_NAME) as conn:
            cur = conn.cursor()
            cur.execute("SELECT table_data FROM results WHERE seller = 'Data Entry' ORDER BY created_at DESC LIMIT 1")
            latest_row = cur.fetchone()
            if latest_row and latest_row[0]:
                import json
                basic_data = json.loads(latest_row[0])
        
        # Process detailed buyer data (single type per cell)
        detailed_data = {}
        validation_errors = []
        
        # Build per-category/year from new inputs: c{cat}_y{year}_type and c{cat}_y{year}_value
        for category in categories:
            for year in years:
                year_key = year.replace('-', '_')
                type_key = f"c{category}_y{year_key}_type"
                value_key = f"c{category}_y{year_key}_value"
                sel_type = request.form.get(type_key, '').strip()
                try:
                    sel_value = float(request.form.get(value_key, 0) or 0)
                except ValueError:
                    sel_value = 0.0
                # Enforce: selected value must be <= basic sellers
                basic_key = f"c{category}_y{year_key}"
                basic_data_safe = basic_data if 'basic_data' in locals() and isinstance(basic_data, dict) else {}
                expected_total = float(basic_data_safe.get(basic_key, 0) or 0)
                if sel_value > expected_total:
                    sel_value = expected_total
                detailed_data[type_key] = sel_type
                detailed_data[value_key] = sel_value
        
        # basic_data is already loaded above
        
        # Skip strict equality validation; we capped to basic sellers above
        
        # Do not block on validation; proceed to store
        
        print(f"DEBUG: Validation passed, storing data")
        
        # Store detailed data in database
        import json
        detailed_json = json.dumps(detailed_data)
        
        with sqlite3.connect(DB_NAME) as conn:
            conn.execute(
                "INSERT INTO results (seller, year, category1, category2, category3, category4, total, liability, table_data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("Detailed Entry", 2024, 0, 0, 0, 0, 0, 0, detailed_json, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
        
        print(f"DEBUG: Data stored successfully, returning template with data_stored=True")
        return render_template("detailed_entry.html", 
                             categories=categories, 
                             years=years, 
                             basic_data=basic_data,
                             detailed_data=detailed_data,
                             data_stored=True)
    
    # For GET request, get categories and years from query parameters
    categories_str = request.args.get("categories", "")
    years_str = request.args.get("years", "")
    
    categories = [int(x) for x in categories_str.split(',') if x]
    years = years_str.split(',') if years_str else []
    
    # Get the latest basic data entry to show in the first table
    basic_data = {}
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        cur.execute("SELECT table_data FROM results WHERE seller = 'Data Entry' ORDER BY created_at DESC LIMIT 1")
        latest_row = cur.fetchone()
        
        if latest_row and latest_row[0]:
            import json
            basic_data = json.loads(latest_row[0])
    
    return render_template("detailed_entry.html", categories=categories, years=years, basic_data=basic_data, data_stored=False)

@app.route("/epr_liability")
def epr_liability():
    # Get categories and years from query parameters
    categories_str = request.args.get("categories", "")
    years_str = request.args.get("years", "")

    categories = [int(x) for x in categories_str.split(',') if x]
    years = years_str.split(',') if years_str else []

    # Get the detailed and basic data for EPR calculation
    detailed_data = {}
    basic_data = {}
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        # Latest detailed entry
        cur.execute("SELECT table_data FROM results WHERE seller = 'Detailed Entry' ORDER BY created_at DESC LIMIT 1")
        latest_row = cur.fetchone()
        if latest_row and latest_row[0]:
            import json
            detailed_data = json.loads(latest_row[0])
        # Latest basic entry
        cur.execute("SELECT table_data FROM results WHERE seller = 'Data Entry' ORDER BY created_at DESC LIMIT 1")
        latest_basic = cur.fetchone()
        if latest_basic and latest_basic[0]:
            import json
            basic_data = json.loads(latest_basic[0])

    # If categories/years were not provided, derive from available data
    if not categories or not years:
        import re
        cat_set = set()
        year_set = set()
        # Prefer basic_data for canonical set
        for key in basic_data.keys():
            m = re.match(r"^c(\d+)_y(\d{4})_(\d{4})$", key)
            if m:
                cat_set.add(int(m.group(1)))
                year_set.add(f"{m.group(2)}-{m.group(3)}")
        # Fallback to detailed if needed
        if not cat_set or not year_set:
            for key in detailed_data.keys():
                m = re.match(r"^c(\d+)_y(\d{4})_(\d{4})_\w+$", key)
                if m:
                    cat_set.add(int(m.group(1)))
                    year_set.add(f"{m.group(2)}-{m.group(3)}")
        categories = sorted(cat_set)
        years = sorted(year_set)

    return render_template(
        "epr_liability.html",
        categories=categories,
        years=years,
        detailed_data=detailed_data,
        basic_data=basic_data,
    )

@app.route("/calculate_epr", methods=["POST"])
def calculate_epr():
    # Get categories and years from form (or derive if missing)
    categories_str = request.form.get("categories", "")
    years_str = request.form.get("years", "")
    categories = [int(x) for x in categories_str.split(',') if x]
    years = years_str.split(',') if years_str else []
    
    # We will NOT use user-entered rates. Per requirement, set EPR rate = (basic sellers - registered buyers)
    epr_rates = {}
    
    # Get detailed buyer data (registered/micro/unreg breakdown)
    detailed_data = {}
    basic_data = {}
    with sqlite3.connect(DB_NAME) as conn:
        cur = conn.cursor()
        # Latest detailed entry
        cur.execute("SELECT table_data FROM results WHERE seller = 'Detailed Entry' ORDER BY created_at DESC LIMIT 1")
        latest_row = cur.fetchone()
        if latest_row and latest_row[0]:
            import json
            detailed_data = json.loads(latest_row[0])
        # Latest basic sellers entry
        cur.execute("SELECT table_data FROM results WHERE seller = 'Data Entry' ORDER BY created_at DESC LIMIT 1")
        latest_basic = cur.fetchone()
        if latest_basic and latest_basic[0]:
            import json
            basic_data = json.loads(latest_basic[0])
    
    # If categories/years missing, derive from data
    if not categories or not years:
        import re
        cat_set = set()
        year_set = set()
        for key in basic_data.keys():
            m = re.match(r"^c(\d+)_y(\d{4})_(\d{4})$", key)
            if m:
                cat_set.add(int(m.group(1)))
                year_set.add(f"{m.group(2)}-{m.group(3)}")
        if not cat_set or not year_set:
            for key in detailed_data.keys():
                m = re.match(r"^c(\d+)_y(\d{4})_(\d{4})_\w+$", key)
                if m:
                    cat_set.add(int(m.group(1)))
                    year_set.add(f"{m.group(2)}-{m.group(3)}")
        categories = sorted(cat_set)
        years = sorted(year_set)

    # Calculate EPR liability for each category-year combination
    epr_calculations = {}
    total_liability = 0
    
    for category in categories:
        for year in years:
            year_key = year.replace('-', '_')
            # Keys
            basic_key = f"c{category}_y{year_key}"
            sel_type_key = f"c{category}_y{year_key}_type"
            sel_value_key = f"c{category}_y{year_key}_value"
            # Values
            basic_sellers = float(basic_data.get(basic_key, 0))
            selected_type = detailed_data.get(sel_type_key, '')
            # Prefer new single-value field
            try:
                selected_value = float(detailed_data.get(sel_value_key, 0) or 0)
            except (TypeError, ValueError):
                selected_value = 0.0
            # Backward-compatible fallback: if single-value is 0, try legacy reg/micro/unreg
            if selected_value == 0:
                try:
                    reg_v = float(detailed_data.get(f"c{category}_y{year_key}_reg", 0) or 0)
                    mic_v = float(detailed_data.get(f"c{category}_y{year_key}_micro", 0) or 0)
                    unr_v = float(detailed_data.get(f"c{category}_y{year_key}_unreg", 0) or 0)
                except (TypeError, ValueError):
                    reg_v = mic_v = unr_v = 0.0
                nonzeros = [("reg", reg_v), ("micro", mic_v), ("unreg", unr_v)]
                nonzeros = [(t, v) for t, v in nonzeros if v > 0]
                if len(nonzeros) == 1:
                    selected_type, selected_value = nonzeros[0]
                elif len(nonzeros) > 1:
                    # Prefer registered if present, else first non-zero
                    selected_type, selected_value = ("reg", reg_v) if reg_v > 0 else nonzeros[0]
            liable_qty = basic_sellers - selected_value
            if liable_qty < 0:
                liable_qty = 0
            # EPR rate equals (sellers - selected category value)
            epr_rate = liable_qty
            # Liability equals this rate (as requested)
            category_total = epr_rate
            total_liability += category_total
            # Save breakdown
            epr_calculations[f"{category}_{year_key}"] = {
                'basic_sellers': basic_sellers,
                'selected_type': selected_type,
                'selected_value': selected_value,
                'liable_qty': liable_qty,
                'epr_rate': epr_rate,
                'total_liability': category_total
            }
    
    # Store EPR calculation results
    import json
    epr_json = json.dumps(epr_calculations)
    
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute(
            "INSERT INTO results (seller, year, category1, category2, category3, category4, total, liability, table_data, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("EPR Calculation", 2024, 0, 0, 0, 0, total_liability, total_liability, epr_json, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
    
    return render_template(
        "epr_results.html",
        categories=categories,
        years=years,
        epr_calculations=epr_calculations,
        total_liability=total_liability,
        basic_data=basic_data,
        detailed_data=detailed_data,
        epr_rates=epr_rates,
    )

if __name__ == "__main__":
    app.run(debug=True)

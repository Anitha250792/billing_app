# billing_app.py
"""
Billing & Invoice Management System (Tkinter)
- Add items with qty, rate, GST%
- Save invoice to SQLite
- Generate professional PDF invoice (ReportLab)
- Daily / Monthly sales report (PDF)

Requirements:
    pip install reportlab
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import datetime
import os
import sys
import webbrowser
import traceback

# Try import reportlab and show a clear error if missing
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
except Exception:
    print("Missing package 'reportlab'. Install with: pip install reportlab")
    messagebox.showerror("Missing dependency",
                         "The Python package 'reportlab' is required to generate PDFs.\n\nInstall it with:\n\npip install reportlab")
    sys.exit(1)

# ---- Paths ----
APP_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(APP_DIR, "billing.db")
INVOICE_DIR = os.path.join(APP_DIR, "invoices")
REPORT_DIR = os.path.join(APP_DIR, "reports")
os.makedirs(INVOICE_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

# ----------------- Database initialization & safe migration -----------------
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # Try to create the tables with the desired schema (if they don't exist)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS invoices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_no TEXT,
        customer TEXT,
        date TEXT,
        subtotal REAL,
        gst_total REAL,
        grand_total REAL
    );
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        invoice_id INTEGER,
        description TEXT,
        qty INTEGER,
        rate REAL,
        gst_percent REAL,
        line_total REAL,
        FOREIGN KEY(invoice_id) REFERENCES invoices(id)
    );
    """)
    conn.commit()

    # Safe migration: add missing columns when an older schema exists
    # Check invoices columns
    cur.execute("PRAGMA table_info(invoices);")
    cols = [r[1] for r in cur.fetchall()]  # r[1] is column name
    # Desired columns and types
    desired = {
        "invoice_no": "TEXT",
        "subtotal": "REAL",
        "gst_total": "REAL",
        "grand_total": "REAL"
    }
    # Map old names (if present) to desired columns to copy values
    # If older table used 'total' and 'gst' columns, copy them into new columns
    if "total" in cols and "subtotal" not in cols:
        try:
            cur.execute("ALTER TABLE invoices ADD COLUMN subtotal REAL;")
            cur.execute("UPDATE invoices SET subtotal = total WHERE subtotal IS NULL;")
        except Exception:
            pass
    if "gst" in cols and "gst_total" not in cols:
        try:
            cur.execute("ALTER TABLE invoices ADD COLUMN gst_total REAL;")
            cur.execute("UPDATE invoices SET gst_total = gst WHERE gst_total IS NULL;")
        except Exception:
            pass
    # Add any other missing desired columns
    for col, ctype in desired.items():
        if col not in cols:
            try:
                cur.execute(f"ALTER TABLE invoices ADD COLUMN {col} {ctype};")
            except Exception:
                pass

    # Ensure items table has expected columns
    cur.execute("PRAGMA table_info(items);")
    item_cols = [r[1] for r in cur.fetchall()]
    desired_items = {
        "description": "TEXT",
        "qty": "INTEGER",
        "rate": "REAL",
        "gst_percent": "REAL",
        "line_total": "REAL"
    }
    for col, ctype in desired_items.items():
        if col not in item_cols:
            try:
                cur.execute(f"ALTER TABLE items ADD COLUMN {col} {ctype};")
            except Exception:
                pass

    conn.commit()
    conn.close()

# ----------------- Utilities -----------------
def open_file_cross_platform(path):
    try:
        if sys.platform.startswith('win'):
            os.startfile(path)
        else:
            webbrowser.open_new(path)
    except Exception as e:
        print("Could not open file automatically:", e)

def safe_float(s):
    try:
        return float(s)
    except Exception:
        return 0.0

def safe_int(s):
    try:
        return int(s)
    except Exception:
        return 0

# ----------------- PDF Generation -----------------
def generate_invoice_pdf(invoice_no, customer, date_str, rows, subtotal, gst_total, grand_total):
    """
    rows: list of tuples (desc, qty, rate, gst_pct, line_total)
    """
    timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    filename = os.path.join(INVOICE_DIR, f"Invoice_{invoice_no}_{timestamp}.pdf")
    doc = SimpleDocTemplate(filename, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=30)
    styles = getSampleStyleSheet()
    elements = []

    # Header
    elements.append(Paragraph("<b>Ani Super Market</b>", styles['Title']))
    elements.append(Paragraph("Address line 1 | Address line 2", styles['Normal']))
    elements.append(Paragraph("Phone: +91-XXXXXXXXXX | Email: shop@example.com", styles['Normal']))
    elements.append(Spacer(1, 12))

    # Invoice info
    elements.append(Paragraph(f"<b>Invoice No:</b> {invoice_no}", styles['Normal']))
    elements.append(Paragraph(f"<b>Date:</b> {date_str}", styles['Normal']))
    elements.append(Paragraph(f"<b>Customer:</b> {customer}", styles['Normal']))
    elements.append(Spacer(1, 12))

    # Table content
    data = [["Description", "Qty", "Rate", "GST %", "Line Total"]]
    for r in rows:
        data.append([r[0], str(r[1]), f"{r[2]:.2f}", f"{r[3]:.1f}", f"₹ {r[4]:.2f}"])

    data.append(["", "", "", "Subtotal", f"₹ {subtotal:.2f}"])
    data.append(["", "", "", "GST Total", f"₹ {gst_total:.2f}"])
    data.append(["", "", "", "<b>Grand Total</b>", f"₹ {grand_total:.2f}"])

    table = Table(data, colWidths=[240, 50, 70, 60, 90])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#2F80ED")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.white),
        ('ALIGN', (1,1), (-1,-1), 'CENTER'),
        ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ('BACKGROUND',(0,1),(-1,-1),colors.whitesmoke),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 12))
    elements.append(Paragraph("Thank you for your business!", styles['Italic']))

    try:
        doc.build(elements)
    except PermissionError:
        messagebox.showerror("Permission Denied", f"Cannot write file {filename}. Close it if open and try again.")
        return None
    return filename

def generate_report_pdf(period="daily"):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    today = datetime.date.today()
    if period == "daily":
        date_str = today.isoformat()
        cur.execute("SELECT id, invoice_no, customer, date, subtotal, gst_total, grand_total FROM invoices WHERE date=?", (date_str,))
        rows = cur.fetchall()
        if not rows:
            messagebox.showinfo("Report", f"No invoices found for {date_str}")
            conn.close()
            return None
        filename = os.path.join(REPORT_DIR, f"SalesReport_Daily_{today.strftime('%Y%m%d')}.pdf")
        title = f"Daily Sales Report - {date_str}"
    else:
        month = today.strftime("%Y-%m")
        cur.execute("SELECT id, invoice_no, customer, date, subtotal, gst_total, grand_total FROM invoices WHERE substr(date,1,7)=?", (month,))
        rows = cur.fetchall()
        if not rows:
            messagebox.showinfo("Report", f"No invoices found for {month}")
            conn.close()
            return None
        filename = os.path.join(REPORT_DIR, f"SalesReport_Monthly_{today.strftime('%Y%m')}.pdf")
        title = f"Monthly Sales Report - {month}"
    conn.close()

    doc = SimpleDocTemplate(filename, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"<b>{title}</b>", styles['Title']), Spacer(1,12)]

    data = [["ID","Invoice No","Customer","Date","Subtotal","GST","Grand Total"]]
    for r in rows:
        data.append([r[0], r[1], r[2], r[3], f"₹ {r[4]:.2f}", f"₹ {r[5]:.2f}", f"₹ {r[6]:.2f}"])

    table = Table(data, colWidths=[40,80,140,70,70,70,80])
    table.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),colors.HexColor("#2D9CDB")),
        ('TEXTCOLOR',(0,0),(-1,0),colors.white),
        ('GRID',(0,0),(-1,-1),0.5,colors.grey),
        ('ALIGN',(4,1),(-1,-1),'RIGHT'),
    ]))
    elements.append(table)
    try:
        doc.build(elements)
    except PermissionError:
        messagebox.showerror("Permission Denied", f"Cannot write file {filename}. Close it if open and try again.")
        return None
    return filename

# ----------------- Tkinter App -----------------
class BillingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Billing & Invoice System")
        self.root.geometry("920x660")

        # Top frame - customer details
        top = ttk.Frame(root, padding=10)
        top.pack(fill='x')

        ttk.Label(top, text="Invoice No:", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky='w')
        self.invoice_no_var = tk.StringVar(value=f"INV{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
        ttk.Entry(top, textvariable=self.invoice_no_var, width=20).grid(row=0, column=1, padx=5)

        ttk.Label(top, text="Customer:", font=("Arial", 10, "bold")).grid(row=0, column=2, sticky='w', padx=(20,0))
        self.customer_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.customer_var, width=36).grid(row=0, column=3, padx=5)

        ttk.Label(top, text="Date:", font=("Arial", 10, "bold")).grid(row=0, column=4, sticky='w', padx=(20,0))
        self.date_var = tk.StringVar(value=datetime.date.today().isoformat())
        ttk.Entry(top, textvariable=self.date_var, width=16).grid(row=0, column=5, padx=5)

        # Middle frame - items input
        mid = ttk.Frame(root, padding=10)
        mid.pack(fill='x')

        ttk.Label(mid, text="Description").grid(row=0, column=0, padx=3, pady=3)
        ttk.Label(mid, text="Qty").grid(row=0, column=1, padx=3, pady=3)
        ttk.Label(mid, text="Rate").grid(row=0, column=2, padx=3, pady=3)
        ttk.Label(mid, text="GST%").grid(row=0, column=3, padx=3, pady=3)

        self.desc_entry = ttk.Entry(mid, width=50)
        self.desc_entry.grid(row=1, column=0, padx=3, pady=3)
        self.qty_entry = ttk.Entry(mid, width=8)
        self.qty_entry.grid(row=1, column=1, padx=3, pady=3)
        self.rate_entry = ttk.Entry(mid, width=12)
        self.rate_entry.grid(row=1, column=2, padx=3, pady=3)
        self.gst_entry = ttk.Entry(mid, width=8)
        self.gst_entry.grid(row=1, column=3, padx=3, pady=3)

        ttk.Button(mid, text="Add to Bill", command=self.add_item).grid(row=1, column=4, padx=10)
        ttk.Button(mid, text="Remove Selected", command=self.remove_selected).grid(row=1, column=5, padx=5)

        # Treeview - bill lines
        tree_frame = ttk.Frame(root, padding=10)
        tree_frame.pack(fill='both', expand=True)

        cols = ("Description","Qty","Rate","GST%","Line Total")
        self.tree = ttk.Treeview(tree_frame, columns=cols, show='headings', height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            if c == "Description":
                self.tree.column(c, width=420, anchor='w')
            else:
                self.tree.column(c, width=100, anchor='center')
        self.tree.pack(side='left', fill='both', expand=True)

        scrollbar = ttk.Scrollbar(tree_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side='right', fill='y')

        # Bottom - totals & actions
        bottom = ttk.Frame(root, padding=10)
        bottom.pack(fill='x')

        ttk.Label(bottom, text="Subtotal:", font=("Arial", 11, "bold")).grid(row=0, column=0, sticky='w')
        self.subtotal_var = tk.StringVar(value="₹ 0.00")
        ttk.Label(bottom, textvariable=self.subtotal_var, font=("Arial", 11)).grid(row=0, column=1, sticky='w', padx=(5,20))

        ttk.Label(bottom, text="GST Total:", font=("Arial", 11, "bold")).grid(row=0, column=2, sticky='w')
        self.gst_total_var = tk.StringVar(value="₹ 0.00")
        ttk.Label(bottom, textvariable=self.gst_total_var, font=("Arial", 11)).grid(row=0, column=3, sticky='w', padx=(5,20))

        ttk.Label(bottom, text="Grand Total:", font=("Arial", 12, "bold")).grid(row=0, column=4, sticky='w')
        self.grand_total_var = tk.StringVar(value="₹ 0.00")
        ttk.Label(bottom, textvariable=self.grand_total_var, font=("Arial", 12, "bold"), foreground="blue").grid(row=0, column=5, sticky='w', padx=(5,20))

        ttk.Button(bottom, text="Save Invoice & PDF", command=self.save_invoice).grid(row=0, column=6, padx=10)
        ttk.Button(bottom, text="Daily Report (PDF)", command=lambda: self.generate_report("daily")).grid(row=0, column=7, padx=5)
        ttk.Button(bottom, text="Monthly Report (PDF)", command=lambda: self.generate_report("monthly")).grid(row=0, column=8, padx=5)

        # internal storage of lines
        self.lines = []

    def add_item(self):
        desc = self.desc_entry.get().strip()
        qty = safe_int(self.qty_entry.get().strip())
        rate = safe_float(self.rate_entry.get().strip())
        gst_pct = safe_float(self.gst_entry.get().strip())

        if not desc:
            messagebox.showwarning("Input required", "Please enter an item description.")
            return
        if qty <= 0:
            messagebox.showwarning("Invalid quantity", "Quantity must be greater than zero.")
            return
        if rate <= 0:
            messagebox.showwarning("Invalid rate", "Rate must be greater than zero.")
            return

        line_total = qty * rate
        gst_amount = line_total * (gst_pct / 100.0)
        line_total_with_gst = line_total + gst_amount

        # store raw numbers for DB and PDF
        self.lines.append((desc, qty, rate, gst_pct, round(line_total_with_gst, 2)))
        self.tree.insert('', 'end', values=(desc, qty, f"{rate:.2f}", f"{gst_pct:.1f}", f"{line_total_with_gst:.2f}"))

        # clear inputs
        self.desc_entry.delete(0, tk.END)
        self.qty_entry.delete(0, tk.END)
        self.rate_entry.delete(0, tk.END)
        self.gst_entry.delete(0, tk.END)

        self.update_totals()

    def remove_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        # remove in reverse order to keep indexes correct
        for iid in reversed(sel):
            idx = self.tree.index(iid)
            self.tree.delete(iid)
            try:
                del self.lines[idx]
            except Exception:
                pass
        self.update_totals()

    def update_totals(self):
        subtotal = 0.0
        gst_total = 0.0
        for (desc, qty, rate, gst_pct, line_with_gst) in self.lines:
            base = qty * rate
            subtotal += base
            gst_total += base * gst_pct / 100.0
        grand = subtotal + gst_total
        self.subtotal_var.set(f"₹ {subtotal:.2f}")
        self.gst_total_var.set(f"₹ {gst_total:.2f}")
        self.grand_total_var.set(f"₹ {grand:.2f}")

    def save_invoice(self):
        customer = self.customer_var.get().strip()
        if not customer:
            messagebox.showwarning("Missing", "Customer name is required.")
            return
        if not self.lines:
            messagebox.showwarning("Missing", "Add at least one item.")
            return

        invoice_no = self.invoice_no_var.get()
        date_str = self.date_var.get()
        subtotal = sum(qty * rate for (_, qty, rate, _, _) in self.lines)
        gst_total = sum(qty * rate * (gst_pct / 100.0) for (_, qty, rate, gst_pct, _) in self.lines)
        grand_total = subtotal + gst_total

        try:
            conn = sqlite3.connect(DB_PATH)
            cur = conn.cursor()
            cur.execute("INSERT INTO invoices (invoice_no, customer, date, subtotal, gst_total, grand_total) VALUES (?,?,?,?,?,?)",
                        (invoice_no, customer, date_str, subtotal, gst_total, grand_total))
            invoice_id = cur.lastrowid
            for (desc, qty, rate, gst_pct, line_with_gst) in self.lines:
                cur.execute("INSERT INTO items (invoice_id, description, qty, rate, gst_percent, line_total) VALUES (?,?,?,?,?,?)",
                            (invoice_id, desc, qty, rate, gst_pct, line_with_gst))
            conn.commit()
            conn.close()
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("DB Error", f"Failed to save invoice: {e}")
            return

        # Generate PDF
        pdf_file = generate_invoice_pdf(invoice_no, customer, date_str, self.lines, subtotal, gst_total, grand_total)
        if pdf_file:
            open_file_cross_platform(pdf_file)

        # Reset UI for next invoice
        self.tree.delete(*self.tree.get_children())
        self.lines.clear()
        self.update_totals()
        self.invoice_no_var.set(f"INV{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}")
        messagebox.showinfo("Saved", "Invoice saved and PDF generated.")

    def generate_report(self, period):
        try:
            pdf = generate_report_pdf(period)
            if pdf:
                open_file_cross_platform(pdf)
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("Report Error", f"Failed to generate report: {e}")

# ----------------- Run -----------------
def main():
    init_db()
    root = tk.Tk()
    app = BillingApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()

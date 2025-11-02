from flask import Flask, render_template, request
import os
import csv
import io
import qrcode
import uuid
import datetime
import base64
from PIL import Image
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
SMTP_USER = os.getenv("SMTP_USER")
SMTP_PASS = os.getenv("SMTP_PASS")
FROM_EMAIL = os.getenv("FROM_EMAIL", SMTP_USER)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-me")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(BASE_DIR, "attendees.csv")

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        # collect form data
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        institute = request.form.get("institute", "").strip()
        user_class = request.form.get("user_class", "").strip()

        # create ticket id
        ticket_id = str(uuid.uuid4())[:8]
        timestamp = datetime.datetime.utcnow().isoformat()

        # prepare QR payload
        qr_text = f"TICKET:{ticket_id};NAME:{full_name};EMAIL:{email};INS:{institute};CLS:{user_class};ISSUED:{timestamp}"

        # generate a higher-resolution, high-contrast QR code image for better scanning
        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_text)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white").convert('RGB')

        # Optionally upscale to make the PNG larger and crisper for some scanners
        scale_up = 2
        new_size = (qr_img.size[0] * scale_up, qr_img.size[1] * scale_up)
        qr_img = qr_img.resize(new_size, Image.NEAREST)

        buf = io.BytesIO()
        qr_img.save(buf, format='PNG')
        buf.seek(0)

        # save submission to CSV
        file_exists = os.path.isfile(CSV_FILE)
        with open(CSV_FILE, 'a', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(['ticket_id','name','email','institute','class','timestamp'])
            writer.writerow([ticket_id, full_name, email, institute, user_class, timestamp])

        # try to send email if SMTP configured
        email_sent = False
        if SMTP_HOST and SMTP_USER and SMTP_PASS and email:
            try:
                msg = EmailMessage()
                msg['Subject'] = 'Your Event Ticket'
                msg['From'] = FROM_EMAIL or SMTP_USER
                msg['To'] = email
                msg.set_content(f"Hello {full_name},\n\nAttached is your ticket QR code.\nTicket ID: {ticket_id}\n\nBring this QR code to the event for check-in.")

                # attach PNG
                buf.seek(0)
                msg.add_attachment(buf.read(), maintype='image', subtype='png', filename=f'ticket_{ticket_id}.png')

                with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                    server.starttls()
                    server.login(SMTP_USER, SMTP_PASS)
                    server.send_message(msg)
                email_sent = True
            except Exception as e:
                print('Email sending failed:', e)
                email_sent = False

        # prepare data URI to show QR on success page
        buf.seek(0)
        qr_b64 = base64.b64encode(buf.read()).decode('utf-8')
        data_uri = f"data:image/png;base64,{qr_b64}"

        return render_template('index.html', success=True, ticket_id=ticket_id, qr_datauri=data_uri, email_sent=email_sent)

    return render_template('index.html')

if __name__ == '__main__':
    debug_mode = os.getenv("FLASK_ENV") != "production"
    app.run(debug=debug_mode, host='0.0.0.0', port=8080)

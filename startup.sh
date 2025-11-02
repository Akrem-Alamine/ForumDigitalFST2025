#!/bin/bash
# Startup script for Google Cloud VM

set -e

# Update system
sudo apt-get update
sudo apt-get install -y python3-pip python3-venv git nginx certbot python3-certbot-nginx

# Create app directory
cd /home/ubuntu
git clone <YOUR_REPO_URL> forum-digital-fst || echo "Repo already exists"
cd forum-digital-fst

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
pip install gunicorn

# Create .env file (IMPORTANT: Update these values)
cat > .env << 'EOF'
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=akrem.alamine@gmail.com
SMTP_PASS=your_app_password_here
FROM_EMAIL=akrem.alamine@gmail.com
SECRET_KEY=your-secure-random-key-here
FLASK_ENV=production
EOF

# Set up systemd service
sudo tee /etc/systemd/system/forum-digital.service > /dev/null << 'EOF'
[Unit]
Description=Forum Digital FST Event Registration
After=network.target

[Service]
Type=notify
User=ubuntu
WorkingDirectory=/home/ubuntu/forum-digital-fst
ExecStart=/home/ubuntu/forum-digital-fst/venv/bin/gunicorn -w 4 -b 127.0.0.1:8080 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Enable and start service
sudo systemctl daemon-reload
sudo systemctl enable forum-digital
sudo systemctl start forum-digital

# Configure Nginx
sudo tee /etc/nginx/sites-available/default > /dev/null << 'EOF'
server {
    listen 80 default_server;
    server_name _;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /static/ {
        alias /home/ubuntu/forum-digital-fst/static/;
    }
}
EOF

sudo nginx -t
sudo systemctl enable nginx
sudo systemctl restart nginx

echo "✓ Setup complete! App should be running on port 80"

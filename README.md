# Web Network Manager

Web-based management panel for Linux server network and firewall configuration.

## 1. Overview

Web Network Manager (WNM) is a FastAPI application for managing server network settings through a web interface.

Features:

- View network forwarding status.
- View firewall status.
- View NAT rules.
- View existing IP forwarding rules.
- Add and delete forwarding rules.
- Execute privileged operations through a restricted sudo helper.
- Run as a systemd service.
- Basic Authentication for dashboard access.

## 2. Architecture

WNM uses the following components:

- **FastAPI** — backend application.
- **Jinja2** — dashboard template.
- **Uvicorn** — application server.
- **wnm-apply** — privileged helper for network and firewall operations.
- **sudoers** — restricts privileged commands.
- **systemd** — manages application service.

The application runs as the unprivileged `wnm` user. Privileged operations are executed through the helper `/usr/local/sbin/wnm-apply`.

## 3. Requirements

Target environment:

- Ubuntu Server 22.04 LTS or compatible.
- Python 3.10 or newer.
- Git.
- iptables.
- UFW.
- systemd.
- sudo.

Install required packages:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip iptables ufw sudo
```

Do not enable or reset an existing firewall without reviewing the server's current firewall configuration.

## 4. Download Project

The repository is:

`git@github.com:ragaakainfinity/web-managed-server.git`

Create the installation directory:

```bash
sudo mkdir -p /opt/web-network-manager
sudo chown "$USER":"$(id -gn)" /opt/web-network-manager
```

Clone the repository:

```bash
git clone git@github.com:ragaakainfinity/web-managed-server.git /opt/web-network-manager
```

The server must have GitHub SSH access to the private repository. Run Git commands using the deployment account, not root.

Enter the project:

```bash
cd /opt/web-network-manager
```

## 5. Install Python Dependencies

Create the virtual environment:

```bash
python3 -m venv venv
```

Activate it:

```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

Verify installation:

```bash
pip show fastapi uvicorn jinja2
```

## 6. Create Service User

Create a dedicated system account:

```bash
sudo useradd --system --user-group \
  --no-create-home \
  --home-dir /nonexistent \
  --shell /usr/sbin/nologin \
  wnm
```

If the account already exists, do not create it again.

Set project permissions:

```bash
sudo chown -R "$USER":wnm /opt/web-network-manager
sudo chmod -R g+rX /opt/web-network-manager
sudo chmod 750 /opt/web-network-manager/scripts/wnm-apply
```

The deployment account remains the owner of the repository so it can perform Git updates. The `wnm` group provides read access to the application files.

## 7. Configure Application Environment

Create the environment file:

```bash
sudo nano /etc/web-network-manager.env
```

Set the dashboard credentials:

```ini
WNM_USER=admin
WNM_PASSWORD=CHANGE_TO_A_STRONG_PASSWORD
```

Use a strong, unique password.

Restrict access:

```bash
sudo chown root:root /etc/web-network-manager.env
sudo chmod 600 /etc/web-network-manager.env
```

The environment file must not be committed to Git.

## 8. Install Privileged Helper

Install the helper:

```bash
sudo install -o root -g root -m 750 \
  /opt/web-network-manager/scripts/wnm-apply \
  /usr/local/sbin/wnm-apply
```

Verify:

```bash
sudo ls -l /usr/local/sbin/wnm-apply
```

Expected ownership:

```text
root root
```

## 9. Configure Sudoers

Install the project's sudoers configuration:

```bash
sudo install -o root -g root -m 440 \
  /opt/web-network-manager/wnm.sudoers \
  /etc/sudoers.d/web-network-manager
```

Validate the configuration:

```bash
sudo visudo -cf /etc/sudoers.d/web-network-manager
```

Expected result:

```text
parsed OK
```

The sudoers configuration must match the helper path and commands used by the installed project. Do not grant unrestricted sudo access to the application account.

## 10. Configure systemd

Copy the service file:

```bash
sudo cp /opt/web-network-manager/web-network-manager.service \
  /etc/systemd/system/web-network-manager.service
```

Edit the service:

```bash
sudo nano /etc/systemd/system/web-network-manager.service
```

Check these settings:

```ini
[Unit]
Description=Web Network Manager
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=wnm
Group=wnm
WorkingDirectory=/opt/web-network-manager
EnvironmentFile=/etc/web-network-manager.env
ExecStart=/opt/web-network-manager/venv/bin/uvicorn app:app --host SERVER_IP --port 8765
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=true
ReadOnlyPaths=/proc/sys/net
CapabilityBoundingSet=
LockPersonality=true

[Install]
WantedBy=multi-user.target
```

Replace `SERVER_IP` with the actual IP address assigned to the target server.

For example:

```ini
ExecStart=/opt/web-network-manager/venv/bin/uvicorn app:app --host 10.10.172.233 --port 8765
```

Do not use `0.0.0.0` unless you intentionally want the application to listen on every network interface.

Reload and start the service:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now web-network-manager
```

Check status:

```bash
sudo systemctl status web-network-manager
```

Check logs:

```bash
sudo journalctl -u web-network-manager -n 100 --no-pager
```

## 11. Firewall Access

Allow access to port `8765` only from the trusted management network.

Example using UFW:

```bash
sudo ufw allow from 10.10.172.0/24 to any port 8765 proto tcp
```

Replace the subnet with the actual management network.

Review the existing firewall rules before applying changes. Do not expose the dashboard directly to the public internet.

## 12. Access Dashboard

Open the following address from an authorized network:

```text
http://SERVER_IP:8765
```

Example:

```text
http://10.10.172.233:8765
```

Log in using the credentials configured in:

```text
/etc/web-network-manager.env
```

## 13. Verify Installation

Check the service:

```bash
sudo systemctl is-active web-network-manager
```

Check the listening port:

```bash
sudo ss -lntp | grep 8765
```

Check helper permissions:

```bash
sudo ls -l /usr/local/sbin/wnm-apply
```

Check sudoers:

```bash
sudo visudo -c
```

Finally, verify these functions from the dashboard:

1. Network forwarding status.
2. Firewall status.
3. NAT information.
4. Forwarding rule list.
5. Add a forwarding rule.
6. Delete a forwarding rule.

Perform forwarding tests only with rules and destinations approved for that server.

## 14. Update Application

Run Git operations using the deployment account that owns the repository:

```bash
cd /opt/web-network-manager
git pull origin main
```

If the helper has changed, reinstall it:

```bash
sudo install -o root -g root -m 750 \
  /opt/web-network-manager/scripts/wnm-apply \
  /usr/local/sbin/wnm-apply
```

If the sudoers file has changed, reinstall and validate it:

```bash
sudo install -o root -g root -m 440 \
  /opt/web-network-manager/wnm.sudoers \
  /etc/sudoers.d/web-network-manager

sudo visudo -cf /etc/sudoers.d/web-network-manager
```

Restart the application:

```bash
sudo systemctl restart web-network-manager
sudo systemctl status web-network-manager
```

## 15. Troubleshooting

View service logs:

```bash
sudo journalctl -u web-network-manager -f
```

Check service status:

```bash
sudo systemctl status web-network-manager
```

Check application port:

```bash
sudo ss -lntp | grep 8765
```

Check helper:

```bash
sudo ls -l /usr/local/sbin/wnm-apply
```

Check sudoers syntax:

```bash
sudo visudo -c
```

If the dashboard cannot be accessed, verify:

- The configured server IP.
- The systemd service status.
- Port 8765 firewall access.
- The application logs.

If a privileged operation fails, verify the helper installation, sudoers configuration, and permissions.

## 16. Security Notes

- Keep dashboard credentials private.
- Restrict dashboard access to trusted management networks.
- Do not expose port 8765 publicly.
- Do not grant unrestricted sudo permissions to `wnm`.
- Keep `/etc/web-network-manager.env` outside the Git repository.
- Review forwarding and firewall changes before applying them.
- Keep the helper owned by root and non-writable by the application account.

---

**Project Repository:**
https://github.com/ragaakainfinity/web-managed-server

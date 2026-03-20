#!/usr/bin/env python3
"""
Automated SSH Server Setup Script for Linux
Sets up OpenSSH server with port 22 and a specified password.
Must be run as root (sudo).
"""

import subprocess
import sys
import os
import platform


def run_command(command, check=True):
    """Run a shell command and return the result."""
    print(f"  >> {command}")
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True
    )
    if check and result.returncode != 0:
        print(f"  [ERROR] {result.stderr.strip()}")
        sys.exit(1)
    return result


def check_root():
    """Ensure the script is run as root."""
    if os.geteuid() != 0:
        print("[ERROR] This script must be run as root (use sudo).")
        sys.exit(1)


def detect_package_manager():
    """Detect the Linux distribution's package manager."""
    if os.path.exists("/usr/bin/apt") or os.path.exists("/usr/bin/apt-get"):
        return "apt"
    elif os.path.exists("/usr/bin/yum"):
        return "yum"
    elif os.path.exists("/usr/bin/dnf"):
        return "dnf"
    elif os.path.exists("/usr/bin/pacman"):
        return "pacman"
    else:
        print("[ERROR] Unsupported package manager. Please install openssh-server manually.")
        sys.exit(1)


def install_openssh(pkg_manager):
    """Install OpenSSH server if not already installed."""
    print("\n[1/5] Checking / Installing OpenSSH Server...")

    check = run_command("which sshd", check=False)
    if check.returncode == 0:
        print("  OpenSSH server is already installed. Skipping.")
        return

    if pkg_manager == "apt":
        run_command("apt-get update -y")
        run_command("apt-get install -y openssh-server")
    elif pkg_manager == "yum":
        run_command("yum install -y openssh-server")
    elif pkg_manager == "dnf":
        run_command("dnf install -y openssh-server")
    elif pkg_manager == "pacman":
        run_command("pacman -Sy --noconfirm openssh")

    print("  OpenSSH server installed successfully.")


def configure_ssh(port=22):
    """Configure SSH daemon settings."""
    print(f"\n[2/5] Configuring SSH (port={port})...")

    sshd_config_path = "/etc/ssh/sshd_config"

    with open(sshd_config_path, "r") as f:
        config = f.read()

    # Backup original config
    run_command(f"cp {sshd_config_path} {sshd_config_path}.bak")
    print("  Backup saved to /etc/ssh/sshd_config.bak")

    def set_option(cfg, key, value):
        """Set or update a config option."""
        import re
        pattern = rf"^\s*#?\s*{key}\s+.*$"
        new_line = f"{key} {value}"
        if re.search(pattern, cfg, flags=re.MULTILINE):
            cfg = re.sub(pattern, new_line, cfg, flags=re.MULTILINE)
        else:
            cfg += f"\n{new_line}"
        return cfg

    config = set_option(config, "Port", str(port))
    config = set_option(config, "PermitRootLogin", "yes")
    config = set_option(config, "PasswordAuthentication", "yes")
    config = set_option(config, "PubkeyAuthentication", "yes")
    config = set_option(config, "UsePAM", "yes")

    with open(sshd_config_path, "w") as f:
        f.write(config)

    print("  SSH configuration updated.")


def set_root_password(password):
    """Set the root password."""
    print("\n[3/5] Setting root password...")
    result = subprocess.run(
        "chpasswd",
        input=f"root:{password}",
        shell=True,
        capture_output=True,
        text=True
    )
    if result.returncode != 0:
        print(f"  [ERROR] Failed to set password: {result.stderr.strip()}")
        sys.exit(1)
    print("  Root password set successfully.")


def enable_and_start_ssh():
    """Enable SSH service to start on boot and start it now."""
    print("\n[4/5] Enabling and starting SSH service...")

    # Try systemctl first
    result = run_command("systemctl enable ssh 2>/dev/null || systemctl enable sshd 2>/dev/null", check=False)
    result2 = run_command("systemctl restart ssh 2>/dev/null || systemctl restart sshd 2>/dev/null", check=False)

    if result2.returncode != 0:
        # Fallback for systems without systemd
        run_command("service ssh restart 2>/dev/null || service sshd restart 2>/dev/null", check=False)

    print("  SSH service started and enabled on boot.")


def verify_ssh():
    """Verify SSH is running."""
    print("\n[5/5] Verifying SSH is running...")
    result = run_command(
        "ss -tlnp | grep ':22' || netstat -tlnp 2>/dev/null | grep ':22'",
        check=False
    )
    if result.returncode == 0 and "22" in result.stdout:
        print("  SSH is listening on port 22. ✓")
    else:
        print("  Could not confirm SSH on port 22 — please check manually with: ss -tlnp | grep 22")


def open_firewall_port(port=22):
    """Open port in firewall if ufw or firewalld is active."""
    print(f"\n[Bonus] Opening firewall port {port} if applicable...")

    ufw = run_command("ufw status 2>/dev/null", check=False)
    if "active" in ufw.stdout.lower():
        run_command(f"ufw allow {port}/tcp", check=False)
        print(f"  UFW: port {port} allowed.")
        return

    firewalld = run_command("firewall-cmd --state 2>/dev/null", check=False)
    if "running" in firewalld.stdout.lower():
        run_command(f"firewall-cmd --permanent --add-port={port}/tcp", check=False)
        run_command("firewall-cmd --reload", check=False)
        print(f"  firewalld: port {port} allowed.")
        return

    print("  No active firewall detected. Skipping.")


def main():
    SSH_PORT = 22
    SSH_PASSWORD = "replaceyourpassword"

    print("=" * 50)
    print("   Automated SSH Server Setup")
    print("=" * 50)

    check_root()
    pkg_manager = detect_package_manager()
    print(f"  Detected package manager: {pkg_manager}")

    install_openssh(pkg_manager)
    configure_ssh(port=SSH_PORT)
    set_root_password(SSH_PASSWORD)
    enable_and_start_ssh()
    open_firewall_port(SSH_PORT)
    verify_ssh()

    print("\n" + "=" * 50)
    print("  SSH Server Setup Complete!")
    print(f"  Host    : {platform.node()} (this machine)")
    print(f"  Port    : {SSH_PORT}")
    print(f"  User    : root")
    print(f"  Password: {SSH_PASSWORD}")
    print("=" * 50)
    print("\n  Connect with:")
    print(f"    ssh root@<YOUR_SERVER_IP> -p {SSH_PORT}")
    print("\n  [!] Change the password after first login for security!")


if __name__ == "__main__":
    main()

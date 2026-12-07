"""
Cloud Management System
A GUI-based tool for managing VirtualBox VMs and Docker containers/images.
Course: Cloud Computing and Networking
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import subprocess
import threading
import json
import os
import sys
import configparser


# ─────────────────────────────────────────────
# Global path config  (mutable at runtime via Settings tab)
# ─────────────────────────────────────────────

# Common Windows install locations for VBoxManage
_VBOX_WIN_CANDIDATES = [
    r"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe",
    r"C:\Program Files (x86)\Oracle\VirtualBox\VBoxManage.exe",
]

def _detect_vboxmanage():
    """Return the best VBoxManage executable path for this OS."""
    if sys.platform == "win32":
        for candidate in _VBOX_WIN_CANDIDATES:
            if os.path.isfile(candidate):
                return f'"{candidate}"'
        # Fall back: maybe user added it to PATH manually
        return "VBoxManage"
    return "VBoxManage"   # Linux / macOS: rely on PATH

APP_CONFIG = {
    "vboxmanage": _detect_vboxmanage(),
    "docker":     "docker",
}


# ─────────────────────────────────────────────
# Utility helpers
# ─────────────────────────────────────────────

def vbox(subcmd: str) -> str:
    """Build a VBoxManage command using the configured executable path."""
    return f"{APP_CONFIG['vboxmanage']} {subcmd}"

def docker(subcmd: str) -> str:
    """Build a docker command using the configured executable path."""
    return f"{APP_CONFIG['docker']} {subcmd}"

def run_command(cmd, shell=True):
    """Run a shell command and return (stdout, stderr, returncode)."""
    try:
        result = subprocess.run(
            cmd, shell=shell, capture_output=True, text=True, timeout=120
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out.", 1
    except Exception as e:
        return "", str(e), 1


# ─────────────────────────────────────────────
# Styled output console widget
# ─────────────────────────────────────────────

class OutputConsole(tk.Frame):
    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self.text = scrolledtext.ScrolledText(
            self, state="disabled", bg="#1e1e2e", fg="#cdd6f4",
            font=("Consolas", 10), relief="flat", bd=0,
            insertbackground="white", selectbackground="#45475a"
        )
        self.text.pack(fill="both", expand=True)
        self.text.tag_config("ok",    foreground="#a6e3a1")
        self.text.tag_config("err",   foreground="#f38ba8")
        self.text.tag_config("info",  foreground="#89b4fa")
        self.text.tag_config("warn",  foreground="#f9e2af")
        self.text.tag_config("title", foreground="#cba6f7", font=("Consolas", 10, "bold"))

    def clear(self):
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        self.text.config(state="disabled")

    def write(self, msg, tag="info"):
        self.text.config(state="normal")
        self.text.insert("end", msg + "\n", tag)
        self.text.see("end")
        self.text.config(state="disabled")


# ─────────────────────────────────────────────
# Reusable labelled-field helper
# ─────────────────────────────────────────────

def labeled_entry(parent, label, row, default="", width=40):
    tk.Label(parent, text=label, anchor="w", bg="#313244", fg="#cdd6f4",
             font=("Segoe UI", 10)).grid(row=row, column=0, sticky="w", padx=8, pady=4)
    var = tk.StringVar(value=default)
    e = ttk.Entry(parent, textvariable=var, width=width)
    e.grid(row=row, column=1, sticky="ew", padx=8, pady=4)
    return var


# ─────────────────────────────────────────────
# Individual feature frames
# ─────────────────────────────────────────────

class CreateVMFrame(tk.Frame):
    """Feature 1 – Create a VirtualBox VM."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Create Virtual Machine", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=3,
                                                      sticky="w", padx=10, pady=(10, 4))

        self.name   = labeled_entry(self, "VM Name:",       1, "MyVM")
        self.os_type = labeled_entry(self, "OS Type:",      2, "Ubuntu_64")
        self.cpu    = labeled_entry(self, "CPUs:",          3, "2")
        self.ram    = labeled_entry(self, "RAM (MB):",      4, "2048")
        self.disk   = labeled_entry(self, "Disk (MB):",     5, "20000")
        self.vdi    = labeled_entry(self, "VDI Path:",      6, os.path.expanduser("~/VMs"))

        btn_frame = tk.Frame(self, bg="#313244")
        btn_frame.grid(row=7, column=0, columnspan=2, pady=10, padx=8, sticky="w")

        ttk.Button(btn_frame, text="Create VM",   command=self._create).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="From Config", command=self._from_config).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Save Config", command=self._save_config).pack(side="left", padx=4)

        self.columnconfigure(1, weight=1)

    def _params(self):
        return {
            "name":    self.name.get().strip(),
            "os_type": self.os_type.get().strip(),
            "cpu":     self.cpu.get().strip(),
            "ram":     self.ram.get().strip(),
            "disk":    self.disk.get().strip(),
            "vdi":     self.vdi.get().strip(),
        }

    def _validate(self, p):
        if not p["name"]:
            messagebox.showerror("Error", "VM Name is required."); return False
        for field in ("cpu", "ram", "disk"):
            if not p[field].isdigit():
                messagebox.showerror("Error", f"{field.upper()} must be a number."); return False
        return True

    def _create(self):
        p = self._params()
        if not self._validate(p):
            return
        self.console.clear()
        self.console.write(f"► Creating VM '{p['name']}'…", "title")

        def worker():
            vdi_file = os.path.join(p["vdi"], f"{p['name']}.vdi")
            os.makedirs(p["vdi"], exist_ok=True)
            cmds = [
                vbox(f"createvm --name \"{p['name']}\" --ostype {p['os_type']} --register"),
                vbox(f"modifyvm \"{p['name']}\" --cpus {p['cpu']} --memory {p['ram']}"),
                vbox(f"createhd --filename \"{vdi_file}\" --size {p['disk']}"),
                vbox(f"storagectl \"{p['name']}\" --name \"SATA\" --add sata"),
                vbox(f"storageattach \"{p['name']}\" --storagectl \"SATA\" "
                     f"--port 0 --device 0 --type hdd --medium \"{vdi_file}\""),
            ]
            ok = True
            for cmd in cmds:
                out, err, rc = run_command(cmd)
                if out:
                    self.console.write(out, "ok")
                if err:
                    self.console.write(err, "warn")
                if rc != 0:
                    ok = False
            if ok:
                self.console.write(f"✓ VM '{p['name']}' created successfully.", "ok")
            else:
                self.console.write("✗ Some steps failed. Check output above.", "err")

        threading.Thread(target=worker, daemon=True).start()

    def _from_config(self):
        path = filedialog.askopenfilename(filetypes=[("INI files", "*.ini"), ("All", "*.*")])
        if not path:
            return
        cfg = configparser.ConfigParser()
        cfg.read(path)
        if "VM" not in cfg:
            messagebox.showerror("Error", "Config must have a [VM] section."); return
        vm = cfg["VM"]
        self.name.set(vm.get("name", ""))
        self.os_type.set(vm.get("os_type", "Ubuntu_64"))
        self.cpu.set(vm.get("cpu", "2"))
        self.ram.set(vm.get("ram", "2048"))
        self.disk.set(vm.get("disk", "20000"))
        self.vdi.set(vm.get("vdi", os.path.expanduser("~/VMs")))
        self.console.write(f"✓ Config loaded from {path}", "ok")

    def _save_config(self):
        p = self._params()
        path = filedialog.asksaveasfilename(defaultextension=".ini",
                                            filetypes=[("INI files", "*.ini")])
        if not path:
            return
        cfg = configparser.ConfigParser()
        cfg["VM"] = p
        with open(path, "w") as f:
            cfg.write(f)
        self.console.write(f"✓ Config saved to {path}", "ok")


class CreateDockerfileFrame(tk.Frame):
    """Feature 2 – Create a Dockerfile."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Create Dockerfile", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))

        # Save path
        tk.Label(self, text="Save Directory:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", padx=8, pady=4)
        path_frame = tk.Frame(self, bg="#313244")
        path_frame.grid(row=1, column=1, sticky="ew", padx=8)
        self.path_var = tk.StringVar(value=os.path.expanduser("~"))
        ttk.Entry(path_frame, textvariable=self.path_var, width=34).pack(side="left")
        ttk.Button(path_frame, text="Browse", command=self._browse).pack(side="left", padx=4)

        # Filename
        self.fname = labeled_entry(self, "Filename:", 2, "Dockerfile")

        # Starter template
        tk.Label(self, text="Template:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=3, column=0, sticky="w", padx=8, pady=4)
        self.template_var = tk.StringVar(value="blank")
        templates = ["blank", "python-app", "node-app", "nginx"]
        ttk.Combobox(self, textvariable=self.template_var, values=templates,
                     state="readonly", width=20).grid(row=3, column=1, sticky="w", padx=8)

        # Content editor
        tk.Label(self, text="Dockerfile Content:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=4, column=0, sticky="nw", padx=8, pady=4)
        self.content = scrolledtext.ScrolledText(self, height=12, bg="#1e1e2e", fg="#cdd6f4",
                                                  font=("Consolas", 10), relief="flat")
        self.content.grid(row=4, column=1, sticky="nsew", padx=8, pady=4)

        btn_frame = tk.Frame(self, bg="#313244")
        btn_frame.grid(row=5, column=0, columnspan=2, pady=8, padx=8, sticky="w")
        ttk.Button(btn_frame, text="Load Template", command=self._load_template).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Save Dockerfile", command=self._save).pack(side="left", padx=4)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)

    TEMPLATES = {
        "blank": "# Dockerfile\nFROM ubuntu:22.04\n\nRUN apt-get update\n\nCMD [\"/bin/bash\"]\n",
        "python-app": (
            "FROM python:3.11-slim\n\nWORKDIR /app\n\n"
            "COPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\n\n"
            "COPY . .\n\nEXPOSE 8000\n\nCMD [\"python\", \"app.py\"]\n"
        ),
        "node-app": (
            "FROM node:20-alpine\n\nWORKDIR /app\n\n"
            "COPY package*.json ./\nRUN npm install\n\n"
            "COPY . .\n\nEXPOSE 3000\n\nCMD [\"node\", \"index.js\"]\n"
        ),
        "nginx": (
            "FROM nginx:alpine\n\n"
            "COPY ./html /usr/share/nginx/html\n\nEXPOSE 80\n\nCMD [\"nginx\", \"-g\", \"daemon off;\"]\n"
        ),
    }

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.path_var.set(d)

    def _load_template(self):
        tmpl = self.template_var.get()
        self.content.delete("1.0", "end")
        self.content.insert("1.0", self.TEMPLATES.get(tmpl, ""))

    def _save(self):
        directory = self.path_var.get().strip()
        fname = self.fname.get().strip() or "Dockerfile"
        full_path = os.path.join(directory, fname)
        body = self.content.get("1.0", "end").strip()
        if not body:
            messagebox.showerror("Error", "Dockerfile content cannot be empty."); return
        try:
            os.makedirs(directory, exist_ok=True)
            with open(full_path, "w") as f:
                f.write(body)
            self.console.write(f"✓ Dockerfile saved → {full_path}", "ok")
        except Exception as e:
            self.console.write(f"✗ {e}", "err")


class BuildImageFrame(tk.Frame):
    """Feature 3 – Build a Docker image."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Build Docker Image", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))

        # Dockerfile path
        tk.Label(self, text="Dockerfile Path:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=1, column=0, sticky="w", padx=8, pady=4)
        pf = tk.Frame(self, bg="#313244")
        pf.grid(row=1, column=1, sticky="ew", padx=8)
        self.df_path = tk.StringVar()
        ttk.Entry(pf, textvariable=self.df_path, width=34).pack(side="left")
        ttk.Button(pf, text="Browse", command=self._browse).pack(side="left", padx=4)

        self.tag = labeled_entry(self, "Image Name:Tag:", 2, "myimage:latest")

        ttk.Button(self, text="Build Image", command=self._build_image).grid(
            row=3, column=0, columnspan=2, sticky="w", padx=8, pady=10)

        self.columnconfigure(1, weight=1)

    def _browse(self):
        f = filedialog.askopenfilename(filetypes=[("Dockerfile", "Dockerfile*"), ("All", "*.*")])
        if f:
            self.df_path.set(f)

    def _build_image(self):
        df = self.df_path.get().strip()
        tag = self.tag.get().strip()
        if not df or not tag:
            messagebox.showerror("Error", "Both Dockerfile path and image tag are required."); return
        context = os.path.dirname(df)
        self.console.clear()
        self.console.write(f"► Building image '{tag}'…", "title")

        def worker():
            cmd = docker(f"build -f \"{df}\" -t {tag} \"{context}\"")
            out, err, rc = run_command(cmd)
            if out:
                self.console.write(out, "ok")
            if err:
                self.console.write(err, "warn")
            tag_str = "ok" if rc == 0 else "err"
            msg = f"✓ Image '{tag}' built successfully." if rc == 0 else "✗ Build failed."
            self.console.write(msg, tag_str)

        threading.Thread(target=worker, daemon=True).start()


class ListImagesFrame(tk.Frame):
    """Feature 4 – List Docker images."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="List Docker Images", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=10, pady=(10, 6))

        ttk.Button(self, text="Refresh Images", command=self._refresh).pack(
            anchor="w", padx=10, pady=4)

        cols = ("REPOSITORY", "TAG", "IMAGE ID", "CREATED", "SIZE")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=140, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=6)

        sb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(xscrollcommand=sb.set)
        sb.pack(fill="x", padx=10)

    def _refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        out, err, rc = run_command(docker("images --format '{{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}'"))
        if rc != 0:
            self.console.write(f"✗ {err}", "err"); return
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) == 5:
                self.tree.insert("", "end", values=parts)
        self.console.write(f"✓ Found {len(self.tree.get_children())} image(s).", "ok")


class ListContainersFrame(tk.Frame):
    """Feature 5 – List running containers."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Running Containers", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=10, pady=(10, 6))

        ctrl = tk.Frame(self, bg="#313244")
        ctrl.pack(anchor="w", padx=10, pady=4)
        ttk.Button(ctrl, text="Refresh",    command=self._refresh).pack(side="left", padx=4)
        self.show_all = tk.BooleanVar()
        ttk.Checkbutton(ctrl, text="Show all (incl. stopped)",
                        variable=self.show_all).pack(side="left", padx=4)

        cols = ("CONTAINER ID", "IMAGE", "COMMAND", "CREATED", "STATUS", "PORTS", "NAMES")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=14)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=10, pady=6)
        sb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(xscrollcommand=sb.set)
        sb.pack(fill="x", padx=10)

    def _refresh(self):
        for row in self.tree.get_children():
            self.tree.delete(row)
        flag = "-a" if self.show_all.get() else ""
        fmt = "{{.ID}}\t{{.Image}}\t{{.Command}}\t{{.CreatedAt}}\t{{.Status}}\t{{.Ports}}\t{{.Names}}"
        out, err, rc = run_command(docker(f"ps {flag} --format '{fmt}'"))
        if rc != 0:
            self.console.write(f"✗ {err}", "err"); return
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) == 7:
                self.tree.insert("", "end", values=parts)
        self.console.write(f"✓ {len(self.tree.get_children())} container(s) listed.", "ok")


class StopContainerFrame(tk.Frame):
    """Feature 6 – Stop a container."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Stop a Container", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))

        self.cid = labeled_entry(self, "Container ID/Name:", 1)

        btn_frame = tk.Frame(self, bg="#313244")
        btn_frame.grid(row=2, column=0, columnspan=2, pady=8, padx=8, sticky="w")
        ttk.Button(btn_frame, text="Stop",              command=self._stop).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Load Running List", command=self._load_list).pack(side="left", padx=4)

        # Quick-pick list
        tk.Label(self, text="Running containers (click to select):", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=3, column=0, columnspan=2, sticky="w", padx=8)
        self.listbox = tk.Listbox(self, height=8, bg="#1e1e2e", fg="#cdd6f4",
                                   font=("Consolas", 10), selectbackground="#45475a")
        self.listbox.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=8, pady=4)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)

    def _load_list(self):
        self.listbox.delete(0, "end")
        out, err, rc = run_command(docker("ps --format '{{.ID}}  {{.Names}}  {{.Image}}'"))
        if rc != 0:
            self.console.write(f"✗ {err}", "err"); return
        for line in out.splitlines():
            self.listbox.insert("end", line)

    def _on_select(self, _event):
        sel = self.listbox.curselection()
        if sel:
            first_token = self.listbox.get(sel[0]).split()[0]
            self.cid.set(first_token)

    def _stop(self):
        cid = self.cid.get().strip()
        if not cid:
            messagebox.showerror("Error", "Enter a container ID or name."); return
        if not messagebox.askyesno("Confirm", f"Stop container '{cid}'?"):
            return
        out, err, rc = run_command(docker(f"stop {cid}"))
        if rc == 0:
            self.console.write(f"✓ Container '{cid}' stopped.", "ok")
            self._load_list()
        else:
            self.console.write(f"✗ {err}", "err")


class SearchImageFrame(tk.Frame):
    """Feature 7 – Search local Docker images."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Search Local Images", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))
        self.query = labeled_entry(self, "Image Name/Tag:", 1)

        btn_frame = tk.Frame(self, bg="#313244")
        btn_frame.grid(row=2, column=0, columnspan=2, sticky="w", padx=8, pady=6)
        ttk.Button(btn_frame, text="Search", command=self._search).pack(side="left", padx=4)

        cols = ("REPOSITORY", "TAG", "IMAGE ID", "CREATED", "SIZE")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=140)
        self.tree.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=8, pady=4)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(3, weight=1)

    def _search(self):
        q = self.query.get().strip()
        if not q:
            messagebox.showerror("Error", "Enter an image name or tag."); return
        for row in self.tree.get_children():
            self.tree.delete(row)
        out, err, rc = run_command(
            docker("images --format '{{.Repository}}\t{{.Tag}}\t{{.ID}}\t{{.CreatedSince}}\t{{.Size}}'")
        )
        if rc != 0:
            self.console.write(f"✗ {err}", "err"); return
        found = 0
        for line in out.splitlines():
            if q.lower() in line.lower():
                parts = line.split("\t")
                if len(parts) == 5:
                    self.tree.insert("", "end", values=parts)
                    found += 1
        self.console.write(f"✓ {found} match(es) for '{q}'.", "ok" if found else "warn")


class DockerHubSearchFrame(tk.Frame):
    """Feature 8 – Search DockerHub."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Search DockerHub", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))
        self.query = labeled_entry(self, "Image Name:", 1)
        self.limit = labeled_entry(self, "Max Results:", 2, "10", width=8)

        ttk.Button(self, text="Search DockerHub", command=self._search).grid(
            row=3, column=0, columnspan=2, sticky="w", padx=8, pady=8)

        cols = ("NAME", "DESCRIPTION", "STARS", "OFFICIAL", "AUTOMATED")
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        self.tree.heading("NAME",        text="Name");         self.tree.column("NAME", width=180)
        self.tree.heading("DESCRIPTION", text="Description");  self.tree.column("DESCRIPTION", width=280)
        self.tree.heading("STARS",       text="Stars");        self.tree.column("STARS", width=60)
        self.tree.heading("OFFICIAL",    text="Official");     self.tree.column("OFFICIAL", width=60)
        self.tree.heading("AUTOMATED",   text="Automated");    self.tree.column("AUTOMATED", width=80)
        self.tree.grid(row=4, column=0, columnspan=2, sticky="nsew", padx=8, pady=4)

        self.columnconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)

    def _search(self):
        q = self.query.get().strip()
        if not q:
            messagebox.showerror("Error", "Enter an image name."); return
        limit = self.limit.get().strip()
        limit = limit if limit.isdigit() else "10"
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.console.write(f"► Searching DockerHub for '{q}'…", "info")

        def worker():
            out, err, rc = run_command(
                docker(f"search {q} --limit {limit} --format '{{.Name}}\t{{.Description}}\t{{.StarCount}}\t{{.IsOfficial}}\t{{.IsAutomated}}'")
            )
            if rc != 0:
                self.console.write(f"✗ {err}", "err"); return
            for line in out.splitlines():
                parts = line.split("\t")
                if len(parts) == 5:
                    self.tree.insert("", "end", values=parts)
            self.console.write(f"✓ {len(self.tree.get_children())} result(s).", "ok")

        threading.Thread(target=worker, daemon=True).start()


class PullImageFrame(tk.Frame):
    """Feature 9 – Pull an image from DockerHub."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Pull Image from DockerHub", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=2,
                                                      sticky="w", padx=10, pady=(10, 4))
        self.image = labeled_entry(self, "Image Name:Tag:", 1, "ubuntu:22.04")

        ttk.Button(self, text="Pull Image", command=self._pull).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=8, pady=10)

        self.progress = ttk.Progressbar(self, mode="indeterminate")
        self.progress.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=4)

        self.columnconfigure(1, weight=1)

    def _pull(self):
        img = self.image.get().strip()
        if not img:
            messagebox.showerror("Error", "Enter an image name."); return
        self.console.clear()
        self.console.write(f"► Pulling '{img}' from DockerHub…", "title")
        self.progress.start(10)

        def worker():
            out, err, rc = run_command(docker(f"pull {img}"))
            self.progress.stop()
            if out:
                self.console.write(out, "ok")
            if err:
                self.console.write(err, "warn")
            msg = f"✓ '{img}' pulled successfully." if rc == 0 else f"✗ Pull failed."
            self.console.write(msg, "ok" if rc == 0 else "err")

        threading.Thread(target=worker, daemon=True).start()



# ─────────────────────────────────────────────
# Settings frame
# ─────────────────────────────────────────────

class SettingsFrame(tk.Frame):
    """Settings tab - configure paths to VBoxManage and Docker."""

    def __init__(self, parent, console):
        super().__init__(parent, bg="#313244")
        self.console = console
        self._build()

    def _build(self):
        tk.Label(self, text="Settings", bg="#313244", fg="#cba6f7",
                 font=("Segoe UI", 13, "bold")).grid(row=0, column=0, columnspan=3,
                                                      sticky="w", padx=10, pady=(10, 4))

        tk.Label(self, text="Executable paths - edit if a tool is not on your system PATH.",
                 bg="#313244", fg="#6c7086", font=("Segoe UI", 9, "italic")).grid(
                 row=1, column=0, columnspan=3, sticky="w", padx=10, pady=(0, 10))

        # VBoxManage row
        tk.Label(self, text="VBoxManage path:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=2, column=0, sticky="w", padx=8, pady=4)
        self.vbox_var = tk.StringVar(value=APP_CONFIG["vboxmanage"])
        ttk.Entry(self, textvariable=self.vbox_var, width=52).grid(row=2, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(self, text="Browse...", command=self._browse_vbox).grid(row=2, column=2, padx=4, pady=4)

        # Docker row
        tk.Label(self, text="Docker path:", bg="#313244", fg="#cdd6f4",
                 font=("Segoe UI", 10)).grid(row=3, column=0, sticky="w", padx=8, pady=4)
        self.docker_var = tk.StringVar(value=APP_CONFIG["docker"])
        ttk.Entry(self, textvariable=self.docker_var, width=52).grid(row=3, column=1, sticky="ew", padx=8, pady=4)
        ttk.Button(self, text="Browse...", command=self._browse_docker).grid(row=3, column=2, padx=4, pady=4)

        # Buttons
        btn_frame = tk.Frame(self, bg="#313244")
        btn_frame.grid(row=4, column=0, columnspan=3, sticky="w", padx=8, pady=12)
        ttk.Button(btn_frame, text="Save & Apply",    command=self._apply).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Test VBoxManage", command=self._test_vbox).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Test Docker",     command=self._test_docker).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Reset Defaults",  command=self._reset).pack(side="left", padx=8)

        # Windows hint
        hint = (
            "Windows tip: If VBoxManage is not found, click Browse and navigate to:\n"
            "  C:\\Program Files\\Oracle\\VirtualBox\\VBoxManage.exe"
        )
        tk.Label(self, text=hint, bg="#313244", fg="#f9e2af",
                 font=("Segoe UI", 9), justify="left").grid(
                 row=5, column=0, columnspan=3, sticky="w", padx=10, pady=(4, 0))

        self.columnconfigure(1, weight=1)

    def _browse_vbox(self):
        ftypes = [("Executable", "*.exe"), ("All files", "*.*")] if sys.platform == "win32" else [("All files", "*.*")]
        path = filedialog.askopenfilename(title="Locate VBoxManage", filetypes=ftypes)
        if path:
            self.vbox_var.set(f'"{path}"' if " " in path else path)

    def _browse_docker(self):
        ftypes = [("Executable", "*.exe"), ("All files", "*.*")] if sys.platform == "win32" else [("All files", "*.*")]
        path = filedialog.askopenfilename(title="Locate Docker", filetypes=ftypes)
        if path:
            self.docker_var.set(f'"{path}"' if " " in path else path)

    def _apply(self):
        APP_CONFIG["vboxmanage"] = self.vbox_var.get().strip()
        APP_CONFIG["docker"]     = self.docker_var.get().strip()
        self.console.write("Paths saved. New commands will use the updated paths.", "ok")

    def _test_vbox(self):
        self._apply()
        out, err, rc = run_command(vbox("--version"))
        if rc == 0:
            self.console.write(f"VBoxManage OK - version {out}", "ok")
        else:
            self.console.write(f"VBoxManage not found.  {err}", "err")
            self.console.write("  Use Browse... to locate VBoxManage.exe", "warn")

    def _test_docker(self):
        self._apply()
        out, err, rc = run_command(docker("--version"))
        if rc == 0:
            self.console.write(f"Docker OK - {out}", "ok")
        else:
            self.console.write(f"Docker not found.  {err}", "err")
            self.console.write("  Ensure Docker Desktop is installed and running.", "warn")

    def _reset(self):
        self.vbox_var.set(_detect_vboxmanage())
        self.docker_var.set("docker")
        self._apply()
        self.console.write("Paths reset to defaults.", "info")

# ─────────────────────────────────────────────
# Main Application Window
# ─────────────────────────────────────────────

class CloudManagementApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cloud Management System")
        self.geometry("1100x700")
        self.minsize(900, 600)
        self.configure(bg="#1e1e2e")

        self._apply_theme()
        self._build_ui()

    def _apply_theme(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        # Notebook tabs
        style.configure("TNotebook",        background="#1e1e2e", borderwidth=0)
        style.configure("TNotebook.Tab",    background="#313244", foreground="#cdd6f4",
                                            padding=[12, 6], font=("Segoe UI", 10))
        style.map("TNotebook.Tab",          background=[("selected", "#45475a")],
                                            foreground=[("selected", "#cba6f7")])
        # Buttons
        style.configure("TButton",          background="#45475a", foreground="#cdd6f4",
                                            font=("Segoe UI", 10), relief="flat", padding=6)
        style.map("TButton",                background=[("active", "#585b70")])
        # Entries
        style.configure("TEntry",           fieldbackground="#45475a", foreground="#cdd6f4",
                                            insertcolor="#cdd6f4")
        # Treeview
        style.configure("Treeview",         background="#1e1e2e", foreground="#cdd6f4",
                                            fieldbackground="#1e1e2e", rowheight=24,
                                            font=("Consolas", 9))
        style.configure("Treeview.Heading", background="#313244", foreground="#89b4fa",
                                            font=("Segoe UI", 9, "bold"))
        style.map("Treeview",               background=[("selected", "#45475a")])
        # Checkbutton
        style.configure("TCheckbutton",     background="#313244", foreground="#cdd6f4")
        # Combobox
        style.configure("TCombobox",        fieldbackground="#45475a", foreground="#cdd6f4")
        # Progressbar
        style.configure("TProgressbar",     troughcolor="#313244", background="#a6e3a1")

    def _build_ui(self):
        # Header
        header = tk.Frame(self, bg="#181825", height=50)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="☁  Cloud Management System",
                 bg="#181825", fg="#cba6f7",
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=16, pady=10)
        tk.Label(header, text="VirtualBox + Docker",
                 bg="#181825", fg="#6c7086",
                 font=("Segoe UI", 10)).pack(side="right", padx=16)

        # Main pane
        paned = tk.PanedWindow(self, orient="horizontal", bg="#1e1e2e",
                               sashwidth=4, sashrelief="flat")
        paned.pack(fill="both", expand=True, padx=0, pady=0)

        # Left: notebook tabs
        nb_frame = tk.Frame(paned, bg="#1e1e2e")
        paned.add(nb_frame, minsize=550)

        self.nb = ttk.Notebook(nb_frame)
        self.nb.pack(fill="both", expand=True, padx=6, pady=6)

        # Right: output console
        right = tk.Frame(paned, bg="#1e1e2e")
        paned.add(right, minsize=300)

        tk.Label(right, text="Output Console", bg="#1e1e2e", fg="#6c7086",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=8, pady=(6, 0))
        self.console = OutputConsole(right, bg="#1e1e2e")
        self.console.pack(fill="both", expand=True, padx=6, pady=4)
        ttk.Button(right, text="Clear Console",
                   command=self.console.clear).pack(anchor="e", padx=8, pady=4)

        # Add tabs
        tabs = [
            ("🖥  Create VM",        CreateVMFrame),
            ("📄 Dockerfile",        CreateDockerfileFrame),
            ("🔨 Build Image",       BuildImageFrame),
            ("🖼  List Images",       ListImagesFrame),
            ("📦 Containers",        ListContainersFrame),
            ("⏹  Stop Container",    StopContainerFrame),
            ("🔍 Search Local",      SearchImageFrame),
            ("🌐 DockerHub Search",  DockerHubSearchFrame),
            ("⬇  Pull Image",        PullImageFrame),
            ("⚙  Settings",          SettingsFrame),
        ]
        for label, FrameClass in tabs:
            frame = FrameClass(self.nb, self.console)
            self.nb.add(frame, text=label)

        # Welcome message
        self.console.write("Cloud Management System ready.", "title")
        # Auto-test tools on startup and advise user
        def _startup_check():
            import time; time.sleep(0.3)
            _, _, rv = run_command(vbox("--version"))
            if rv != 0:
                self.console.write("VBoxManage not found on PATH.", "warn")
                self.console.write("  -> Open the Settings tab to set the correct path.", "warn")
            _, _, rd = run_command(docker("--version"))
            if rd != 0:
                self.console.write("Docker not found or daemon not running.", "warn")
                self.console.write("  -> Start Docker Desktop, then check Settings tab.", "warn")
            if rv == 0 and rd == 0:
                self.console.write("Both VBoxManage and Docker detected successfully.", "ok")
        threading.Thread(target=_startup_check, daemon=True).start()


# ─────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────

if __name__ == "__main__":
    app = CloudManagementApp()
    app.mainloop()
#!/usr/bin/env python3
"""きつねOC Auxiliary v0.1 — config.plist 編集ツール（Ubuntu/きつねOS用）。

オリジナル実装。保存前に必ずタイムスタンプ付きバックアップを作る。
"""
import argparse
import datetime
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "0.1.0"
NVRAM_GUID = "7C436110-AB2A-4BBB-A880-FE41995C9F82"
CSR_PRESETS = {
    "enabled": bytes.fromhex("00000000"),      # SIP有効
    "partial": bytes.fromhex("03080000"),      # 0x803
    "oclp": bytes.fromhex("030a0000"),         # 0xA03 OCLP root patch用
    "disabled": bytes.fromhex("ff0f0000"),     # 0xFFF ほぼ無効
}
SECURE_BOOT_MODELS = ["Default", "Disabled", "j137", "j680", "j132", "j174",
                      "j140k", "j152f", "j160", "j230k", "j214k", "j223",
                      "j215", "j185f", "j185", "j213", "j140a", "j152f"]


def load_config(path):
    with open(path, "rb") as f:
        return plistlib.load(f)


def backup(path):
    stamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
    dest = Path(str(path) + f".bak-{stamp}")
    shutil.copy2(path, dest)
    return dest


def save_config(path, cfg, make_backup=True):
    bak = backup(path) if make_backup and Path(path).exists() else None
    with open(path, "wb") as f:
        plistlib.dump(cfg, f, sort_keys=False)
    return bak


def nvram(cfg):
    return cfg.setdefault("NVRAM", {}).setdefault("Add", {}).setdefault(NVRAM_GUID, {})


def summarize(cfg):
    nv = cfg.get("NVRAM", {}).get("Add", {}).get(NVRAM_GUID, {})
    generic = cfg.get("PlatformInfo", {}).get("Generic", {})
    kexts = cfg.get("Kernel", {}).get("Add", [])
    acpi = cfg.get("ACPI", {}).get("Add", [])
    csr = nv.get("csr-active-config", b"")
    return {
        "smbios": generic.get("SystemProductName", ""),
        "boot_args": nv.get("boot-args", ""),
        "csr_active_config": csr.hex() if isinstance(csr, bytes) else str(csr),
        "secure_boot_model": cfg.get("Misc", {}).get("Security", {})
                             .get("SecureBootModel", ""),
        "kexts": [(k.get("BundlePath", ""), bool(k.get("Enabled", True)))
                  for k in kexts],
        "acpi": [(a.get("Path", ""), bool(a.get("Enabled", True))) for a in acpi],
    }


def set_boot_args(cfg, value):
    nvram(cfg)["boot-args"] = value


def set_csr_preset(cfg, preset):
    if preset not in CSR_PRESETS:
        raise ValueError(f"未知のプリセット: {preset}（{list(CSR_PRESETS)}）")
    nvram(cfg)["csr-active-config"] = CSR_PRESETS[preset]


def set_secure_boot_model(cfg, value):
    cfg.setdefault("Misc", {}).setdefault("Security", {})["SecureBootModel"] = value


def set_smbios(cfg, model):
    cfg.setdefault("PlatformInfo", {}).setdefault("Generic", {})[
        "SystemProductName"] = model


def toggle_entry(cfg, section, key, name, on):
    """Kernel/Add や ACPI/Add の Enabled を切り替える。見つからなければ例外。"""
    entries = cfg.get(section, {}).get("Add", [])
    for e in entries:
        if e.get(key) == name or e.get(key, "").replace(".kext", "") == name:
            e["Enabled"] = bool(on)
            return e
    raise ValueError(f"{section}に {name} が見つかりません")


def find_ocvalidate(explicit=None):
    candidates = [explicit] if explicit else []
    candidates += [shutil.which("ocvalidate"), shutil.which("ocvalidate.linux")]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def run_ocvalidate(config_path, ocvalidate=None):
    exe = find_ocvalidate(ocvalidate)
    if not exe:
        return None, "ocvalidateが見つかりません（OpenCorePkgのUtilitiesにあります）"
    r = subprocess.run([exe, str(config_path)], capture_output=True,
                       text=True, timeout=30)
    return r.returncode, (r.stdout + r.stderr).strip()


def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("きつねOC Auxiliary")
    root.geometry("720x560")
    state = {"path": None, "cfg": None}
    box = tk.Text(root, height=12)
    box.pack(fill="both", expand=True, padx=8, pady=8)

    def log(msg):
        box.insert("end", str(msg) + "\n")
        box.see("end")

    boot_var = tk.StringVar()
    tk.Label(root, text="boot-args").pack()
    tk.Entry(root, textvariable=boot_var, font=("", 13)).pack(fill="x", padx=8)
    csr_var = tk.StringVar(value="oclp")
    ttk.Combobox(root, textvariable=csr_var,
                 values=list(CSR_PRESETS.keys())).pack(pady=4)

    def on_open():
        path = filedialog.askopenfilename(filetypes=[("plist", "*.plist")])
        if not path:
            return
        state["path"] = path
        state["cfg"] = load_config(path)
        s = summarize(state["cfg"])
        boot_var.set(s["boot_args"])
        log(f"開きました: {path}")
        log(f"SMBIOS={s['smbios']} SecureBootModel={s['secure_boot_model']} "
            f"csr={s['csr_active_config']}")
        for name, on in s["kexts"]:
            log(f"  kext {name}: {'有効' if on else '無効'}")

    def on_save():
        if not state["cfg"]:
            messagebox.showwarning("注意", "先にconfig.plistを開いてね")
            return
        set_boot_args(state["cfg"], boot_var.get())
        set_csr_preset(state["cfg"], csr_var.get())
        bak = save_config(state["path"], state["cfg"])
        log(f"保存しました。バックアップ: {bak}")
        code, out = run_ocvalidate(state["path"])
        log(out)

    tk.Button(root, text="config.plistを開く", font=("", 14),
              command=on_open).pack(fill="x", padx=8, pady=4)
    tk.Button(root, text="保存する（バックアップ付き）", font=("", 16),
              command=on_save).pack(fill="x", padx=8, pady=4)
    root.mainloop()


def main(argv=None):
    p = argparse.ArgumentParser(description="きつねOC Auxiliary — config.plist編集")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("show", help="config.plistの要約を表示")
    s.add_argument("config")
    b = sub.add_parser("set-boot-args", help="boot-argsを設定")
    b.add_argument("config")
    b.add_argument("value")
    t = sub.add_parser("toggle-kext", help="kextの有効/無効を切り替え")
    t.add_argument("config")
    t.add_argument("name")
    t.add_argument("state", choices=["on", "off"])
    c = sub.add_parser("set-csr", help="csr-active-configプリセット")
    c.add_argument("config")
    c.add_argument("preset", choices=list(CSR_PRESETS.keys()))
    v = sub.add_parser("validate", help="ocvalidateで検証")
    v.add_argument("config")
    v.add_argument("--ocvalidate", default=None)
    args = p.parse_args(argv)

    if args.cmd == "show":
        s = summarize(load_config(args.config))
        print(f"SMBIOS: {s['smbios']}")
        print(f"boot-args: {s['boot_args']}")
        print(f"csr-active-config: {s['csr_active_config']}")
        print(f"SecureBootModel: {s['secure_boot_model']}")
        print("kexts:")
        for name, on in s["kexts"]:
            print(f"  {'有効' if on else '無効'} {name}")
        print("ACPI:")
        for name, on in s["acpi"]:
            print(f"  {'有効' if on else '無効'} {name}")
    elif args.cmd == "set-boot-args":
        cfg = load_config(args.config)
        set_boot_args(cfg, args.value)
        bak = save_config(args.config, cfg)
        print(f"boot-argsを設定しました。バックアップ: {bak}")
    elif args.cmd == "toggle-kext":
        cfg = load_config(args.config)
        toggle_entry(cfg, "Kernel", "BundlePath", args.name, args.state == "on")
        bak = save_config(args.config, cfg)
        print(f"{args.name} を {args.state} にしました。バックアップ: {bak}")
    elif args.cmd == "set-csr":
        cfg = load_config(args.config)
        set_csr_preset(cfg, args.preset)
        bak = save_config(args.config, cfg)
        print(f"csr-active-config={args.preset} にしました。バックアップ: {bak}")
    elif args.cmd == "validate":
        code, out = run_ocvalidate(args.config, args.ocvalidate)
        print(out)
        return 0 if code in (0, None) else code
    else:
        run_gui()
    return 0


if __name__ == "__main__":
    sys.exit(main())

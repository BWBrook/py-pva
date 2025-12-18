"""Minimal desktop wrapper (spike).

This module intentionally imports `tkinter` only inside `main()` so that py-pva
remains importable in headless environments where Tk is not installed.
"""

from __future__ import annotations

import argparse
import queue
import threading
from pathlib import Path

from .desktop_runner import (
    DesktopRunOptions,
    DesktopRunResult,
    open_html_report,
    open_in_file_manager,
    run_desktop_job,
)
from .progress import ProgressEvent


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pva-desktop", description="py-pva desktop wrapper (Tk).")
    p.add_argument("--config", default=None, help="Optional config path to prefill.")
    p.add_argument("--out", default=None, help="Optional output directory to prefill.")
    return p


def main(argv: list[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)

    try:
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
    except Exception as exc:  # pragma: no cover
        raise SystemExit(
            "Tkinter is not available in this Python installation.\n"
            "On Linux, install the system Tk package (e.g., python3-tk).\n"
            f"Underlying error: {exc}"
        ) from exc

    root = tk.Tk()
    root.title("py-pva — Desktop runner (spike)")
    root.geometry("760x420")

    q: queue.Queue[tuple[str, object]] = queue.Queue()

    config_var = tk.StringVar(value=str(args.config) if args.config else "")
    out_var = tk.StringVar(value=str(args.out) if args.out else "")
    seed_var = tk.StringVar(value="")
    workers_var = tk.StringVar(value="1")
    overwrite_var = tk.BooleanVar(value=False)
    plots_var = tk.BooleanVar(value=True)
    html_var = tk.BooleanVar(value=True)

    status_var = tk.StringVar(value="Select a config and output directory.")

    last_result: DesktopRunResult | None = None
    last_progress_total: int | None = None

    def browse_config() -> None:
        path = filedialog.askopenfilename(
            title="Select YAML config",
            filetypes=[("YAML", "*.yaml *.yml"), ("All files", "*.*")],
        )
        if path:
            config_var.set(path)

    def browse_out() -> None:
        path = filedialog.askdirectory(title="Select output directory")
        if path:
            out_var.set(path)

    def _set_running(running: bool) -> None:
        if running:
            run_btn.config(state=tk.DISABLED)
            open_btn.config(state=tk.DISABLED)
            open_html_btn.config(state=tk.DISABLED)
            bar.config(mode="determinate")
            bar["value"] = 0
            bar["maximum"] = 1
        else:
            run_btn.config(state=tk.NORMAL)
            if last_result is not None:
                open_btn.config(state=tk.NORMAL)
                if last_result.html_dir is not None:
                    open_html_btn.config(state=tk.NORMAL)

    def run_clicked() -> None:
        nonlocal last_result

        cfg_path = Path(config_var.get()).expanduser()
        out_path = Path(out_var.get()).expanduser()
        if not cfg_path.exists():
            messagebox.showerror("Config missing", f"Config file not found:\n{cfg_path}")
            return
        if str(out_path).strip() == "":
            messagebox.showerror("Output missing", "Please choose an output directory.")
            return

        seed: int | None = None
        if seed_var.get().strip() != "":
            try:
                seed = int(seed_var.get())
            except ValueError:
                messagebox.showerror("Invalid seed", "Seed must be an integer.")
                return

        try:
            workers = int(workers_var.get())
        except ValueError:
            messagebox.showerror("Invalid workers", "Workers must be an integer.")
            return

        last_result = None
        status_var.set("Running…")
        _set_running(True)

        opts = DesktopRunOptions(
            config_path=cfg_path,
            out_dir=out_path,
            overwrite=bool(overwrite_var.get()),
            workers=workers,
            seed=seed,
            make_plots=bool(plots_var.get()),
            build_html=bool(html_var.get()),
        )

        def _worker() -> None:
            def _progress(ev: ProgressEvent) -> None:
                q.put(("progress", ev))

            try:
                res = run_desktop_job(opts, progress=_progress)
                q.put(("ok", res))
            except Exception as exc:
                q.put(("err", str(exc)))

        threading.Thread(target=_worker, daemon=True).start()

    def poll_queue() -> None:
        nonlocal last_result
        nonlocal last_progress_total
        handled_any = False
        while True:
            try:
                kind, payload = q.get_nowait()
            except queue.Empty:
                break

            handled_any = True
            if kind == "progress":
                assert isinstance(payload, ProgressEvent)
                if payload.kind == "simulation_start" and payload.total is not None:
                    last_progress_total = int(payload.total)
                    bar["maximum"] = max(1, int(payload.total))
                    bar["value"] = 0
                    status_var.set("Running…")
                elif payload.kind == "simulation_replicate_done":
                    if payload.total is not None:
                        last_progress_total = int(payload.total)
                        bar["maximum"] = max(1, int(payload.total))
                    if payload.current is not None:
                        bar["value"] = int(payload.current)
                    if payload.current is not None and (last_progress_total or 0) > 0:
                        total = int(last_progress_total or 0)
                        cur = int(payload.current)
                        status_var.set(f"Running… ({cur}/{total} replicates)")
                elif payload.kind == "simulation_done":
                    if last_progress_total is not None:
                        bar["value"] = int(last_progress_total)
                continue

            if kind == "ok":
                assert isinstance(payload, DesktopRunResult)
                last_result = payload
                status_var.set(f"Done. Wrote: {payload.run_dir}")
                _set_running(False)
                messagebox.showinfo("py-pva", f"Run complete.\n\nOutput:\n{payload.run_dir}")
            else:
                status_var.set("Error.")
                _set_running(False)
                messagebox.showerror("py-pva", str(payload))

        root.after(100 if handled_any else 200, poll_queue)

    def open_clicked() -> None:
        if last_result is None:
            return
        open_in_file_manager(last_result.run_dir)

    def open_html_clicked() -> None:
        if last_result is None or last_result.html_dir is None:
            return
        open_html_report(last_result.html_dir)

    frm = ttk.Frame(root, padding=10)
    frm.pack(fill=tk.BOTH, expand=True)

    row = 0
    ttk.Label(frm, text="Config").grid(row=row, column=0, sticky="w")
    ttk.Entry(frm, textvariable=config_var, width=70).grid(row=row, column=1, sticky="ew")
    ttk.Button(frm, text="Browse…", command=browse_config).grid(row=row, column=2, padx=6)

    row += 1
    ttk.Label(frm, text="Output dir").grid(row=row, column=0, sticky="w")
    ttk.Entry(frm, textvariable=out_var, width=70).grid(row=row, column=1, sticky="ew")
    ttk.Button(frm, text="Browse…", command=browse_out).grid(row=row, column=2, padx=6)

    row += 1
    ttk.Label(frm, text="Seed (optional)").grid(row=row, column=0, sticky="w")
    ttk.Entry(frm, textvariable=seed_var, width=20).grid(row=row, column=1, sticky="w")

    row += 1
    ttk.Label(frm, text="Workers").grid(row=row, column=0, sticky="w")
    ttk.Entry(frm, textvariable=workers_var, width=20).grid(row=row, column=1, sticky="w")

    row += 1
    ttk.Checkbutton(frm, text="Overwrite output dir", variable=overwrite_var).grid(
        row=row, column=1, sticky="w"
    )

    row += 1
    ttk.Checkbutton(frm, text="Make plots", variable=plots_var).grid(row=row, column=1, sticky="w")

    row += 1
    ttk.Checkbutton(frm, text="Build HTML report", variable=html_var).grid(
        row=row, column=1, sticky="w"
    )

    row += 1
    bar = ttk.Progressbar(frm, mode="determinate")
    bar.grid(row=row, column=0, columnspan=3, sticky="ew", pady=(8, 4))

    row += 1
    ttk.Label(frm, textvariable=status_var).grid(row=row, column=0, columnspan=3, sticky="w")

    row += 1
    btns = ttk.Frame(frm)
    btns.grid(row=row, column=0, columnspan=3, sticky="w", pady=(10, 0))
    run_btn = ttk.Button(btns, text="Run", command=run_clicked)
    run_btn.pack(side=tk.LEFT, padx=(0, 8))
    open_btn = ttk.Button(btns, text="Open folder", command=open_clicked, state=tk.DISABLED)
    open_btn.pack(side=tk.LEFT, padx=(0, 8))
    open_html_btn = ttk.Button(
        btns, text="Open HTML report", command=open_html_clicked, state=tk.DISABLED
    )
    open_html_btn.pack(side=tk.LEFT)

    frm.columnconfigure(1, weight=1)

    root.after(100, poll_queue)
    root.mainloop()

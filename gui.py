# SPDX-License-Identifier: GPL-3.0-only
"""Interfaz local de preparación. La sesión controla la validación y el registro."""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

from package import Blocked

ROW = 2
GAP = 8
SECTION = 10
MARGIN = 12
TITLE = "NBT Safe Installer · Laboratorio público"
JSON_FILES = (("Archivos JSON", "*.json"),)


def build(root: tk.Tk, session) -> dict[str, ttk.Button]:
    """Monta la ventana en la raíz recibida, sin iniciar el bucle de eventos."""
    root.title(TITLE)
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    page = ttk.Frame(root, padding=MARGIN)
    page.grid(sticky="nsew")
    page.columnconfigure(0, weight=1)
    page.rowconfigure(4, weight=1)

    header = ttk.Frame(page)
    header.grid(row=0, sticky="ew", pady=(0, SECTION))
    header.columnconfigure(0, weight=1)
    ttk.Label(header, text=TITLE, font="TkHeadingFont").grid(
        row=0, column=0, sticky="w"
    )
    ttk.Label(header, text="OFFLINE  ·  NO-GO", font="TkHeadingFont").grid(
        row=0, column=1, sticky="e"
    )
    ttk.Label(
        header,
        text="Perfil de prueba · HU_NBT · iDrive 4 · PDC delantero y trasero sin cámara",
    ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(ROW, 0))

    preparation = ttk.Frame(page)
    preparation.grid(row=1, sticky="ew")
    preparation.columnconfigure(1, weight=1, minsize=256)
    ttk.Label(preparation, text="Preparación local", font="TkHeadingFont").grid(
        row=0, column=0, columnspan=2, sticky="w", pady=(0, ROW)
    )
    checks = []
    for row, name in enumerate(session.status(), start=1):
        label = ttk.Label(preparation, text=name)
        label.grid(row=row, column=0, sticky="w", padx=(0, MARGIN), pady=ROW)
        value = ttk.Label(preparation)
        value.grid(row=row, column=1, sticky="w", pady=ROW)
        checks.append((label, value))

    def refresh():
        for (label, value), (name, state) in zip(
            checks, session.status().items(), strict=True
        ):
            label.configure(text=name)
            value.configure(text=state)
        output.configure(state="normal")
        try:
            output.delete("1.0", "end")
            output.insert(
                "end", "\n".join(session.events) or "Sesión iniciada. Sin actividad."
            )
            output.see("end")
        finally:
            output.configure(state="disabled")

    def run(action, parent=root):
        for button in buttons.values():
            button.state(["disabled"])
        parent.configure(cursor="watch")
        parent.update_idletasks()
        try:
            action()
        except Blocked as error:
            messagebox.showerror("Revisa los datos", str(error), parent=parent)
        except (OSError, ValueError, tk.TclError, RuntimeError):
            messagebox.showerror(
                "Acción interrumpida",
                "No se pudo completar la operación local.",
                parent=parent,
            )
        else:
            return True
        finally:
            parent.configure(cursor="")
            for key, button in buttons.items():
                if key not in ("install", "rollback") and not (
                    key == "export" and session.strict
                ):
                    button.state(["!disabled"])
            refresh()
        return False

    def read_json(title, action):
        selected = filedialog.askopenfilename(
            parent=root, title=title, filetypes=JSON_FILES
        )
        if selected:
            action(Path(selected))

    def export():
        selected = filedialog.asksaveasfilename(
            parent=root,
            title="Guardar informe en un archivo nuevo",
            defaultextension=".json",
            filetypes=JSON_FILES,
            initialfile="informe-nbt.json",
        )
        if selected:
            session.export(Path(selected))

    buttons = {}
    files = ttk.Frame(preparation)
    files.grid(row=0, column=2, rowspan=len(checks) + 1, sticky="new", padx=(MARGIN, 0))
    files.columnconfigure(1, weight=1)
    buttons["verify"] = ttk.Button(
        files, text="Verificar ZIP local…", command=lambda: run(verify)
    )
    buttons["verify"].grid(row=0, column=0, columnspan=2, sticky="ew", pady=ROW)
    buttons["diagnose"] = ttk.Button(
        files,
        text="Revisar escenario JSON…",
        command=lambda: run(
            lambda: read_json("Selecciona un escenario JSON", session.diagnose)
        ),
    )
    buttons["diagnose"].grid(row=1, column=0, columnspan=2, sticky="ew", pady=ROW)
    buttons["demo"] = ttk.Button(
        files, text="Probar ejemplo sintético", command=lambda: run(session.demo)
    )
    buttons["demo"].grid(row=2, column=0, columnspan=2, sticky="ew", pady=ROW)

    def verify():
        selected = filedialog.askopenfilename(
            parent=root,
            title="Selecciona un ZIP de referencia",
            filetypes=(("ZIP", "*.zip"),),
        )
        if selected:
            session.verify(Path(selected))

    actions = ttk.Frame(page)
    actions.grid(row=2, sticky="ew", pady=SECTION)
    actions.columnconfigure((1, 2), weight=1, uniform="actions")
    ttk.Label(actions, text="Simulación en memoria", font="TkHeadingFont").grid(
        row=0, column=0, sticky="w", padx=(0, GAP)
    )
    ttk.Label(actions, text="Acciones físicas · NO-GO").grid(
        row=1, column=0, sticky="w", padx=(0, GAP)
    )
    buttons["simulate"] = ttk.Button(
        actions, text="Simular 78 cortes", command=lambda: run(session.simulate)
    )
    buttons["uninstall"] = ttk.Button(
        actions, text="Simular desinstalación", command=lambda: run(session.uninstall)
    )
    buttons["install"] = ttk.Button(
        actions, text="Instalar · INSTALL", state="disabled"
    )
    buttons["rollback"] = ttk.Button(
        actions, text="Revertir · ROLLBACK", state="disabled"
    )
    for index, key in enumerate(("simulate", "uninstall", "install", "rollback")):
        buttons[key].grid(
            row=index // 2, column=1 + index % 2, sticky="ew", padx=(GAP, 0), pady=ROW
        )

    toolbar = ttk.Frame(page)
    toolbar.grid(row=3, sticky="ew", pady=(0, ROW))
    toolbar.columnconfigure(0, weight=1)
    ttk.Label(toolbar, text="Registro de la sesión", font="TkHeadingFont").grid(
        row=0, column=0, sticky="w"
    )
    buttons["credits"] = ttk.Button(
        toolbar,
        text="Créditos",
        command=lambda: run(
            lambda: messagebox.showinfo("Créditos", session.credits(), parent=root)
        ),
    )
    buttons["credits"].grid(row=0, column=1, padx=(0, GAP))
    buttons["export"] = ttk.Button(
        toolbar, text="Exportar informe JSON…", command=lambda: run(export)
    )
    buttons["export"].grid(row=0, column=2)
    if session.strict:
        buttons["export"].configure(
            text="Exportación bloqueada · dry-run", state="disabled"
        )
    output = scrolledtext.ScrolledText(
        page,
        state="disabled",
        height=8,
        width=80,
        wrap="word",
        font="TkFixedFont",
        padx=GAP,
        pady=GAP,
        takefocus=True,
    )
    output.grid(row=4, sticky="nsew")
    refresh()
    root.update_idletasks()
    root.minsize(
        page.winfo_reqwidth(), page.winfo_reqheight() - output.winfo_reqheight() // 2
    )
    buttons["verify"].focus_set()
    return buttons

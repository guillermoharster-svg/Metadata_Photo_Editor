#!/usr/bin/env python3
"""
MetaPhoto Editor - Editor de Metadatos para Imágenes
Soporta: TIFF, JPG, JPEG, PNG
Autor: MetaPhoto Editor
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys
import subprocess

# ─── Auto-install dependencies ───────────────────────────────────────────────
def install_deps():
    pkgs = ["Pillow", "piexif"]
    for pkg in pkgs:
        try:
            __import__(pkg.lower().replace("pillow", "PIL"))
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", pkg, "-q"])

install_deps()

from PIL import Image, ExifTags
import piexif
import piexif.helper
import struct
import datetime

# ─── Color palette ───────────────────────────────────────────────────────────
BG        = "#0f1117"
SURFACE   = "#1a1d27"
SURFACE2  = "#22263a"
ACCENT    = "#7c6af7"
ACCENT2   = "#a78bfa"
SUCCESS   = "#22c55e"
WARNING   = "#f59e0b"
TEXT      = "#e2e8f0"
TEXT_DIM  = "#64748b"
BORDER    = "#2d3148"

# ─── Helpers ─────────────────────────────────────────────────────────────────

def _rational(value):
    """Convierte float a racional piexif (numerador, denominador)."""
    value = float(value)
    if value == 0:
        return (0, 1)
    neg = value < 0
    value = abs(value)
    d = 1000000
    n = int(round(value * d))
    from math import gcd
    g = gcd(n, d)
    return ((-n // g if neg else n // g), d // g)

def _dms_rational(deg):
    """Grados decimales → (grados, minutos, segundos) como racionales."""
    deg = abs(float(deg))
    d = int(deg)
    m = int((deg - d) * 60)
    s = (deg - d - m / 60) * 3600
    return [(d, 1), (m, 1), (int(round(s * 100)), 100)]

def read_exif(path):
    """Lee todos los metadatos EXIF de una imagen."""
    data = {}
    ext = os.path.splitext(path)[1].lower()
    try:
        img = Image.open(path)
        info = img.info

        # PNG: tEXt chunks
        if ext == ".png":
            for k, v in info.items():
                if isinstance(v, str):
                    data[k] = v
            return data

        # TIFF / JPEG: EXIF via piexif
        raw = None
        if ext in (".jpg", ".jpeg"):
            raw = info.get("exif")
        elif ext in (".tif", ".tiff"):
            raw = info.get("exif")

        if raw:
            exif_dict = piexif.load(raw)
            tag_map = {v: k for k, v in ExifTags.TAGS.items()}

            def decode(val):
                if isinstance(val, bytes):
                    try: return val.decode("utf-8").strip("\x00")
                    except: return val.hex()
                return val

            for ifd in ("0th", "Exif", "GPS", "1st"):
                for tag, val in exif_dict.get(ifd, {}).items():
                    name = ExifTags.TAGS.get(tag, str(tag))
                    data[f"{ifd}:{name}"] = decode(val)
    except Exception as e:
        data["_error"] = str(e)
    return data


def write_metadata(path, fields, out_path=None):
    """
    Escribe metadatos en la imagen.
    fields: dict con claves: make, model, artist, copyright,
            description, gps_lat, gps_lon, gps_alt, datetime_orig,
            software, user_comment, custom (dict libre para PNG)
    """
    if out_path is None:
        out_path = path

    ext = os.path.splitext(path)[1].lower()
    img = Image.open(path)

    if ext == ".png":
        meta = img.info.copy()
        if fields.get("artist"):      meta["Artist"]      = fields["artist"]
        if fields.get("copyright"):   meta["Copyright"]   = fields["copyright"]
        if fields.get("description"): meta["Description"] = fields["description"]
        if fields.get("make"):        meta["Camera-Make"] = fields["make"]
        if fields.get("model"):       meta["Camera-Model"]= fields["model"]
        if fields.get("software"):    meta["Software"]    = fields["software"]
        if fields.get("gps_lat"):     meta["GPS-Latitude"]= str(fields["gps_lat"])
        if fields.get("gps_lon"):     meta["GPS-Longitude"]=str(fields["gps_lon"])
        meta_img = Image.new(img.mode, img.size)
        meta_img.putdata(list(img.getdata()))
        from PIL.PngImagePlugin import PngInfo
        pnginfo = PngInfo()
        for k, v in meta.items():
            if isinstance(k, str) and isinstance(v, str):
                pnginfo.add_text(k, v)
        meta_img.save(out_path, pnginfo=pnginfo)
        return

    # JPEG / TIFF
    try:
        raw = img.info.get("exif", b"")
        exif_dict = piexif.load(raw) if raw else {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "1st": {}}

    def _b(s): return s.encode("utf-8") if isinstance(s, str) else s

    ifd0 = exif_dict.setdefault("0th", {})
    exif = exif_dict.setdefault("Exif", {})
    gps  = exif_dict.setdefault("GPS", {})

    if fields.get("make"):
        ifd0[piexif.ImageIFD.Make] = _b(fields["make"])
    if fields.get("model"):
        ifd0[piexif.ImageIFD.Model] = _b(fields["model"])
    if fields.get("artist"):
        ifd0[piexif.ImageIFD.Artist] = _b(fields["artist"])
    if fields.get("copyright"):
        ifd0[piexif.ImageIFD.Copyright] = _b(fields["copyright"])
    if fields.get("description"):
        ifd0[piexif.ImageIFD.ImageDescription] = _b(fields["description"])
    if fields.get("software"):
        ifd0[piexif.ImageIFD.Software] = _b(fields["software"])
    if fields.get("datetime_orig"):
        exif[piexif.ExifIFD.DateTimeOriginal] = _b(fields["datetime_orig"])
    if fields.get("user_comment"):
        exif[piexif.ExifIFD.UserComment] = piexif.helper.UserComment.dump(
            fields["user_comment"], encoding="unicode")

    # GPS
    try:
        lat = float(fields.get("gps_lat", 0) or 0)
        lon = float(fields.get("gps_lon", 0) or 0)
        if lat != 0 or lon != 0:
            gps[piexif.GPSIFD.GPSLatitudeRef]  = b"N" if lat >= 0 else b"S"
            gps[piexif.GPSIFD.GPSLatitude]     = _dms_rational(lat)
            gps[piexif.GPSIFD.GPSLongitudeRef] = b"E" if lon >= 0 else b"W"
            gps[piexif.GPSIFD.GPSLongitude]    = _dms_rational(lon)
        if fields.get("gps_alt"):
            alt = float(fields["gps_alt"])
            gps[piexif.GPSIFD.GPSAltitudeRef] = b"\x00"
            gps[piexif.GPSIFD.GPSAltitude]    = _rational(abs(alt))
    except Exception:
        pass

    exif_bytes = piexif.dump(exif_dict)

    if ext in (".jpg", ".jpeg"):
        img.save(out_path, "jpeg", exif=exif_bytes, quality=95)
    elif ext in (".tif", ".tiff"):
        img.save(out_path, "tiff", exif=exif_bytes)


# ─── Tooltip helper ──────────────────────────────────────────────────────────
class Tooltip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.hide)
        self.tw = None

    def show(self, _=None):
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + 30
        self.tw = tk.Toplevel(self.widget)
        self.tw.wm_overrideredirect(True)
        self.tw.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(self.tw, text=self.text, background="#1e2030",
                       foreground=TEXT_DIM, relief="flat", padx=8, pady=4,
                       font=("Consolas", 9))
        lbl.pack()

    def hide(self, _=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None


# ─── Main Application ─────────────────────────────────────────────────────────
class MetaPhotoEditor(tk.Tk):
    SUPPORTED = [("Imágenes", "*.jpg *.jpeg *.tif *.tiff *.png"),
                 ("JPEG", "*.jpg *.jpeg"),
                 ("TIFF", "*.tif *.tiff"),
                 ("PNG",  "*.png"),
                 ("Todos","*.*")]

    def __init__(self):
        super().__init__()
        self.title("MetaPhoto Editor — Metadatos de Imágenes")
        self.configure(bg=BG)
        self.resizable(True, True)
        self.geometry("980x760")
        self.minsize(820, 640)

        self.files = []          # lista de rutas
        self.current_idx = None  # índice activo

        self._build_ui()
        self._apply_style()

    # ── Styles ────────────────────────────────────────────────────────────────
    def _apply_style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=SURFACE)
        style.configure("TLabel", background=BG, foreground=TEXT,
                         font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=SURFACE, foreground=TEXT,
                         font=("Segoe UI", 10))
        style.configure("Title.TLabel", background=BG, foreground=ACCENT2,
                         font=("Segoe UI", 13, "bold"))
        style.configure("Dim.TLabel", background=SURFACE, foreground=TEXT_DIM,
                         font=("Segoe UI", 9))
        style.configure("TEntry", fieldbackground=SURFACE2, foreground=TEXT,
                         insertcolor=TEXT, bordercolor=BORDER,
                         font=("Segoe UI", 10))
        style.map("TEntry", fieldbackground=[("focus", "#2a2f4a")])
        style.configure("TScrollbar", background=SURFACE2, troughcolor=BG,
                         bordercolor=BG, arrowcolor=TEXT_DIM)
        style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE,
                         foreground=TEXT, rowheight=24,
                         font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=SURFACE2,
                         foreground=ACCENT2, font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)],
                  foreground=[("selected", "#fff")])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=SURFACE2, foreground=TEXT_DIM,
                         padding=[14, 6], font=("Segoe UI", 10))
        style.map("TNotebook.Tab",
                  background=[("selected", SURFACE)],
                  foreground=[("selected", ACCENT2)])

    # ── UI Build ──────────────────────────────────────────────────────────────
    def _build_ui(self):
        # Header
        hdr = tk.Frame(self, bg=SURFACE, height=58)
        hdr.pack(fill="x", side="top")
        hdr.pack_propagate(False)
        tk.Label(hdr, text="⬡  MetaPhoto Editor", bg=SURFACE,
                 fg=ACCENT2, font=("Segoe UI", 16, "bold")).pack(side="left", padx=20, pady=12)
        tk.Label(hdr, text="Editor profesional de metadatos EXIF / IPTC / XMP",
                 bg=SURFACE, fg=TEXT_DIM, font=("Segoe UI", 9)).pack(side="left", padx=4)

        # Toolbar
        tb = tk.Frame(self, bg=BG, pady=10)
        tb.pack(fill="x", padx=16)
        for text, cmd, tip in [
            ("＋ Agregar archivos", self.add_files, "Abre imágenes JPG/JPEG/TIFF/PNG"),
            ("＋ Agregar carpeta",  self.add_folder, "Agrega todas las imágenes de una carpeta"),
            ("✕ Quitar selección",  self.remove_file, "Elimina el archivo de la lista"),
            ("⭮ Limpiar lista",    self.clear_files, "Vacía la lista de archivos"),
        ]:
            b = tk.Button(tb, text=text, command=cmd, bg=SURFACE2, fg=TEXT,
                          activebackground=ACCENT, activeforeground="#fff",
                          relief="flat", bd=0, padx=12, pady=6,
                          font=("Segoe UI", 9), cursor="hand2")
            b.pack(side="left", padx=4)
            Tooltip(b, tip)

        # Main pane
        main = tk.PanedWindow(self, orient="horizontal", bg=BG,
                               sashwidth=6, sashrelief="flat",
                               sashpad=2)
        main.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        # ── Left: file list ──────────────────────────────────────────────────
        left = ttk.Frame(main, style="Card.TFrame")
        main.add(left, minsize=220, width=260)

        tk.Label(left, text="ARCHIVOS", bg=SURFACE, fg=TEXT_DIM,
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=10, pady=(10, 2))

        self.file_lb = tk.Listbox(left, bg=SURFACE, fg=TEXT, selectbackground=ACCENT,
                                   selectforeground="#fff", relief="flat", bd=0,
                                   font=("Segoe UI", 9), activestyle="none",
                                   highlightthickness=0)
        sb = ttk.Scrollbar(left, command=self.file_lb.yview)
        self.file_lb.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.file_lb.pack(fill="both", expand=True, padx=(6, 0), pady=(0, 8))
        self.file_lb.bind("<<ListboxSelect>>", self._on_file_select)

        # ── Right: tabs ──────────────────────────────────────────────────────
        right = ttk.Frame(main)
        main.add(right, minsize=500)

        nb = ttk.Notebook(right)
        nb.pack(fill="both", expand=True)

        # Tab 1 – Editar metadatos
        edit_tab = ttk.Frame(nb)
        nb.add(edit_tab, text="  ✏  Editar Metadatos  ")
        self._build_edit_tab(edit_tab)

        # Tab 2 – Ver metadatos actuales
        view_tab = ttk.Frame(nb)
        nb.add(view_tab, text="  🔍  Ver Metadatos  ")
        self._build_view_tab(view_tab)

        # Tab 3 – Copyright & Protección
        copy_tab = ttk.Frame(nb)
        nb.add(copy_tab, text="  ©  Copyright  ")
        self._build_copyright_tab(copy_tab)

        # Status bar
        self.status_var = tk.StringVar(value="Listo. Agrega imágenes para comenzar.")
        sb2 = tk.Label(self, textvariable=self.status_var, bg=SURFACE, fg=TEXT_DIM,
                        font=("Segoe UI", 9), anchor="w", padx=14, pady=5)
        sb2.pack(fill="x", side="bottom")

    # ── Edit Tab ──────────────────────────────────────────────────────────────
    def _build_edit_tab(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        vsb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=frame, anchor="nw")

        def on_configure(e):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(win, width=canvas.winfo_width())
        frame.bind("<Configure>", on_configure)
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(-1*(e.delta//120),"units"))

        self.fields = {}

        def section(title):
            f = tk.Frame(frame, bg=SURFACE, pady=12)
            f.pack(fill="x", padx=14, pady=(8, 0))
            tk.Label(f, text=title, bg=SURFACE, fg=ACCENT2,
                     font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(0, 8))
            return f

        def row(parent, label, key, placeholder="", width=40):
            r = tk.Frame(parent, bg=SURFACE)
            r.pack(fill="x", padx=12, pady=3)
            tk.Label(r, text=label, bg=SURFACE, fg=TEXT_DIM,
                     font=("Segoe UI", 9), width=20, anchor="w").pack(side="left")
            var = tk.StringVar()
            e = ttk.Entry(r, textvariable=var, width=width)
            e.pack(side="left", fill="x", expand=True)
            if placeholder:
                e.insert(0, placeholder)
                e.config(foreground=TEXT_DIM)
                def on_focus_in(ev, entry=e, ph=placeholder):
                    if entry.get() == ph:
                        entry.delete(0, "end")
                        entry.config(foreground=TEXT)
                def on_focus_out(ev, entry=e, ph=placeholder, v=var):
                    if not entry.get():
                        entry.insert(0, ph)
                        entry.config(foreground=TEXT_DIM)
                e.bind("<FocusIn>", on_focus_in)
                e.bind("<FocusOut>", on_focus_out)
            self.fields[key] = var
            return r

        # Sección Cámara
        cam = section("📷  Información de Cámara")
        row(cam, "Marca (Make)",   "make",  "Ej: Canon, Nikon, Sony")
        row(cam, "Modelo",         "model", "Ej: EOS 90D")
        row(cam, "Software",       "software", "Ej: Adobe Lightroom")
        row(cam, "Fecha/Hora orig","datetime_orig", "YYYY:MM:DD HH:MM:SS")

        # Sección Autor
        aut = section("👤  Autoría")
        row(aut, "Fotógrafo/Artista", "artist",      "Tu nombre completo")
        row(aut, "Descripción",       "description", "Descripción de la imagen")
        row(aut, "Comentario",        "user_comment","Comentario interno")

        # Sección GPS
        gps = section("📍  Ubicación GPS")
        row(gps, "Latitud (decimal)",  "gps_lat", "Ej: -12.046374 (Lima)")
        row(gps, "Longitud (decimal)", "gps_lon", "Ej: -77.042793 (Lima)")
        row(gps, "Altitud (metros)",   "gps_alt", "Ej: 154")

        # Sección Copyright (referencia rápida)
        cop = section("©  Copyright")
        row(cop, "Copyright",  "copyright", "© 2025 Tu Nombre. Todos los derechos reservados.")

        # Botones
        btn_frame = tk.Frame(frame, bg=BG)
        btn_frame.pack(fill="x", padx=14, pady=16)

        for text, cmd, bg, tip in [
            ("💾  Guardar (sobreescribir)", self.save_current,  ACCENT,   "Guarda metadatos en el mismo archivo"),
            ("📤  Guardar como...",          self.save_as,       "#2d6a4f","Guarda en un nuevo archivo"),
            ("🔄  Aplicar a todos",          self.apply_to_all,  "#374151","Aplica estos metadatos a todos los archivos de la lista"),
        ]:
            b = tk.Button(btn_frame, text=text, command=cmd, bg=bg, fg="#fff",
                          activebackground=ACCENT2, activeforeground="#fff",
                          relief="flat", bd=0, padx=16, pady=8,
                          font=("Segoe UI", 10, "bold"), cursor="hand2")
            b.pack(side="left", padx=6)
            Tooltip(b, tip)

        # Botón limpiar campos
        b_clr = tk.Button(btn_frame, text="✕ Limpiar campos", command=self._clear_fields,
                          bg=SURFACE2, fg=TEXT_DIM, relief="flat", bd=0,
                          padx=12, pady=8, font=("Segoe UI", 9), cursor="hand2")
        b_clr.pack(side="right", padx=6)

    # ── View Tab ──────────────────────────────────────────────────────────────
    def _build_view_tab(self, parent):
        tk.Label(parent, text="Metadatos actuales del archivo seleccionado",
                 bg=BG, fg=TEXT_DIM, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(10, 4))

        cols = ("Campo", "Valor")
        tree_frame = tk.Frame(parent, bg=BG)
        tree_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.meta_tree = ttk.Treeview(tree_frame, columns=cols, show="headings",
                                       selectmode="browse")
        for c, w in zip(cols, [220, 520]):
            self.meta_tree.heading(c, text=c)
            self.meta_tree.column(c, width=w, minwidth=80)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.meta_tree.yview)
        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.meta_tree.xview)
        self.meta_tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.meta_tree.pack(fill="both", expand=True)

        tk.Button(parent, text="⭮ Recargar", command=self._refresh_view,
                  bg=SURFACE2, fg=TEXT, relief="flat", bd=0,
                  padx=12, pady=6, font=("Segoe UI", 9), cursor="hand2").pack(pady=(0, 8))

    # ── Copyright Tab ────────────────────────────────────────────────────────
    def _build_copyright_tab(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        vsb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        frame = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=frame, anchor="nw")
        frame.bind("<Configure>", lambda e: canvas.configure(
            scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))

        # Info panel
        info = tk.Frame(frame, bg=SURFACE, pady=14)
        info.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(info, text="©  Protección de Copyright para Imágenes",
                 bg=SURFACE, fg=ACCENT2, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=14)
        tk.Label(info,
                 text="Inserta metadatos de copyright directamente en los archivos. "
                      "Esto no cifra la imagen, pero registra tu autoría en los metadatos EXIF/PNG.",
                 bg=SURFACE, fg=TEXT_DIM, font=("Segoe UI", 9),
                 wraplength=680, justify="left").pack(anchor="w", padx=14, pady=(6, 0))

        # Fields
        sec = tk.Frame(frame, bg=SURFACE, pady=12)
        sec.pack(fill="x", padx=14, pady=(4, 0))

        self.cp_fields = {}

        def cp_row(label, key, placeholder="", is_text=False):
            r = tk.Frame(sec, bg=SURFACE)
            r.pack(fill="x", padx=12, pady=4)
            tk.Label(r, text=label, bg=SURFACE, fg=TEXT_DIM,
                     font=("Segoe UI", 9), width=24, anchor="w").pack(side="left")
            var = tk.StringVar()
            if is_text:
                t = tk.Text(r, height=3, bg=SURFACE2, fg=TEXT, insertbackground=TEXT,
                            font=("Segoe UI", 9), relief="flat", bd=4, wrap="word")
                t.pack(side="left", fill="x", expand=True)
                if placeholder: t.insert("1.0", placeholder)
                self.cp_fields[key] = t
            else:
                e = ttk.Entry(r, textvariable=var, width=50)
                e.pack(side="left", fill="x", expand=True)
                if placeholder:
                    e.insert(0, placeholder)
                    e.config(foreground=TEXT_DIM)
                    def fi(ev, en=e, ph=placeholder):
                        if en.get() == ph: en.delete(0, "end"); en.config(foreground=TEXT)
                    def fo(ev, en=e, ph=placeholder):
                        if not en.get(): en.insert(0, ph); en.config(foreground=TEXT_DIM)
                    e.bind("<FocusIn>", fi); e.bind("<FocusOut>", fo)
                self.cp_fields[key] = var

        yr = datetime.date.today().year
        cp_row("Titular de copyright", "cp_holder", f"© {yr} Tu Nombre")
        cp_row("Año",                  "cp_year",   str(yr))
        cp_row("Tipo de licencia",     "cp_license","Todos los derechos reservados")
        cp_row("Contacto / URL",       "cp_url",    "https://tusitio.com")
        cp_row("Derechos de uso",      "cp_rights", is_text=True)

        # Presets
        preset_frame = tk.Frame(frame, bg=SURFACE, pady=10)
        preset_frame.pack(fill="x", padx=14, pady=(0, 4))
        tk.Label(preset_frame, text="Presets de licencia:", bg=SURFACE,
                 fg=TEXT_DIM, font=("Segoe UI", 9)).pack(side="left", padx=12)

        presets = {
            "© Todos los derechos": "Todos los derechos reservados. Queda prohibida la reproducción total o parcial sin autorización expresa del autor.",
            "CC BY 4.0":            "Este trabajo está bajo Licencia Creative Commons Atribución 4.0 Internacional (CC BY 4.0).",
            "CC BY-NC 4.0":         "Uso no comercial permitido con atribución. Creative Commons BY-NC 4.0.",
            "Uso editorial":        "Solo uso editorial. No se permite uso comercial ni modificación de la imagen.",
        }
        for name, text in presets.items():
            b = tk.Button(preset_frame, text=name, bg=SURFACE2, fg=TEXT,
                          relief="flat", bd=0, padx=8, pady=4,
                          font=("Segoe UI", 8), cursor="hand2",
                          command=lambda t=text: self._set_rights_text(t))
            b.pack(side="left", padx=3)

        # Buttons
        btn_f = tk.Frame(frame, bg=BG)
        btn_f.pack(fill="x", padx=14, pady=16)
        for text, cmd, bg in [
            ("💾  Aplicar copyright a esta imagen", self.apply_copyright_current, ACCENT),
            ("🔄  Aplicar a TODOS los archivos",     self.apply_copyright_all,     "#374151"),
        ]:
            tk.Button(btn_f, text=text, command=cmd, bg=bg, fg="#fff",
                      activebackground=ACCENT2, activeforeground="#fff",
                      relief="flat", bd=0, padx=16, pady=8,
                      font=("Segoe UI", 10, "bold"), cursor="hand2").pack(side="left", padx=6)

        # Watermark note
        note = tk.Frame(frame, bg="#1a2a1a", pady=10)
        note.pack(fill="x", padx=14, pady=(4, 14))
        tk.Label(note,
                 text="💡  Tip: Los metadatos EXIF son la forma estándar de protección de autoría en fotografía profesional.\n"
                      "   Para protección adicional considera marca de agua visible o servicios de registro como ImageRights.",
                 bg="#1a2a1a", fg=SUCCESS, font=("Segoe UI", 9),
                 justify="left").pack(anchor="w", padx=14)

    # ── Internal helpers ──────────────────────────────────────────────────────
    def _set_rights_text(self, text):
        t = self.cp_fields.get("cp_rights")
        if isinstance(t, tk.Text):
            t.delete("1.0", "end")
            t.insert("1.0", text)

    def _get_cp_str(self, key):
        v = self.cp_fields.get(key)
        if isinstance(v, tk.Text):
            return v.get("1.0", "end").strip()
        return v.get().strip() if v else ""

    def _get_field(self, key, placeholder=None):
        v = self.fields.get(key)
        val = v.get().strip() if v else ""
        if placeholder and val == placeholder:
            return ""
        return val

    def _build_fields_dict(self):
        return {k: self.fields[k].get().strip() for k in self.fields}

    def _build_copyright_dict(self):
        holder  = self._get_cp_str("cp_holder")
        year    = self._get_cp_str("cp_year")
        license_= self._get_cp_str("cp_license")
        url     = self._get_cp_str("cp_url")
        rights  = self._get_cp_str("cp_rights")
        cp_str  = f"{holder} — {license_}"
        if url:
            cp_str += f" | {url}"
        return {"copyright": cp_str, "user_comment": rights or license_}

    def _status(self, msg, color=SUCCESS):
        self.status_var.set(msg)
        self.configure(bg=BG)

    def _clear_fields(self):
        for var in self.fields.values():
            var.set("")

    def _refresh_view(self):
        if self.current_idx is None:
            return
        path = self.files[self.current_idx]
        self.meta_tree.delete(*self.meta_tree.get_children())
        data = read_exif(path)
        for k, v in sorted(data.items()):
            self.meta_tree.insert("", "end", values=(k, str(v)[:200]))

    def _on_file_select(self, _=None):
        sel = self.file_lb.curselection()
        if not sel:
            return
        self.current_idx = sel[0]
        path = self.files[self.current_idx]
        self._status(f"Archivo: {os.path.basename(path)}")
        self._refresh_view()

    # ── File management ───────────────────────────────────────────────────────
    def add_files(self):
        paths = filedialog.askopenfilenames(
            title="Seleccionar imágenes",
            filetypes=self.SUPPORTED)
        for p in paths:
            if p not in self.files:
                self.files.append(p)
                self.file_lb.insert("end", os.path.basename(p))
        self._status(f"{len(self.files)} archivo(s) en lista.")

    def add_folder(self):
        folder = filedialog.askdirectory(title="Seleccionar carpeta")
        if not folder:
            return
        exts = {".jpg", ".jpeg", ".tif", ".tiff", ".png"}
        count = 0
        for fname in sorted(os.listdir(folder)):
            if os.path.splitext(fname)[1].lower() in exts:
                p = os.path.join(folder, fname)
                if p not in self.files:
                    self.files.append(p)
                    self.file_lb.insert("end", fname)
                    count += 1
        self._status(f"{count} archivo(s) agregados desde carpeta.")

    def remove_file(self):
        if self.current_idx is None:
            return
        self.file_lb.delete(self.current_idx)
        self.files.pop(self.current_idx)
        self.current_idx = None

    def clear_files(self):
        self.files.clear()
        self.file_lb.delete(0, "end")
        self.meta_tree.delete(*self.meta_tree.get_children())
        self.current_idx = None
        self._status("Lista vacía.")

    # ── Save actions ──────────────────────────────────────────────────────────
    def save_current(self):
        if self.current_idx is None:
            messagebox.showwarning("Sin selección", "Selecciona un archivo primero.")
            return
        path = self.files[self.current_idx]
        try:
            write_metadata(path, self._build_fields_dict())
            self._status(f"✔ Guardado: {os.path.basename(path)}")
            messagebox.showinfo("Éxito", f"Metadatos guardados en:\n{path}")
            self._refresh_view()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def save_as(self):
        if self.current_idx is None:
            messagebox.showwarning("Sin selección", "Selecciona un archivo primero.")
            return
        path = self.files[self.current_idx]
        ext = os.path.splitext(path)[1]
        out = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[("Imagen", f"*{ext}"), ("Todos", "*.*")],
            title="Guardar como")
        if not out:
            return
        try:
            write_metadata(path, self._build_fields_dict(), out_path=out)
            self._status(f"✔ Guardado como: {os.path.basename(out)}")
            messagebox.showinfo("Éxito", f"Archivo guardado en:\n{out}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def apply_to_all(self):
        if not self.files:
            messagebox.showwarning("Lista vacía", "Agrega archivos primero.")
            return
        if not messagebox.askyesno("Confirmar",
            f"¿Aplicar estos metadatos a los {len(self.files)} archivos?\n"
            "Esta acción sobreescribirá los archivos."):
            return
        fields = self._build_fields_dict()
        errors = []
        for path in self.files:
            try:
                write_metadata(path, fields)
            except Exception as e:
                errors.append(f"{os.path.basename(path)}: {e}")
        if errors:
            messagebox.showerror("Errores parciales", "\n".join(errors))
        else:
            self._status(f"✔ Metadatos aplicados a {len(self.files)} archivo(s).")
            messagebox.showinfo("Éxito", f"Metadatos aplicados a {len(self.files)} archivo(s).")
        self._refresh_view()

    def apply_copyright_current(self):
        if self.current_idx is None:
            messagebox.showwarning("Sin selección", "Selecciona un archivo primero.")
            return
        path = self.files[self.current_idx]
        try:
            write_metadata(path, self._build_copyright_dict())
            self._status(f"© Copyright aplicado a: {os.path.basename(path)}")
            messagebox.showinfo("Copyright aplicado",
                f"Metadatos de copyright escritos en:\n{path}")
            self._refresh_view()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def apply_copyright_all(self):
        if not self.files:
            messagebox.showwarning("Lista vacía", "Agrega archivos primero.")
            return
        if not messagebox.askyesno("Confirmar",
            f"¿Aplicar copyright a los {len(self.files)} archivos?"):
            return
        fields = self._build_copyright_dict()
        errors = []
        for path in self.files:
            try:
                write_metadata(path, fields)
            except Exception as e:
                errors.append(f"{os.path.basename(path)}: {e}")
        if errors:
            messagebox.showerror("Errores parciales", "\n".join(errors))
        else:
            self._status(f"© Copyright aplicado a {len(self.files)} archivo(s).")
            messagebox.showinfo("Éxito", f"Copyright aplicado a {len(self.files)} archivo(s).")
        self._refresh_view()


# ─── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = MetaPhotoEditor()
    app.mainloop()

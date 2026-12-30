"""ASG-Sim: editor skematik + simulasi ngspice (AC dan transient)."""
import json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter
from PySide6.QtCore import Qt, QPoint, QRect, QSettings
from PySide6.QtGui import QAction, QActionGroup, QColor, QKeySequence, QPainter, QPen, QPolygon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFormLayout, QMenu, QToolButton, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QPushButton,
    QLineEdit, QMainWindow, QSlider, QMessageBox, QScrollArea, QVBoxLayout, QWidget)

G = 20
DUA = [(-40, 0), (40, 0)]
# jenis: (label tombol, awalan nama, nilai awal, pin, rotasi awal)
JENIS = {
    "R": ("Resistor", "R", "1.6k", DUA, 0),
    "POT": ("Potensio / VR", "VR", "10k", [(-40, 0), (40, 0), (0, -40)], 0),  # 1, 3, wiper
    "C": ("Kapasitor", "C", "100n", DUA, 0),
    "ELCO": ("Elko", "CE", "10u", DUA, 0),
    "L": ("Lilitan", "L", "10m", DUA, 0),
    "D": ("Dioda", "D", "1N4148", DUA, 0),
    "ZENER": ("Dioda Zener", "DZ", "5.1 10", DUA, 0),
    "NPN": ("Transistor NPN", "Q", "BC547", [(-40, 0), (20, -40), (20, 40)], 0),  # B, C, E
    "PNP": ("Transistor PNP", "QP", "BC557", [(-40, 0), (20, 40), (20, -40)], 0),
    "LED": ("LED", "DL", "Merah", DUA, 0),
    "NJF": ("JFET N", "JN", "K30", [(-40, 0), (20, -40), (20, 40)], 0),  # G, D, S
    "PJF": ("JFET P", "JP", "J103", [(-40, 0), (20, 40), (20, -40)], 0),
    "NMOS": ("MOSFET N", "MN", "2N7000", [(-40, 0), (20, -40), (20, 40)], 0),
    "PMOS": ("MOSFET P", "MP", "BS250", [(-40, 0), (20, 40), (20, -40)], 0),
    "VDC": ("V DC", "V", "12", DUA, 1),
    "VAC": ("V AC", "VS", "1 1k", DUA, 1),
    "OP": ("Op-Amp", "U", "12", [(-40, -20), (-40, 20), (40, 0)], 0),  # -, +, out
    "GND": ("Ground", "GND", "", [(0, 0)], 0),
    "PROBE": ("Probe", "P", "", [(0, 0)], 0),
}
BANTUAN = {"ZENER": "Tegangan zener (V) dan resistansi Zzt (ohm), mis: 5.1 10",
           "VDC": "Tegangan DC (volt)", "VAC": "Amplitudo(V) Frekuensi, mis: 1 1k",
           "D": "Tipe: 1N4148 atau 1N4007", "OP": "Batas tegangan output ± (volt)"}
TOMBOL = dict(PILIH="S", KABEL="W", POT="M", TITIK="J", ZENER="Z", NPN="Q", PNP="T", LED="I", NJF="F", PJF="H", NMOS="N", PMOS="K", R="R", C="C", ELCO="E", L="L", D="D",
              VDC="V", VAC="A", OP="O", GND="G", PROBE="P")
# data datasheet: (kunci, keterangan)
DATA_TR = (("hfe", "hFE (penguatan arus)"), ("ft", "fT (MHz)"), ("cob", "Cob (pF)"),
           ("cib", "Cib (pF)"), ("vaf", "Tegangan Early VAF (V)"), ("is", "Arus saturasi IS (A)"))
# nilai pendekatan; cocokkan dengan datasheet pabrikan yang dipakai
PRESET = {  # hFE, fT, Cob, Cib, VAF, IS
    "NPN": {"BC547": ("200", "300", "3.5", "9", "100", "1e-14"),
            "BD139": ("100", "190", "20", "80", "100", "2e-13"),
            "C4793": ("150", "100", "20", "200", "100", "1e-12"),
            "C5200": ("100", "30", "200", "1500", "100", "2e-12")},
    "PNP": {"BC557": ("200", "150", "6", "10", "50", "1e-14"),
            "BD140": ("100", "160", "30", "100", "80", "2e-13"),
            "A1837": ("150", "70", "30", "250", "80", "1e-12"),
            "A1943": ("100", "30", "360", "2000", "80", "2e-12")},
}


DATA_JFET = (("idss", "IDSS (mA)"), ("vp", "|VGS(off)| (V)"), ("ciss", "Ciss (pF)"),
             ("crss", "Crss (pF)"))
DATA_MOS = (("vth", "|VGS(th)| (V)"), ("kp", "K transkonduktansi (A/V²)"), ("ciss", "Ciss (pF)"),
            ("crss", "Crss (pF)"))
FIELD = dict(NPN=DATA_TR, PNP=DATA_TR, NJF=DATA_JFET, PJF=DATA_JFET, NMOS=DATA_MOS, PMOS=DATA_MOS)
PRESET.update({  # nilai pendekatan
    "NJF": {"K30": ("4", "1.5", "8.2", "2.6"), "K170": ("8", "0.5", "30", "6"),
            "J201": ("0.6", "0.8", "4", "1"), "2N5457": ("3", "1.5", "4.5", "1.5")},
    "PJF": {"J103": ("5", "1.5", "18", "3.6"), "J74": ("8", "0.6", "105", "32"),
            "2N5460": ("3", "2", "5", "1.2")},
    "NMOS": {"2N7000": ("2.1", "0.1", "20", "4"), "IRF540N": ("4", "12", "1960", "40"),
             "K1058": ("0.8", "0.3", "600", "10")},
    "PMOS": {"BS250": ("2.5", "0.1", "60", "5"), "IRF9540N": ("3.5", "4", "1300", "240"),
             "J162": ("0.8", "0.3", "900", "40")},
})
# warna LED: (tegangan maju pada 10 mA, warna nyala)
LED = {"Merah": (1.9, "#ff2020"), "Kuning": (2.0, "#ffd000"), "Hijau": (2.1, "#10d030"),
       "Biru": (3.0, "#2060ff"), "Putih": (3.1, "#fff8c0")}


def data_awal(jenis, tipe):
    return dict(zip([d[0] for d in FIELD[jenis]], PRESET[jenis][tipe]))


MODEL = """.model 1N4148 D(IS=2.52n RS=0.568 N=1.752 CJO=4p TT=20n)
.model 1N4007 D(IS=7n RS=0.04 N=1.8 CJO=10p BV=1000)
.subckt OPAMP n p out params: vs=12
Rin p n 1meg
G1 0 x p n 1
R1 x 0 100k
C1 x 0 159n
D1 x hi DCLAMP
D2 lo x DCLAMP
V1 hi 0 {vs-0.7}
V2 lo 0 {0.7-vs}
.model DCLAMP D(N=1)
E1 o 0 x 0 1
Ro o out 75
.ends
"""


def nilai(teks):
    """Koma jadi titik, dan M besar dianggap mega (di SPICE, m = mili)."""
    teks = teks.strip().replace(",", ".")
    return re.sub(r"^([\d.]+)M(?!eg)", r"\1meg", teks)


def angka(teks):
    m = re.match(r"([\d.]+(?:e-?\d+)?)(meg|[fpnumkg])?", nilai(teks).lower())
    if not m:
        raise ValueError(f"Angka tidak dikenali: {teks}")
    skala = dict(f=1e-15, p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, meg=1e6, g=1e9)
    return float(m[1]) * skala.get(m[2], 1)


def pin(k):
    hasil = []
    for x, y in JENIS[k["jenis"]][3]:
        for _ in range(k["rot"]):
            x, y = -y, x
        hasil.append((k["x"] + x, k["y"] + y))
    return hasil


def pada_kabel(p, a, b):
    silang = (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])
    return (silang == 0 and min(a[0], b[0]) <= p[0] <= max(a[0], b[0])
            and min(a[1], b[1]) <= p[1] <= max(a[1], b[1]))


def buat_netlist(komp, kabel):
    induk = {}

    def akar(p):
        while induk.setdefault(p, p) != p:
            p = induk[p]
        return p

    def gabung(a, b):
        induk[akar(a)] = akar(b)

    titik = [p for k in komp for p in pin(k)] + [p for w in kabel for p in w]
    for a, b in kabel:
        for p in [a, b] + titik:
            if pada_kabel(p, a, b):
                gabung(p, a)
    tanah = {akar(pin(k)[0]) for k in komp if k["jenis"] == "GND"}
    if not tanah:
        raise ValueError("Pasang komponen Ground dulu.")
    nama = {r: "0" for r in tanah}

    def node(p):
        return nama.setdefault(akar(p), f"n{len(nama)}")

    baris, probe = [], []
    for k in komp:
        j, n = k["jenis"], k["nama"]
        if j == "GND":
            continue
        s = [node(p) for p in pin(k)]
        v = nilai(k["nilai"])
        if j == "ZENER":
            v = k["nilai"].strip()
        if j == "PROBE":
            probe.append((n, s[0]))
        elif j in ("R", "L"):
            baris.append(f"{n} {s[0]} {s[1]} {v}")
        elif j == "POT":
            x = k["posisi"] / 100
            if k["kurva"] == "A":  # logaritmik: 10% pada posisi tengah
                x = (81 ** x - 1) / 80
            elif k["kurva"] == "C":  # antilog: 90% pada posisi tengah
                x = 1 - (81 ** (1 - x) - 1) / 80
            total = angka(v)
            baris.append(f"R{n}a {s[0]} {s[2]} {max(total * x, 0.1)}")
            baris.append(f"R{n}b {s[2]} {s[1]} {max(total * (1 - x), 0.1)}")
        elif j in ("C", "ELCO"):
            baris.append(f"C{n} {s[0]} {s[1]} {v}")
        elif j == "D":
            baris.append(f"{n} {s[0]} {s[1]} {v.upper()}")
        elif j == "ZENER":
            bagian = v.replace(",", ".").split() if " " in v else [v]
            vz, rz = (bagian + ["10"])[:2]
            baris.append(f"{n} {s[0]} {s[1]} M_{n}")
            baris.append(f".model M_{n} D(IS=1e-14 BV={vz} IBV=5m RS={rz} CJO=100p)")
        elif j in ("NPN", "PNP"):
            sumber = data_awal(j, k["nilai"]) if k["nilai"] in PRESET[j] else k["data"]
            d = {kunci: angka(x) for kunci, x in sumber.items()}
            tf = 1 / (2 * np.pi * d["ft"] * 1e6)
            baris.append(f"{n} {s[1]} {s[0]} {s[2]} M_{n}")
            baris.append(f".model M_{n} {j}(IS={d['is']} BF={d['hfe']} VAF={d['vaf']} "
                         f"CJC={d['cob']}p CJE={d['cib']}p TF={tf})")
        elif j == "LED":  # sumber 0 V untuk mengukur arus
            vf = LED[k["nilai"]][0]
            baris.append(f"Vm{n} {s[0]} led_{n} 0")
            baris.append(f"{n} led_{n} {s[1]} M_{n}")
            baris.append(f"Rb{n} led_{n} {s[1]} 1meg")
            baris.append(f".model M_{n} D(IS={0.01 * np.exp(-(vf - 0.05) / 0.0517)} N=2 RS=5)")
        elif j in FIELD:  # JFET dan MOSFET
            sumber = data_awal(j, k["nilai"]) if k["nilai"] in PRESET[j] else k["data"]
            d = {kunci: angka(x) for kunci, x in sumber.items()}
            g, dr, sc = s
            if j in ("NJF", "PJF"):
                baris.append(f"{n} {dr} {g} {sc} M_{n}")
                baris.append(f".model M_{n} {j}(VTO={-d['vp']} BETA={d['idss'] * 1e-3 / d['vp']**2} "
                             f"LAMBDA=0.01 CGS={max(d['ciss'] - d['crss'], 0)}p CGD={d['crss']}p)")
            else:
                vto = d["vth"] if j == "NMOS" else -d["vth"]
                baris.append(f"{n} {dr} {g} {sc} {sc} M_{n}")
                baris.append(f".model M_{n} {j}(LEVEL=1 VTO={vto} KP={d['kp']} LAMBDA=0.01)")
                baris.append(f"Cgs{n} {g} {sc} {max(d['ciss'] - d['crss'], 0)}p")
                baris.append(f"Cgd{n} {g} {dr} {d['crss']}p")
        elif j == "VDC":
            baris.append(f"{n} {s[0]} {s[1]} DC {v}")
        elif j == "VAC":
            bagian = k["nilai"].split()
            if len(bagian) != 2:
                raise ValueError(f"{n}: isi amplitudo dan frekuensi, mis. 1 1k")
            amp, f = map(nilai, bagian)
            baris.append(f"{n} {s[0]} {s[1]} DC 0 AC 1 SIN(0 {amp} {f})")
        elif j == "OP":
            baris.append(f"X{n} {s[0]} {s[1]} {s[2]} OPAMP vs={v}")
    if not probe and not any(k["jenis"] == "LED" for k in komp):
        raise ValueError("Pasang minimal satu Probe di titik yang ingin dilihat.")
    if any(node == "0" for _, node in probe):  # ngspice tidak mengenal v(0)
        baris.append("Vgnd0 gnd0 0 0")
        probe = [(n, "gnd0" if node == "0" else node) for n, node in probe]
    return "\n".join(baris), probe


def simulasi(komp, kabel, stop, f1, f2, pakai_ac=True, pakai_tran=True, pakai_dc=False):
    isi, probe = buat_netlist(komp, kabel)
    exe = shutil.which("ngspice")
    if not exe:
        raise RuntimeError("ngspice belum terpasang: sudo apt install ngspice")
    vek = " ".join(f"v({node})" for _, node in probe)
    leds = [k["nama"] for k in komp if k["jenis"] == "LED"]
    if not probe:
        pakai_ac = pakai_tran = False
    perintah = ["op"] if leds else []
    perintah += [f"print i(vm{n})" for n in leds]
    if pakai_dc:  # titik kerja DC untuk volt meter
        perintah += ["op"] + [f"print v({node})" for _, node in probe]
    if pakai_ac:
        perintah += [f"ac dec 50 {nilai(f1)} {nilai(f2)}", f"wrdata ac.txt {vek}"]
    if pakai_tran:
        t = angka(stop)
        perintah += [f"tran {t/1000} {t} 0 {t/1000}", f"wrdata tran.txt {vek}"]
    frek = [angka(k["nilai"].split()[1]) for k in komp if k["jenis"] == "VAC"]
    led_ac = bool(leds and frek)
    if led_ac:  # 5 periode sinyal terlambat
        akhir = 5 / min(frek)
        langkah = max(1 / max(frek) / 200, akhir / 50000)
        perintah += [f"tran {langkah} {akhir} 0 {langkah}",
                     "wrdata led.txt " + " ".join(f"i(vm{n})" for n in leds)]
    perintah = "\n".join(perintah)
    teks = f"""asg-sim
{isi}
{MODEL}
.options rshunt=1e12
.control
set wr_singlescale
{perintah}
.endc
.end
"""
    with tempfile.TemporaryDirectory() as d:
        Path(d, "s.cir").write_text(teks)
        h = subprocess.run([exe, "-b", "s.cir"], cwd=d, capture_output=True,
                           text=True, timeout=60)
        try:
            ac = np.loadtxt(Path(d, "ac.txt"), ndmin=2) if pakai_ac else None
            tr = np.loadtxt(Path(d, "tran.txt"), ndmin=2) if pakai_tran else None
            arus_ac = np.loadtxt(Path(d, "led.txt"), ndmin=2) if led_ac else None
        except OSError:
            raise RuntimeError("Simulasi gagal:\n" + (h.stdout + h.stderr)[-1500:])
        ukur = {}
        if leds:
            arus = dict(re.findall(r"^i\(vm(\w+)\) = (\S+)", h.stdout, re.M))
            try:
                ukur.update({n: float(arus[n.lower()]) for n in leds})
            except (KeyError, ValueError):
                raise RuntimeError("Simulasi gagal:\n" + (h.stdout + h.stderr)[-1500:])
        if led_ac:  # mata melihat rata-rata; buang periode pertama
            t, i = arus_ac[:, 0], arus_ac[:, 1:]
            pakai = t >= t[-1] / 5
            t, i = t[pakai], i[pakai]
            luas = ((i[1:] + i[:-1]) / 2 * np.diff(t)[:, None]).sum(axis=0)
            ukur.update(zip(leds, (luas / (t[-1] - t[0])).tolist()))
        if pakai_dc:
            hasil = dict(re.findall(r"^v\((\w+)\) = (\S+)", h.stdout, re.M))
            try:
                ukur.update({n: float(hasil[node]) for n, node in probe})
            except (KeyError, ValueError):
                raise RuntimeError("Simulasi gagal:\n" + (h.stdout + h.stderr)[-1500:])
    return [p[0] for p in probe], ac, tr, ukur


def rapi(x, satuan):
    for skala, awalan in ((1e6, "M"), (1e3, "k"), (1, ""), (1e-3, "m"), (1e-6, "µ")):
        if abs(x) >= skala:
            return f"{x/skala:.4g} {awalan}{satuan}"
    return f"0 {satuan}"


def titik_sambung(komp, kabel):
    """Titik bercabang tiga atau lebih: perlu ditandai bulatan."""
    pins = [p for k in komp for p in pin(k)]
    hasil = []
    for p in set(pins) | {tuple(x) for w in kabel for x in w}:
        cabang = pins.count(p)
        for a, b in kabel:
            if tuple(a) != tuple(b) and pada_kabel(p, a, b):
                cabang += 1 if p in (tuple(a), tuple(b)) else 2
        if cabang >= 3:
            hasil.append(p)
    return hasil


class Grafik(QDialog):
    """Grafik dengan kursor: klik atau geser pada kurva."""
    def __init__(self, induk, nama, ac, tr):
        super().__init__(induk)
        self.induk = induk
        self.setWindowTitle("Grafik")
        self.resize(950, 750)
        self.nama = nama
        self.ac_ada, self.tr_ada = ac is not None, tr is not None
        self.jenis = (["db", "fasa"] if self.ac_ada else []) + (["volt"] if self.tr_ada else [])
        data = {}
        if self.ac_ada:
            self.f = ac[:, 0]
            h = [ac[:, 1+2*i] + 1j*ac[:, 2+2*i] for i in range(len(nama))]
            self.db = data["db"] = [20*np.log10(np.abs(v) + 1e-12) for v in h]
            self.fasa = data["fasa"] = [np.degrees(np.unwrap(np.angle(v))) for v in h]
        if self.tr_ada:
            self.t = tr[:, 0]
            self.volt = data["volt"] = [tr[:, 1+i] for i in range(len(nama))]
        fig = Figure(figsize=(9, 7), layout="constrained")
        self.sumbu = fig.subplots(len(self.jenis), 1, squeeze=False)[:, 0]
        self.garis, self.kotak = [], []
        for a, jenis in zip(self.sumbu, self.jenis):
            x = self.t if jenis == "volt" else self.f
            gambar = a.plot if jenis == "volt" else a.semilogx
            for n, y in zip(nama, data[jenis]):
                gambar(x, y, label=n)
            if jenis == "volt":
                a.set(title="Transient", ylabel="Volt", xlabel="Waktu")
                a.xaxis.set_major_formatter(FuncFormatter(lambda x, _: rapi(x, "s")))
            else:
                a.set(ylabel="Gain (dB)" if jenis == "db" else "Fasa (°)", xlabel="Frekuensi (Hz)")
                if jenis == "db":
                    a.set_title("AC analysis")
                a.xaxis.set_major_locator(LogLocator(numticks=20))
                a.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.12g}"))
                a.xaxis.set_minor_formatter(NullFormatter())
            a.grid(True, which="both", alpha=0.3)
            a.legend(loc="upper right")
            self.garis.append(a.axvline(x[0], color="red", lw=1, visible=False, animated=True))
            self.kotak.append(a.text(0.01, 0.05, "", transform=a.transAxes, fontsize=9,
                              visible=False, animated=True, bbox=dict(fc="white", ec="red", alpha=0.85)))
        self.c = FigureCanvasQTAgg(fig)
        self.alat = NavigationToolbar2QT(self.c, self)
        tombol = QHBoxLayout()
        for label, fungsi in (("Simpan gambar", self.simpan_gambar), ("Simpan data CSV", self.simpan_csv)):
            b = QPushButton(label)
            b.setAutoDefault(False)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(fungsi)
            tombol.addWidget(b)
        tata = QVBoxLayout(self)
        tata.addWidget(self.alat)
        baris = QHBoxLayout()
        baris.addWidget(QLabel("Tampilkan:"))
        self.cek = []
        for i, n in enumerate(nama):
            c = QCheckBox(n)
            c.setChecked(induk.kanvas.di_grafik(n))
            c.setFocusPolicy(Qt.NoFocus)
            warna = self.sumbu[0].lines[i].get_color()
            c.setStyleSheet(f"color: {warna}; font-weight: bold")
            c.toggled.connect(lambda aktif, n=n: self.ubah_tampil(n, aktif))
            self.cek.append(c)
            baris.addWidget(c)
        baris.addStretch()
        tata.addLayout(baris)
        tata.addWidget(self.c)
        tata.addLayout(tombol)
        self.c.mpl_connect("button_press_event", self.kursor)
        self.c.mpl_connect("motion_notify_event", self.kursor)
        self.c.mpl_connect("draw_event", self.simpan_latar)
        self.c.mpl_connect("key_press_event", self.panah)
        self.c.setFocusPolicy(Qt.StrongFocus)
        self.c.setFocus()
        tombol.insertWidget(0, QLabel("←/→ geser kursor (Shift = cepat), ↑/↓ pindah AC/transient"))
        self.latar, self.posisi_x = None, [None, None]
        self.aktif = 0 if self.ac_ada else 1  # 0 = AC, 1 = transient
        self.segarkan()

    def ubah_tampil(self, nama, aktif):
        self.induk.kanvas.atur_grafik(nama, aktif)
        self.segarkan()

    def segarkan(self):
        """Sembunyikan kurva yang tidak dicentang, lalu atur ulang skala."""
        for a in self.sumbu:
            garis = a.lines[:len(self.nama)]
            for g, c in zip(garis, self.cek):
                g.set_visible(c.isChecked())
            tampak = [g for g in garis if g.get_visible()]
            if a.get_legend():
                a.get_legend().remove()
            if tampak:
                a.legend(handles=tampak, loc="upper right")
                a.relim(visible_only=True)
                a.autoscale(axis="y")
        for i, x in enumerate(self.posisi_x):
            if x is not None:
                self.pindah(x, i == 0)
        self.c.draw()

    def simpan_latar(self, _):
        if not self.c.is_saving():
            self.latar = self.c.copy_from_bbox(self.c.figure.bbox)
            self.gambar_kursor()

    def gambar_kursor(self):
        for a, garis, kotak in zip(self.sumbu, self.garis, self.kotak):
            a.draw_artist(garis)
            a.draw_artist(kotak)

    def panah(self, e):
        tombol = (e.key or "").split("+")[-1]
        if tombol in ("up", "down"):
            if self.ac_ada and self.tr_ada:
                self.aktif = int(tombol == "down")
            arah = 0
        elif tombol in ("left", "right"):
            arah = -1 if tombol == "left" else 1
        else:
            return
        a = self.sumbu[-1 if self.aktif else 0]
        kiri, kanan = a.get_xlim()
        if not self.aktif:
            kiri, kanan = np.log10(kiri), np.log10(kanan)
        x = self.posisi_x[self.aktif]
        if x is None:
            u = (kiri + kanan) / 2
        else:
            u = x if self.aktif else np.log10(x)
            u += arah * (kanan - kiri) / (40 if "shift" in e.key else 400)
        self.pindah(u if self.aktif else 10**u, not self.aktif)

    def kursor(self, e):
        # tidak aktif saat mode zoom/geser toolbar dipakai
        if e.button != 1 or e.inaxes is None or self.alat.mode:
            return
        frek = self.jenis[list(self.sumbu).index(e.inaxes)] != "volt"
        self.aktif = int(not frek)
        self.pindah(e.xdata, frek)

    def pindah(self, x, frek):
        for i, a in enumerate(self.sumbu):
            jenis = self.jenis[i]
            if (jenis != "volt") != frek:
                continue
            if frek:
                x = min(max(x, self.f[0]), self.f[-1])
                baris = [f"f = {rapi(x, 'Hz')}"]
                data, unit = (self.db, "dB") if jenis == "db" else (self.fasa, "°")
                sb, u = np.log10(self.f), np.log10(x)
            else:
                x = min(max(x, self.t[0]), self.t[-1])
                baris = [f"t = {rapi(x, 's')}"]
                data, unit, sb, u = self.volt, "V", self.t, x
            baris += [f"{n}: {np.interp(u, sb, y):.3f} {unit}" for n, y, c in zip(self.nama, data, self.cek) if c.isChecked()]
            self.garis[i].set_xdata([x, x])
            self.garis[i].set_visible(True)
            self.kotak[i].set_text("\n".join(baris))
            self.kotak[i].set_visible(True)
        self.posisi_x[int(not frek)] = x
        if self.latar is None:
            self.c.draw()
        self.c.restore_region(self.latar)
        self.gambar_kursor()
        self.c.blit(self.c.figure.bbox)

    def simpan_gambar(self):
        f, _ = QFileDialog.getSaveFileName(self, "Simpan grafik", "grafik.png",
                                           "Gambar (*.png *.pdf *.svg)")
        if f:
            f = f if Path(f).suffix else f + ".png"
            try:
                self.c.figure.savefig(f, dpi=150)
            except (OSError, ValueError) as err:
                QMessageBox.warning(self, "Gagal menyimpan", str(err))

    def simpan_csv(self):
        folder = QFileDialog.getExistingDirectory(self, "Pilih folder untuk CSV")
        if not folder:
            return
        try:
            if self.ac_ada:
                kolom = [self.f] + [v for p in zip(self.db, self.fasa) for v in p]
                kepala = ["frekuensi_Hz"] + [f"{n}_{s}" for n in self.nama for s in ("dB", "fasa")]
                np.savetxt(Path(folder, "ac.csv"), np.column_stack(kolom), delimiter=",",
                           header=",".join(kepala), comments="")
            if self.tr_ada:
                np.savetxt(Path(folder, "transient.csv"), np.column_stack([self.t] + self.volt),
                           delimiter=",", header=",".join(["waktu_s"] + self.nama), comments="")
        except OSError as err:
            QMessageBox.warning(self, "Gagal menyimpan", str(err))


class Kanvas(QWidget):
    def __init__(self):
        super().__init__()
        self.komp, self.kabel = [], []
        self.alat, self.pilih, self.awal = "PILIH", [], None
        self.seret, self.blok = None, None
        self.tetikus = (0, 0)
        self.undo_, self.redo_, self.papan = [], [], None
        self.geser = False
        self.ukur = {}  # hasil volt meter: nama probe -> volt
        self.zoom = 1.0
        self.setMinimumSize(1600, 1000)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)

    def keadaan(self):
        return json.dumps({"komp": self.komp, "kabel": self.kabel})

    def muat(self, teks):
        d = json.loads(teks)
        self.komp = d["komp"]
        self.kabel = [[tuple(a), tuple(b)] for a, b in d["kabel"]]
        self.pilih, self.awal = [], None
        self.ukur = {}
        self.update()

    def rekam(self):
        """Panggil SEBELUM mengubah rangkaian."""
        self.undo_.append(self.keadaan())
        self.redo_.clear()
        self.ukur = {}

    def undo(self):
        if self.undo_:
            self.redo_.append(self.keadaan())
            self.muat(self.undo_.pop())

    def redo(self):
        if self.redo_:
            self.undo_.append(self.keadaan())
            self.muat(self.redo_.pop())

    def di_grafik(self, nama):
        return next((k.get("grafik", True) for k in self.komp if k["nama"] == nama), True)

    def atur_grafik(self, nama, aktif):
        for k in self.komp:
            if k["nama"] == nama:
                k["grafik"] = aktif
        self.update()

    def dipilih(self, o):
        return any(o is x for x in self.pilih)

    def titik(self, o):
        return [(o["x"], o["y"])] if isinstance(o, dict) else list(o)

    def taruh(self, o, titik):
        if isinstance(o, dict):
            o["x"], o["y"] = titik[0]
        else:
            o[:] = titik

    def semua(self):
        self.pilih = self.komp + self.kabel
        self.update()

    def salin(self):
        if self.pilih:
            self.papan = json.dumps(self.pilih)

    def potong(self):
        self.salin()
        self.hapus()

    def hapus(self):
        if self.pilih:
            self.rekam()
            self.komp = [k for k in self.komp if not self.dipilih(k)]
            self.kabel = [w for w in self.kabel if not self.dipilih(w)]
            self.pilih = []
            self.update()

    def tempel(self):
        if not self.papan:
            return
        self.rekam()
        isi = json.loads(self.papan)
        titik = [p for o in isi for p in self.titik(o)]
        dx = self.tetikus[0] - min(p[0] for p in titik)
        dy = self.tetikus[1] - min(p[1] for p in titik)
        self.pilih = []
        for o in isi:
            baru = [(x + dx, y + dy) for x, y in self.titik(o)]
            if isinstance(o, dict):
                self.tambah(o["jenis"], *baru[0], o["rot"], o["nilai"])
                for kunci in ("posisi", "kurva"):
                    if kunci in o:
                        self.komp[-1][kunci] = o[kunci]
                if "grafik" in o:
                    self.komp[-1]["grafik"] = o["grafik"]
                if "data" in o:
                    self.komp[-1]["data"] = dict(o["data"])
                self.pilih.append(self.komp[-1])
            else:
                self.kabel.append(baru)
                self.pilih.append(self.kabel[-1])
        self.update()

    def putar(self):
        if not self.pilih:
            return
        self.rekam()
        titik = [p for o in self.pilih for p in self.titik(o)]
        cx, cy = (round((min(v) + max(v)) / 2 / G) * G for v in zip(*titik))
        for o in self.pilih:
            self.taruh(o, [(cx - (y - cy), cy + (x - cx)) for x, y in self.titik(o)])
            if isinstance(o, dict):
                o["rot"] = (o["rot"] + 1) % 4
        self.update()

    def tambah(self, jenis, x, y, rot=None, val=None):
        _, awalan, v, _, r = JENIS[jenis]
        ada = {k["nama"] for k in self.komp}
        i = 1
        while f"{awalan}{i}" in ada:
            i += 1
        self.komp.append(dict(jenis=jenis, nama=f"{awalan}{i}", x=x, y=y,
                              rot=r if rot is None else rot, nilai=v if val is None else val))
        if jenis == "POT":
            self.komp[-1].update(posisi=50, kurva="B")
        if jenis in PRESET:
            self.komp[-1]["data"] = data_awal(jenis, v)

    def titik_silang(self, p):
        """Pasang / lepas titik pada kabel yang bersilangan (kabel sepanjang nol)."""
        ada = [w for w in self.kabel if tuple(w[0]) == p == tuple(w[1])]
        lewat = [w for w in self.kabel if w not in ada and pada_kabel(p, *w)]
        if ada:
            self.rekam()
            self.kabel = [w for w in self.kabel if w not in ada]
        elif len(lewat) >= 2:
            self.rekam()
            self.kabel.append([p, p])

    def cari(self, p):
        for w in self.kabel:  # titik didahulukan dari kabel di bawahnya
            if tuple(w[0]) == p == tuple(w[1]):
                return w
        for k in reversed(self.komp):
            if abs(k["x"]-p[0]) <= 30 and abs(k["y"]-p[1]) <= 30:
                return k
        return next((w for w in self.kabel if pada_kabel(p, *w)), None)

    def posisi(self, e):
        return tuple(round(v / self.zoom / G) * G for v in (e.position().x(), e.position().y()))

    def atur_zoom(self, zoom, pusat=None):
        """Titik di bawah 'pusat' (default: tengah layar) tetap di tempatnya."""
        zoom = min(max(zoom, 0.4), 3.0)
        lihat = self.parentWidget()
        area = lihat.parentWidget()
        if pusat is None:
            pusat = self.mapFrom(lihat, lihat.rect().center())
        layar = self.mapTo(lihat, pusat.toPoint() if hasattr(pusat, "toPoint") else pusat)
        x, y = pusat.x() / self.zoom * zoom, pusat.y() / self.zoom * zoom
        self.zoom = zoom
        self.setMinimumSize(round(1600 * zoom), round(1000 * zoom))
        self.resize(self.minimumSize().expandedTo(lihat.size()))
        area.horizontalScrollBar().setValue(round(x - layar.x()))
        area.verticalScrollBar().setValue(round(y - layar.y()))
        self.update()
        self.window().statusBar().showMessage(f"Zoom {zoom:.0%}", 3000)

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier and e.angleDelta().y():
            faktor = 1.2 if e.angleDelta().y() > 0 else 1 / 1.2
            self.atur_zoom(self.zoom * faktor, e.position())
            e.accept()
        else:
            e.ignore()  # scroll biasa

    def mousePressEvent(self, e):
        p = self.posisi(e)
        if e.button() == Qt.RightButton:
            self.awal = None
        elif self.alat == "KABEL":
            if self.awal is None:
                self.awal = p
            else:  # kabel siku: mendatar dulu, lalu tegak
                a, siku = self.awal, (p[0], self.awal[1])
                baru = [[x, y] for x, y in ((a, siku), (siku, p)) if x != y]
                if baru:
                    self.rekam()
                    self.kabel += baru
                self.awal = None
        elif self.alat == "TITIK":
            self.titik_silang(p)
        elif self.alat == "PILIH":
            o, shift = self.cari(p), bool(e.modifiers() & Qt.ShiftModifier)
            self.seret, self.geser = None, False
            if o is None:  # area kosong: tarik kotak blok
                if not shift:
                    self.pilih = []
                self.blok = [p, p]
            elif shift:  # tambah / lepas dari pilihan
                if self.dipilih(o):
                    self.pilih = [x for x in self.pilih if x is not o]
                else:
                    self.pilih.append(o)
            else:
                if not self.dipilih(o):
                    self.pilih = [o]
                self.seret = (p, [self.titik(x) for x in self.pilih])
        else:
            self.rekam()
            self.tambah(self.alat, *p)
        self.update()

    def mouseMoveEvent(self, e):
        self.tetikus = self.posisi(e)
        if e.buttons() & Qt.LeftButton and self.alat == "PILIH":
            if self.blok:
                self.blok[1] = self.tetikus
            elif self.seret:
                asal, semula = self.seret
                dx, dy = self.tetikus[0] - asal[0], self.tetikus[1] - asal[1]
                if (dx or dy) and not self.geser:
                    self.rekam()
                    self.geser = True
                if self.geser:
                    for o, titik in zip(self.pilih, semula):
                        self.taruh(o, [(x + dx, y + dy) for x, y in titik])
        self.update()

    def mouseReleaseEvent(self, e):
        if self.blok:
            (ax, ay), (bx, by) = self.blok
            for o in self.komp + self.kabel:
                if not self.dipilih(o) and all(min(ax, bx) <= x <= max(ax, bx) and
                        min(ay, by) <= y <= max(ay, by) for x, y in self.titik(o)):
                    self.pilih.append(o)
        self.blok = self.seret = None
        self.update()

    def mouseDoubleClickEvent(self, e):
        k = self.cari(self.posisi(e))
        if self.alat != "PILIH" or not isinstance(k, dict) or k["jenis"] == "GND":
            return
        if k["jenis"] == "PROBE":  # klik 2x: grafik aktif / volt meter saja
            self.atur_grafik(k["nama"], not k.get("grafik", True))
            return
        if k["jenis"] == "LED":
            warna, ok = QInputDialog.getItem(self, k["nama"], "Warna LED", list(LED),
                                             list(LED).index(k["nilai"]), False)
            if ok:
                self.rekam()
                k["nilai"] = warna
                self.update()
            return
        if k["jenis"] == "POT":
            self.ubah_potensio(k)
            return
        if k["jenis"] in PRESET:
            self.ubah_transistor(k)
            return
        v, ok = QInputDialog.getText(self, k["nama"], BANTUAN.get(k["jenis"], "Nilai"),
                                     QLineEdit.Normal, k["nilai"])
        if ok and v.strip():
            self.rekam()
            k["nilai"] = v.strip()
            self.update()

    def ubah_potensio(self, k):
        d = QDialog(self)
        d.setWindowTitle(f"Potensio {k['nama']}")
        d.setMinimumWidth(320)
        tata = QFormLayout(d)
        total = QLineEdit(k["nilai"])
        kurva = QComboBox()
        kurva.addItems(["B (linear)", "A (logaritmik)", "C (antilog)"])
        kurva.setCurrentIndex("BAC".index(k["kurva"]))
        putar = QSlider(Qt.Horizontal)
        putar.setRange(0, 100)
        putar.setValue(k["posisi"])
        persen = QLabel(f"{k['posisi']}%")
        putar.valueChanged.connect(lambda x: persen.setText(f"{x}%"))
        tata.addRow("Nilai total", total)
        tata.addRow("Kurva", kurva)
        tata.addRow("Posisi (kaki 1 → 3)", putar)
        tata.addRow("", persen)
        tombol = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        tombol.accepted.connect(d.accept)
        tombol.rejected.connect(d.reject)
        tata.addRow(tombol)
        while d.exec() == QDialog.Accepted:
            try:
                if angka(total.text()) <= 0:
                    raise ValueError("Nilai harus lebih dari nol.")
            except ValueError as err:
                QMessageBox.warning(self, "Data tidak valid", str(err))
                continue
            self.rekam()
            k.update(nilai=total.text().strip(), posisi=putar.value(),
                     kurva="BAC"[kurva.currentIndex()])
            self.update()
            break

    def ubah_transistor(self, k):
        d = QDialog(self)
        d.setWindowTitle(f"Data {k['nama']} ({k['jenis']})")
        tata = QFormLayout(d)
        preset = PRESET[k["jenis"]]
        tipe = QComboBox()
        tipe.addItems([*preset, "Other"])
        tipe.setCurrentText(k["nilai"] if k["nilai"] in preset else "Other")
        tata.addRow("Tipe", tipe)
        nama = QLineEdit("" if k["nilai"] in preset else k["nilai"])
        nama.setPlaceholderText("Other")
        tata.addRow("Nama (Other)", nama)
        isian = {}
        for kunci, label in FIELD[k["jenis"]]:
            isian[kunci] = QLineEdit(k["data"][kunci])
            tata.addRow(label, isian[kunci])

        def pilih_tipe(t):
            lain = t not in preset
            if not lain:
                for kunci, x in data_awal(k["jenis"], t).items():
                    isian[kunci].setText(x)
            for e in [nama, *isian.values()]:  # hanya Other yang bisa diubah
                e.setEnabled(lain)
        tipe.currentTextChanged.connect(pilih_tipe)
        pilih_tipe(tipe.currentText())
        tombol = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        tombol.accepted.connect(d.accept)
        tombol.rejected.connect(d.reject)
        tata.addRow(tombol)
        while d.exec() == QDialog.Accepted:
            data = {kunci: e.text().strip().replace(",", ".") for kunci, e in isian.items()}
            try:
                if any(angka(x) <= 0 for x in data.values()):
                    raise ValueError("Semua data harus lebih dari nol.")
            except ValueError as err:
                QMessageBox.warning(self, "Data tidak valid", str(err))
                continue
            self.rekam()
            pilihan = tipe.currentText()
            if pilihan == "Other":
                pilihan = nama.text().strip() or "Other"
            k["nilai"], k["data"] = pilihan, data
            self.update()
            break

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.awal, self.pilih = None, []
        elif e.key() == Qt.Key_Space:
            self.putar()
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.hapus()
        self.update()

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        q.fillRect(self.rect(), QColor("white"))
        q.scale(self.zoom, self.zoom)
        q.setPen(QColor("#bbb"))
        for x in range(0, int(self.width() / self.zoom) + 1, G):
            for y in range(0, int(self.height() / self.zoom) + 1, G):
                q.drawPoint(x, y)
        for w in self.kabel:
            q.setPen(QPen(QColor("red" if self.dipilih(w) else "#070"), 2))
            q.drawLine(*w[0], *w[1])
        for k in self.komp:
            self.gambar(q, k)
        q.setPen(Qt.NoPen)
        q.setBrush(QColor("#070"))
        for x, y in titik_sambung(self.komp, self.kabel):
            q.drawEllipse(QPoint(x, y), 5, 5)
        q.setBrush(Qt.NoBrush)
        if self.blok:
            (ax, ay), (bx, by) = self.blok
            q.setPen(QPen(QColor("red"), 1, Qt.DashLine))
            q.setBrush(Qt.NoBrush)
            q.drawRect(QRect(min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay)))
        if self.awal:
            q.setPen(QPen(QColor("#070"), 1, Qt.DashLine))
            siku = (self.tetikus[0], self.awal[1])
            q.drawLine(*self.awal, *siku)
            q.drawLine(*siku, *self.tetikus)

    def gambar(self, q, k):
        j = k["jenis"]
        warna = QColor("red" if self.dipilih(k) else "#003c8f")
        q.save()
        q.translate(k["x"], k["y"])
        q.rotate(90 * k["rot"])
        q.setPen(QPen(warna, 2))
        L = q.drawLine
        if j in ("R", "L", "C", "ELCO", "D", "VDC", "VAC"):
            d = {"C": 5, "ELCO": 5, "D": 10}.get(j, 20)
            L(-40, 0, -d, 0); L(d, 0, 40, 0)
        if j == "POT":
            L(-40, 0, -20, 0); L(20, 0, 40, 0); q.drawRect(-20, -8, 40, 16)
            L(0, -40, 0, -8); L(0, -8, -5, -16); L(0, -8, 5, -16)
        elif j == "R":
            q.drawRect(-20, -8, 40, 16)
        elif j == "L":
            for x in (-20, -10, 0, 10):
                q.drawArc(x, -6, 10, 12, 0, 180 * 16)
        elif j in ("C", "ELCO"):
            L(-5, -14, -5, 14); L(5, -14, 5, 14)
            if j == "ELCO":
                L(-18, -10, -10, -10); L(-14, -14, -14, -6)
        elif j == "D":
            q.drawPolygon(QPolygon([QPoint(-10, -10), QPoint(-10, 10), QPoint(10, 0)]))
            L(10, -10, 10, 10)
        elif j == "ZENER":
            L(-40, 0, -10, 0); L(10, 0, 40, 0)
            q.drawPolygon(QPolygon([QPoint(-10, -10), QPoint(-10, 10), QPoint(10, 0)]))
            L(10, -10, 10, 10); L(10, -10, 15, -14); L(10, 10, 5, 14)
        elif j == "LED":
            warna_led, i = QColor(LED[k["nilai"]][1]), self.ukur.get(k["nama"], 0)
            L(-40, 0, -10, 0); L(10, 0, 40, 0)
            if i > 0.3e-3:  # menyala: makin besar arus, makin terang (penuh di 10 mA)
                cahaya = QColor(warna_led)
                cahaya.setAlpha(int(60 + 140 * min(i / 0.01, 1)))
                q.save()
                q.setPen(Qt.NoPen)
                q.setBrush(cahaya)
                q.drawEllipse(QPoint(0, 0), 26, 26)
                q.restore()
            q.setBrush(warna_led if i > 0.3e-3 else QColor("white"))
            q.drawPolygon(QPolygon([QPoint(-10, -10), QPoint(-10, 10), QPoint(10, 0)]))
            q.setBrush(Qt.NoBrush)
            L(10, -10, 10, 10)
            for x in (-4, 6):  # panah cahaya
                L(x, -12, x + 8, -22); L(x + 8, -22, x + 3, -21); L(x + 8, -22, x + 7, -17)
        elif j in ("NJF", "PJF", "NMOS", "PMOS"):
            L(20, -40, 20, -14); L(20, -14, -4, -14); L(20, 40, 20, 14); L(20, 14, -4, 14)
            n_kanal = j[0] == "N"
            if j in ("NJF", "PJF"):
                L(-4, -20, -4, 20); L(-40, 0, -4, 0)
                ujung, pangkal = (-4, -13) if n_kanal else (-18, -9)
            else:
                L(-4, -20, -4, 20); L(-12, -16, -12, 16); L(-40, 0, -12, 0)
                L(20, 0, 20, 14 if n_kanal else -14); L(-4, 0, 20, 0)
                ujung, pangkal = (-3, 7) if n_kanal else (16, 6)
            q.setBrush(warna)
            q.drawPolygon(QPolygon([QPoint(ujung, 0), QPoint(pangkal, -5), QPoint(pangkal, 5)]))
            q.setBrush(Qt.NoBrush)
        elif j in ("NPN", "PNP"):
            q.drawEllipse(-18, -24, 48, 48)
            L(-40, 0, -6, 0); L(-6, -14, -6, 14)
            for y in (-1, 1):
                L(-6, 7 * y, 20, 20 * y); L(20, 20 * y, 20, 40 * y)
            # panah di kaki emitor: keluar (NPN) atau masuk (PNP)
            panah = [(16, 18), (6, 18), (11, 9)] if j == "NPN" else [(-2, -9), (8, -9), (3, -18)]
            q.setBrush(warna)
            q.drawPolygon(QPolygon([QPoint(x, y) for x, y in panah]))
            q.setBrush(Qt.NoBrush)
        elif j in ("VDC", "VAC"):
            q.drawEllipse(-20, -20, 40, 40)
            L(-14, 0, -6, 0); L(-10, -4, -10, 4); L(10, -4, 10, 4)
            if j == "VAC":
                q.drawArc(-4, -8, 8, 8, 0, 180 * 16); q.drawArc(-4, 0, 8, 8, 180 * 16, 180 * 16)
        elif j == "OP":
            q.drawPolygon(QPolygon([QPoint(-25, -32), QPoint(-25, 32), QPoint(30, 0)]))
            L(-40, -20, -25, -20); L(-40, 20, -25, 20); L(30, 0, 40, 0)
            L(-20, -20, -12, -20); L(-20, 20, -12, 20); L(-16, 16, -16, 24)
        elif j == "GND":
            L(0, 0, 0, 10); L(-12, 10, 12, 10); L(-8, 15, 8, 15); L(-3, 20, 3, 20)
        elif j == "PROBE":
            L(0, 0, 10, -15); q.drawEllipse(8, -29, 16, 16)
        for x, y in JENIS[j][3]:
            q.drawEllipse(QPoint(x, y), 2, 2)
        q.restore()
        if j == "LED" and k["nama"] in self.ukur:
            i = self.ukur[k["nama"]]
            q.setPen(QColor("red" if i > 0.03 else "black"))
            q.drawText(QPoint(k["x"] - 30, k["y"] + 42),
                       rapi(i, "A") + (" - arus berlebih!" if i > 0.03 else ""))
        if j == "PROBE" and k["nama"] in self.ukur:
            x, y = 16, -21  # pusat lingkaran probe
            for _ in range(k["rot"]):
                x, y = -y, x
            teks = rapi(self.ukur[k["nama"]], "V")
            kotak = QRect(k["x"] + x + 12, k["y"] + y - 10,
                          q.fontMetrics().horizontalAdvance(teks) + 10, 20)
            q.setPen(QPen(QColor("#b35c00"), 1))
            q.setBrush(QColor("#fff3c4"))
            q.drawRect(kotak)
            q.setPen(QColor("black"))
            q.drawText(kotak, Qt.AlignCenter, teks)
            q.setBrush(Qt.NoBrush)
        if j != "GND":
            tegak = j in PRESET or (k["rot"] % 2 and j != "PROBE")
            kotak = QRect(k["x"] + (34 if j in PRESET else 24), k["y"] - 18, 90, 36) if tegak else \
                    QRect(k["x"] - 45, k["y"] - 56, 90, 30)
            rata = Qt.AlignLeft if tegak else Qt.AlignCenter
            teks = f"{k['nama']}\n{k['nilai']}".strip()
            if j == "POT":  # teks di sisi berlawanan dari kaki geser
                teks += f" {k['kurva']} {k['posisi']}%"
                x, y = k["x"], k["y"]
                kotak, rata = [(QRect(x - 55, y + 12, 110, 34), Qt.AlignCenter),
                               (QRect(x - 114, y - 18, 100, 36), Qt.AlignRight),
                               (QRect(x - 55, y - 46, 110, 34), Qt.AlignCenter),
                               (QRect(x + 14, y - 18, 100, 36), Qt.AlignLeft)][k["rot"]]
                # nomor kaki 1 dan 3
                for nomor, (px, py) in zip("13", pin(k)):
                    q.setPen(QColor("#777"))
                    q.drawText(QPoint((3 * px + k["x"]) // 4 - 3, (3 * py + k["y"]) // 4 - 4), nomor)
            q.setPen(warna)
            q.drawText(kotak, rata,
                       teks + ("" if k.get("grafik", True) else " (V saja)"))


class Jendela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ASG-Sim")
        self.resize(1200, 750)
        self.kanvas = Kanvas()
        area = QScrollArea()
        area.setWidget(self.kanvas)
        self.setCentralWidget(area)
        alat = self.addToolBar("Komponen")
        grup = QActionGroup(self)
        self.aksi, self.berkas = {}, None
        daftar = [("PILIH", "Pilih"), ("KABEL", "Kabel"), ("TITIK", "Titik")] + [(k, v[0]) for k, v in JENIS.items()]
        for kode, label in daftar:
            a = QAction(label, self, checkable=True, checked=kode == "PILIH")
            a.triggered.connect(lambda _, c=kode: self.ganti(c))
            a.setShortcut(QKeySequence(TOMBOL[kode]))
            a.setToolTip(f"{label} ({TOMBOL[kode]})")
            grup.addAction(a)
            self.addAction(a)  # shortcut tetap aktif walau daftar tertutup
            self.aksi[kode] = a
        alat.addAction(self.aksi["PILIH"])
        alat.addAction(self.aksi["KABEL"])
        # alat.addAction(self.aksi["TITIK"])
        daftar_menu = QMenu(self)
        for i, kelompok in enumerate((("R", "POT", "C", "ELCO", "L"), ("D", "ZENER", "LED", "OP"), ("NPN", "PNP", "NJF", "PJF", "NMOS", "PMOS"),
                                      ("VDC", "VAC", "GND", "PROBE"))):
            if i:
                daftar_menu.addSeparator()
            for kode in kelompok:
                daftar_menu.addAction(self.aksi[kode])
        tombol_komponen = QToolButton()
        tombol_komponen.setText("Komponen ▾")
        tombol_komponen.setMenu(daftar_menu)
        tombol_komponen.setPopupMode(QToolButton.InstantPopup)
        alat.addWidget(tombol_komponen)
        k = self.kanvas
        menu = {
            "&File": [("Baru / Kosongkan", "Ctrl+N", self.kosongkan), ("Buka…", "Ctrl+O", self.buka),
                      ("Simpan", "Ctrl+S", self.simpan),
                      ("Simpan sebagai…", "Ctrl+Shift+S", lambda: self.simpan(True))],
            "&Edit": [("Undo", "Ctrl+Z", k.undo), ("Redo", "Ctrl+Y", k.redo),
                      ("Cut", "Ctrl+X", k.potong), ("Copy", "Ctrl+C", k.salin),
                      ("Paste", "Ctrl+V", k.tempel), ("Putar", "Space", k.putar),
                      ("Hapus", "Del", k.hapus), ("Pilih semua", "Ctrl+A", k.semua)],
            "&Simulasi": [("▶ Simulasi", "F5", self.jalankan)],
        }
        aksi_menu = {}
        for judul, isi in menu.items():
            m = self.menuBar().addMenu(judul)
            for label, tombol, fungsi in isi:
                a = QAction(label, self)
                a.setShortcut(QKeySequence(tombol))
                a.triggered.connect(lambda _, f=fungsi: f())
                m.addAction(a)
                aksi_menu[label] = a
        edit = next(a.menu() for a in self.menuBar().actions() if a.text() == "&Edit")
        edit.addSeparator()
        for label, tombol, fungsi in (
                ("Zoom in", ["Ctrl++", "Ctrl+="], lambda: k.atur_zoom(k.zoom * 1.2)),
                ("Zoom out", ["Ctrl+-"], lambda: k.atur_zoom(k.zoom / 1.2)),
                ("Zoom 100%", ["Ctrl+0"], lambda: k.atur_zoom(1.0))):
            a = QAction(label, self)
            a.setShortcuts([QKeySequence(t) for t in tombol])
            a.triggered.connect(lambda _, f=fungsi: f())
            edit.addAction(a)
        self.menuBar().addAction("&Tentang", self.tentang)
        # lanjutan toolbar (satu baris): Undo, Redo, pengaturan, Simulasi
        alat.addSeparator()
        alat.addAction(aksi_menu["Undo"])
        alat.addAction(aksi_menu["Redo"])
        alat.addSeparator()
        self.isian = []
        for label, v in (("Lama transient (s)", "5m"), ("Awal AC (Hz)", "10"), ("Akhir AC (Hz)", "1meg")):
            alat.addWidget(QLabel(f" {label}: "))
            e = QLineEdit(v)
            e.setMaximumWidth(70)
            alat.addWidget(e)
            self.isian.append(e)
        alat.addSeparator()
        alat.addAction(aksi_menu["▶ Simulasi"])
        self.statusBar().showMessage(
            "Shift+klik / tarik kotak: pilih banyak | Spasi: putar | Del: hapus | 2x klik: ubah nilai | Esc: kembali ke Pilih | F5: simulasi | Ctrl+scroll: zoom")
        self.tersimpan = k.keadaan()
        esc = QAction(self)
        esc.setShortcut(QKeySequence("Esc"))
        esc.triggered.connect(lambda: self.aksi["PILIH"].trigger())
        self.addAction(esc)

    def tentang(self):
        QMessageBox.about(self, "Tentang ASG-Sim", """
<h2>ASG-Sim</h2>
<p>Aplikasi simulasi rangkaian elektronika, terutama untuk
<b>filter</b> dan <b>penguat audio</b>.</p>
<p>Rakit skematik sendiri, lalu lihat tegangan DC (volt meter),
grafik transient, serta magnitudo dan phase (AC analisis).</p>
<p>Dibuat oleh <b>M Ali Muhsinin</b><br>
menggunakan bahasa pemrograman <b>Python</b>.</p>
<p><small>Antarmuka: PySide6 &middot; Grafik: Matplotlib &middot; Mesin simulasi: ngspice</small></p>
""")

    def boleh_buang(self):
        if self.kanvas.keadaan() == self.tersimpan:
            return True
        return QMessageBox.question(self, "ASG-Sim",
            "Perubahan belum disimpan. Lanjutkan tanpa menyimpan?") == QMessageBox.Yes

    def closeEvent(self, e):
        e.accept() if self.boleh_buang() else e.ignore()

    def ganti(self, kode):
        self.kanvas.alat, self.kanvas.awal, self.kanvas.pilih = kode, None, []
        self.kanvas.setFocus()

    def kosongkan(self):
        if not self.boleh_buang():
            return
        k = self.kanvas
        k.rekam()
        k.komp, k.kabel, k.pilih, k.awal = [], [], [], None
        k.update()
        self.berkas, self.tersimpan = None, k.keadaan()
        self.setWindowTitle("ASG-Sim")

    def simpan(self, sebagai=False):
        f = self.berkas
        if sebagai or not f:
            f, _ = QFileDialog.getSaveFileName(self, "Simpan", f or "rangkaian.json", "JSON (*.json)")
            if not f:
                return
            f = f if f.endswith(".json") else f + ".json"
        try:
            Path(f).write_text(self.kanvas.keadaan())
        except OSError as err:
            QMessageBox.warning(self, "Gagal menyimpan", str(err))
            return
        self.berkas, self.tersimpan = f, self.kanvas.keadaan()
        self.setWindowTitle(f"ASG-Sim - {Path(f).name}")

    def buka(self):
        if not self.boleh_buang():
            return
        f, _ = QFileDialog.getOpenFileName(self, "Buka", "", "JSON (*.json)")
        if not f:
            return
        try:
            self.kanvas.muat(Path(f).read_text())
        except (OSError, ValueError, KeyError, TypeError) as err:
            QMessageBox.warning(self, "Gagal membuka", str(err))
            return
        self.kanvas.undo_.clear()
        self.kanvas.redo_.clear()
        self.berkas, self.tersimpan = f, self.kanvas.keadaan()
        self.setWindowTitle(f"ASG-Sim - {Path(f).name}")

    def pilih_analisis(self):
        """Pop-up setiap simulasi; pilihan terakhir diingat."""
        simpanan = QSettings("ASG", "ASG-Sim")
        d = QDialog(self)
        d.setWindowTitle("Pilih analisis")
        d.setMinimumWidth(260)
        tata = QVBoxLayout(d)
        cek = {}
        for kunci, label in (("volt", "Volt Meter (tegangan DC di probe)"), ("transient", "Transient"), ("ac", "AC Analisis (magnitudo dan phase)")):
            cek[kunci] = QCheckBox(label)
            cek[kunci].setChecked(simpanan.value(f"analisis/{kunci}", True, type=bool))
            tata.addWidget(cek[kunci])
        tombol = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        tombol.accepted.connect(d.accept)
        tombol.rejected.connect(d.reject)
        tata.addWidget(tombol)
        ok = tombol.button(QDialogButtonBox.Ok)
        ok.setDefault(True)

        def periksa():  # minimal satu harus dicentang
            ok.setEnabled(any(c.isChecked() for c in cek.values()))
        for c in cek.values():
            c.toggled.connect(periksa)
        periksa()
        if d.exec() != QDialog.Accepted:
            return None
        for kunci, c in cek.items():
            simpanan.setValue(f"analisis/{kunci}", c.isChecked())
        return cek["ac"].isChecked(), cek["transient"].isChecked(), cek["volt"].isChecked()

    def jalankan(self):
        pilihan = self.pilih_analisis()
        if pilihan is None:
            return
        try:
            nama, ac, tr, ukur = simulasi(self.kanvas.komp, self.kanvas.kabel,
                                    *[e.text() for e in self.isian], *pilihan)
        except Exception as err:
            QMessageBox.warning(self, "Simulasi", str(err))
            return
        self.kanvas.ukur = ukur
        self.kanvas.update()
        if (ac is not None or tr is not None) and not any(map(self.kanvas.di_grafik, nama)):
            self.statusBar().showMessage("Semua probe diset (V saja). Klik 2x probe untuk menampilkan grafik.", 8000)
        elif ac is not None or tr is not None:
            Grafik(self, nama, ac, tr).show()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    j = Jendela()
    j.show()
    sys.exit(app.exec())

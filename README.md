# ASG-Sim

**ASG-Sim** adalah aplikasi desktop editor skematik dan simulator rangkaian elektronik ringan berbasis Python (`PySide6` & `Matplotlib`) yang terintegrasi dengan **ngspice** untuk melakukan analisis **AC** (Gain & Fasa / Bode Plot) serta **Transient** (domain waktu).

<img width="1366" height="768" alt="Screenshot_20261230_185955" src="https://github.com/user-attachments/assets/e5c0df03-e23e-43a2-9b62-bca4c775b938" />


## Fitur Utama

* **Editor Skematik Interaktif**
  * Berbasis *grid* (kelipatan 20 piksel) untuk penempatan komponen dan penarikan kabel siku (ortogonal) yang rapi.
  * Mendukung seleksi banyak komponen (*Shift + Klik* atau tarik kotak blok).
  * Fitur lengkap: *Undo/Redo*, *Cut/Copy/Paste*, rotasi komponen/blok, serta simpan/buka proyek dalam format `.json`.
  * Konversi otomatis satuan teknik (koma menjadi titik, serta huruf `M` besar dikenali sebagai `meg`/mega agar sesuai standar SPICE).
* **Integrasi Simulasi ngspice**
  * **AC Analysis:** Menampilkan kurva *Gain* ($\text{dB}$) dan *Fasa* ($^\circ$) pada skala logaritmik frekuensi.
  * **Transient Analysis:** Menampilkan bentuk gelombang tegangan ($\text{V}$) terhadap waktu ($\text{s}$).
  * Konfigurasi rentang frekuensi AC dan durasi *transient* langsung dari *toolbar*.
* **Grafik & Kursor Interaktif**
  * Dilengkapi navigasi *zoom/pan* bawaan Matplotlib.
  * **Kursor pembaca nilai:** Klik atau geser mouse pada grafik, atau gunakan tombol panah keyboard ($\leftarrow/\rightarrow$ untuk geser, *Shift* untuk langkah cepat, $\uparrow/\downarrow$ untuk berpindah antara grafik AC dan Transient).
  * **Ekspor Hasil:** Simpan grafik sebagai gambar (`.png`, `.pdf`, `.svg`) dan ekspor data simulasi ke file `.csv` (`ac.csv` dan `transient.csv`).

---

## Komponen yang Didukung

| Komponen | Awalan | Keterangan / Nilai Default |
| :--- | :---: | :--- |
| **Resistor** | `R` | Default `1.6k` |
| **Kapasitor** | `C` | Default `100n` |
| **Elko (Kapasitor Polar)** | `CE` | Default `10u` |
| **Induktor / Lilitan** | `L` | Default `10m` |
| **Dioda** | `D` | Model bawaan: `1N4148` (default) dan `1N4007` |
| **Sumber Tegangan DC** | `V` | Default `12` (Volt) |
| **Sumber Tegangan AC** | `VS` | Format: `<Amplitudo> <Frekuensi>`, default `1 1k` |
| **Op-Amp** | `U` | Model *subcircuit* internal dengan batas *rail* tegangan $\pm V_s$ (default `12` V) |
| **Ground** | `GND` | Node referensi `0` (wajib ada untuk simulasi) |
| **Probe** | `P` | Titik pengukuran tegangan (minimal satu untuk simulasi) |

---

## Prasyarat & Instalasi

### 1. Pasang `ngspice`

Pastikan `ngspice` sudah terpasang dan dapat diakses melalui terminal (`PATH`).

* **Ubuntu / Debian:**

  ```bash
  sudo apt update && sudo apt install ngspice
  ```
* **Arch Linux:**

  ```bash
  sudo pacman -S ngspice
  ```
* **Windows / macOS:** Unduh binary resmi `ngspice` atau pasang melalui Homebrew (`brew install ngspice`).

### 2. Pasang Dependensi Python

Disarankan menggunakan Python 3.8 ke atas. Pasang pustaka yang dibutuhkan:

```bash
pip install PySide6 numpy matplotlib
```

### 3. Jalankan Aplikasi

```bash
python nama_file_anda.py
```

*(Sesuaikan `nama_file_anda.py` dengan nama skrip utama di repositori Anda).*

---

## Pintasan Keyboard (Shortcuts)

### Alat & Komponen

| Tombol | Fungsi |
| :---: | :--- |
| `S` / `Esc` | Mode Pilih (*Select*) |
| `W` | Tarik Kabel (*Wire*) |
| `R` | Resistor |
| `C` | Kapasitor |
| `E` | Elko |
| `L` | Lilitan (Induktor) |
| `D` | Dioda |
| `V` | Sumber Tegangan DC |
| `A` | Sumber Tegangan AC |
| `O` | Op-Amp |
| `G` | Ground |
| `P` | Probe |

### Aksi Editor & Simulasi

| Tombol | Fungsi |
| :---: | :--- |
| `F5` | Jalankan Simulasi |
| `Space` | Putar komponen / blok terpilih $90^\circ$ |
| `Del` / `Backspace` | Hapus komponen / kabel terpilih |
| `Klik 2x` | Ubah nilai komponen (di mode Pilih) |
| `Shift + Klik` | Tambah / kurangi pilihan komponen |
| `Ctrl + Z` / `Ctrl + Y` | Undo / Redo |
| `Ctrl + X` / `C` / `V` | Cut / Copy / Paste |
| `Ctrl + A` | Pilih semua |
| `Ctrl + N` / `O` / `S` | Baru / Buka / Simpan |

---

## Cara Menggunakan

1. Susun komponen di kanvas menggunakan *toolbar* atau pintasan keyboard.
2. Hubungkan kaki-kaki komponen menggunakan mode **Kabel (`W`)**. Klik kanan atau `Esc` untuk membatalkan tarikan kabel.
3. Pastikan terdapat minimal satu **Ground (`G`)** dan satu **Probe (`P`)** di titik yang ingin diamati.
4. Klik dua kali pada komponen untuk mengubah nilainya.
5. Atur parameter simulasi (lama *transient*, frekuensi awal, dan frekuensi akhir AC) di bagian atas.
6. Tekan **`F5`** atau klik tombol **▶ Simulasi** untuk melihat hasil grafik AC dan Transient.

---

## Lisensi

Proyek ini bersifat *open-source*. Silakan sesuaikan bagian lisensi ini (misalnya [MIT License](LICENSE)) sesuai kebutuhan repositori Anda.

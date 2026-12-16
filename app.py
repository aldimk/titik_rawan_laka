# UC-08 Peta Titik Rawan Laka dan Tindak Lanjut Rekomendasi
# Dashboard Streamlit bertema gelap (pusat pantau). Semua data DATA DUMMY (sintetis), bukan data operasional.
# Jalankan:  python -m streamlit run app.py
import html
import json
import pickle
from pathlib import Path

import altair as alt
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st
from sklearn.metrics import precision_recall_curve

st.set_page_config(page_title="UC-08 Titik Rawan Laka", page_icon="🛣️", layout="wide", initial_sidebar_state="collapsed")
DATA = Path(__file__).parent / "data"

# ---------------- Warna tema
BG, PANEL, GARIS, TEKS, REDUP = "#06101f", "#0b1a2e", "#1a2f4d", "#e8f1ff", "#7f93ad"
CYAN, HIJAU, KUNING, MERAH, ORANYE = "#35c5f0", "#22d38a", "#ffc93c", "#ff4d5e", "#ff8a3d"
STATUS_WARNA = {"selesai": HIJAU, "proses": KUNING, "belum": "#5b6b80"}
# peluang ruas: redup -> terang (satu hue merah)
PELUANG_RAMP = ["#6b2737", "#9e2f43", "#d33b52", "#ff4d5e", "#ff9aa5"]
# choropleth kab/kota: jumlah ruas berisiko (0, 1, 2, 3, 4, 5+), satu hue biru
KAB_RAMP = [(22, 41, 68), (24, 70, 112), (27, 99, 150), (36, 134, 190), (53, 170, 225), (120, 214, 255)]

# ---------------- Label faktor dan saran action plan
LABEL = {
    "laka_bulan_ini": "laka bulan terakhir tinggi", "laka_lag1": "laka 1 bulan lalu tinggi",
    "laka_lag2": "laka 2 bulan lalu tinggi", "laka_rata3": "rata-rata laka 3 bulan tinggi",
    "laka_rata6": "rata-rata laka 6 bulan tinggi", "laka_rata12": "rata-rata laka 12 bulan tinggi",
    "laka_tren12": "tren laka naik", "md_per_laka_12b": "fatalitas (MD per laka) tinggi",
    "porsi_malam": "dominan malam hari", "porsi_pagi": "dominan jam berangkat sekolah",
    "porsi_gelap": "dominan kondisi gelap", "porsi_hujan": "dominan saat hujan",
    "porsi_motor": "dominan sepeda motor", "porsi_angkutan": "dominan angkutan umum/barang",
    "porsi_pelanggaran": "dominan pelanggaran", "porsi_berlubang": "jalan berlubang",
    "rek_12b": "banyak rekomendasi 12 bulan", "lebaran_target": "musim Lebaran",
    "nataru_target": "musim Nataru", "musim_hujan_target": "musim hujan",
    "porsi_dalam_klaster": "berada di titik rawan", "punya_titik_rawan": "berada di titik rawan",
    "jarak_ke_titik_rawan_km": "jarak ke titik rawan",
    "bobot_bulan_ini": "beban korban bulan terakhir tinggi", "bobot_rata3": "rata-rata beban korban 3 bulan tinggi",
    "bobot_rata12": "rata-rata beban korban 12 bulan tinggi", "status_jalan": "status jalan",
    "fungsi_jalan": "fungsi jalan", "geometri_dominan": "geometri jalan",
}
LABEL_FITUR = {
    "laka_bulan_ini": "Laka bulan terakhir", "laka_lag1": "Laka 1 bulan lalu", "laka_lag2": "Laka 2 bulan lalu",
    "laka_rata3": "Rata-rata laka 3 bulan", "laka_rata6": "Rata-rata laka 6 bulan", "laka_rata12": "Rata-rata laka 12 bulan",
    "laka_tren12": "Tren laka 12 bulan", "md_per_laka_12b": "MD per laka 12 bulan",
    "rek_12b": "Rekomendasi 12 bulan", "fisik_selesai": "Program fisik selesai", "program_selesai": "Program non-fisik selesai",
    "bulan_sejak_fisik_selesai": "Bulan sejak fisik selesai", "bulan_sejak_program_selesai": "Bulan sejak program selesai",
    "lebaran_target": "Bulan target Lebaran", "nataru_target": "Bulan target Nataru", "musim_hujan_target": "Bulan target musim hujan",
    "porsi_dalam_klaster": "Porsi laka di titik rawan", "jarak_ke_titik_rawan_km": "Jarak ke titik rawan (km)",
    "punya_titik_rawan": "Ruas punya titik rawan", "bobot_bulan_ini": "Bobot korban bulan terakhir",
    "bobot_rata3": "Rata-rata bobot 3 bulan", "bobot_rata12": "Rata-rata bobot 12 bulan",
}
PORSI = {"malam": "Malam hari", "pagi": "Jam berangkat sekolah", "gelap": "Kondisi gelap", "hujan": "Saat hujan",
         "motor": "Sepeda motor", "angkutan": "Angkutan umum/barang", "pelanggaran": "Pelanggaran", "berlubang": "Jalan berlubang"}
AKSI = {
    "dominan sepeda motor": "Safety Riding / Digital Safety Campaign",
    "dominan angkutan umum/barang": "Ramp Check bersama Stakeholder / Diklat Pengemudi",
    "dominan pelanggaran": "OPSGAB / Kawasan Tertib Lalu Lintas",
    "musim Lebaran": "Pos Pelayanan Terpadu Lebaran", "musim Nataru": "Pos Pelayanan Terpadu NATARU",
    "fatalitas (MD per laka) tinggi": "Pelatihan PPGD",
    "dominan jam berangkat sekolah": "PPKL (Pengajar Peduli Keselamatan LL)",
    "dominan malam hari": "Pemasangan PJU / SMS-WA Blast Titik Rawan",
    "dominan kondisi gelap": "Pemasangan PJU / SMS-WA Blast Titik Rawan",
    "jalan berlubang": "Penambalan jalan berlubang",
    "dominan saat hujan": "Rambu peringatan / Safety Campaign",
}
AKSI_UMUM = "Survey Titik Rawan Laka / MUKL"
RIWAYAT = ("laka_", "bobot_", "rek_", "fisik_", "program_", "bulan_sejak")   # riwayat laka dan tindak lanjut
KALENDER = {"lebaran_target", "nataru_target", "musim_hujan_target"}         # sama untuk semua ruas di bulan target
GEOMETRI_AKSI = {"TIKUNGAN": "Perbaikan geometrik tikungan / rambu peringatan",
                 "TANJAKAN/TURUNAN": "Rambu peringatan / pagar pengaman jalan",
                 "PERSIMPANGAN": "Rekayasa lalu lintas (APILL) di persimpangan"}


def aksi_dari(faktor):
    if faktor in AKSI:
        return AKSI[faktor]
    if faktor.startswith("geometri jalan "):
        return GEOMETRI_AKSI.get(faktor.removeprefix("geometri jalan "))
    return None


# ---------------- Gaya tampilan
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Exo+2:wght@600;700;800&family=Poppins:wght@400;500;600;700&display=swap');
html, body, .stMarkdown, p, div, span, label, td, th {{ font-family: 'Poppins', 'Segoe UI', sans-serif; }}
.stApp {{ background: radial-gradient(1200px 600px at 20% -10%, #0e2240 0%, {BG} 55%) fixed; }}
header[data-testid="stHeader"] {{ display: none; }}
.block-container {{ padding: 0.6rem 1rem 2rem 1rem; max-width: 100%; }}
div[data-testid="stVerticalBlock"] {{ gap: 0.6rem; }}
/* header */
.st-key-kepala_atas {{ background: linear-gradient(90deg,#0a1a31,#0b1f3b); border:1px solid {GARIS}; border-radius:10px; padding: 6px 18px 8px 18px; }}
.st-key-kepala_atas label p {{ color:{REDUP} !important; font-size:.66rem; text-transform:uppercase; letter-spacing:.06em; }}
.t {{ font-family:'Exo 2','Poppins',sans-serif; font-weight:800; font-size:1.65rem; letter-spacing:.06em; color:{TEKS}; line-height:1.05; }}
.s {{ font-family:'Exo 2','Poppins',sans-serif; font-size:.72rem; letter-spacing:.18em; color:{CYAN}; font-weight:600; }}
.w {{ text-align:right; color:{TEKS}; font-weight:600; font-size:.9rem; }} .w small {{ display:block; color:{REDUP}; font-weight:400; font-size:.7rem; }}
.hdr {{ display:flex; align-items:center; justify-content:space-between; background: linear-gradient(90deg,#0a1a31,#0b1f3b);
        border:1px solid {GARIS}; border-radius:10px; padding: 10px 18px; }}
.hdr .t {{ font-family:'Exo 2','Poppins',sans-serif; font-weight:800; font-size:1.75rem; letter-spacing:.06em; color:{TEKS}; line-height:1.05; }}
.hdr .s {{ font-family:'Exo 2','Poppins',sans-serif; font-size:.78rem; letter-spacing:.2em; color:{CYAN}; font-weight:600; }}
.chip {{ white-space:nowrap; display:inline-flex; align-items:center; gap:6px; border:1.5px solid {KUNING}; color:{KUNING}; border-radius: 20px;
         padding: 4px 14px; font-weight:700; font-size:.78rem; letter-spacing:.06em; }}
.chip i {{ width:8px; height:8px; border-radius:50%; background:{KUNING}; display:inline-block; box-shadow:0 0 8px {KUNING}; }}
.hdr .w {{ text-align:right; color:{TEKS}; font-weight:600; font-size:.92rem; }} .hdr .w small {{ display:block; color:{REDUP}; font-weight:400; font-size:.72rem; }}
/* ticker */
.tick {{ display:flex; align-items:center; background:#081527; border:1px solid {GARIS}; border-radius:6px; overflow:hidden; height:28px; }}
.tick b {{ background:{KUNING}; color:#1a1300; font-size:.68rem; letter-spacing:.08em; padding: 0 10px; height:100%; display:flex; align-items:center; white-space:nowrap; }}
.tick b {{ position:relative; z-index:2; }}
.tick .jalur {{ flex:1; overflow:hidden; height:100%; display:flex; align-items:center; }}
.tick .isi {{ white-space:nowrap; animation: geser 70s linear infinite; padding-left: 100%; font-size:.76rem; color:{TEKS}; }}
.tick .isi span {{ margin-right: 38px; }} .tick .isi span::before {{ content:'●'; color:{KUNING}; margin-right:7px; }}
@keyframes geser {{ from {{ transform: translateX(0); }} to {{ transform: translateX(-100%); }} }}
/* panel */
[class*="st-key-pnl"] {{ background: linear-gradient(180deg, #0c1c32 0%, #0a1729 100%); border:1px solid {GARIS}; border-radius:10px;
                        padding: 10px 14px 12px 14px; box-shadow: inset 0 1px 0 rgba(255,255,255,.03); }}
.ph {{ display:flex; justify-content:space-between; align-items:center; border-bottom:1px solid {GARIS}; padding-bottom:7px; margin-bottom:9px; }}
.ph b {{ color:{TEKS}; font-weight:700; font-size:.86rem; letter-spacing:.04em; text-transform:uppercase; }}
.ph b small {{ text-transform:none; color:{REDUP}; font-weight:400; font-size:.72rem; letter-spacing:0; margin-left:6px; }}
.ph span {{ border:1px solid {HIJAU}; color:{HIJAU}; font-size:.6rem; font-weight:700; padding:1px 7px; border-radius:3px; letter-spacing:.06em; }}
.ph span.dum {{ border-color:{KUNING}; color:{KUNING}; }}
.kp {{ display:grid; gap:10px; }}
.k {{ background:#091626; border:1px solid {GARIS}; border-radius:8px; padding: 10px 12px; text-align:center; }}
.k .l {{ font-size:.68rem; color:{REDUP}; font-weight:600; letter-spacing:.03em; }}
.k .v {{ font-family:'Exo 2','Poppins',sans-serif; font-size:2.05rem; font-weight:800; color:{TEKS}; line-height:1.15; }}
.k .d {{ display:inline-block; font-size:.68rem; font-weight:700; padding:1px 8px; border-radius:4px; margin-top:2px; }}
.d.naik {{ background:rgba(255,77,94,.15); color:{MERAH}; }} .d.turun {{ background:rgba(34,211,138,.15); color:{HIJAU}; }}
.d.net {{ background:rgba(127,147,173,.15); color:{REDUP}; }}
.cap {{ color:{REDUP}; font-size:.7rem; margin-top:5px; line-height:1.45; }}
.lst {{ max-height: 470px; overflow-y:auto; padding-right:4px; }}
.row {{ display:grid; grid-template-columns: 34px 1fr 108px; gap:8px; align-items:center; padding:7px 2px; border-bottom:1px solid #12243b; }}
.rk {{ font-size:.66rem; font-weight:800; text-align:center; border-radius:4px; padding:3px 0; color:#fff; }}
.nm {{ font-size:.78rem; color:{TEKS}; font-weight:600; line-height:1.25; }} .nm small {{ display:block; color:{REDUP}; font-weight:400; font-size:.66rem; }}
.pb {{ text-align:right; font-size:.8rem; font-weight:700; color:{TEKS}; }}
.bar {{ display:block; height:6px; border-radius:3px; background:#13263f; margin-top:4px; }} .bar i {{ display:block; height:6px; border-radius:3px; }}
table.t {{ width:100%; border-collapse:collapse; font-size:.76rem; }}
table.t th {{ color:{REDUP}; font-weight:500; font-size:.68rem; text-align:left; padding:5px 6px; border-bottom:1px solid {GARIS}; }}
table.t td {{ color:{TEKS}; padding:6px 6px; border-bottom:1px solid #12243b; }}
table.t td.r, table.t th.r {{ text-align:right; }} table.t .sub {{ color:{REDUP}; font-size:.66rem; }}
.pos {{ color:{HIJAU}; font-weight:700; }} .neg {{ color:{MERAH}; font-weight:700; }}
.big3 {{ display:grid; grid-template-columns: repeat(3,1fr); text-align:center; }}
.big3 div {{ border-right:1px solid {GARIS}; }} .big3 div:last-child {{ border-right:none; }}
.big3 b {{ display:block; font-family:'Exo 2','Poppins',sans-serif; font-size:2.1rem; font-weight:800; line-height:1.1; }} .big3 small {{ color:{REDUP}; font-size:.68rem; }}
.det h3 {{ margin:0; font-size:1.12rem; color:{TEKS}; font-weight:700; }}
.st5 {{ display:grid; grid-template-columns: repeat(5,1fr); gap:8px; margin:10px 0; }}
.st5 div {{ background:#091626; border:1px solid {GARIS}; border-radius:8px; padding:7px 10px; font-size:.66rem; color:{REDUP}; }}
.st5 b {{ display:block; font-family:'Exo 2','Poppins',sans-serif; font-size:1.35rem; color:{TEKS}; }}
.tg {{ display:inline-block; font-size:.66rem; padding:2px 8px; border-radius:10px; margin:3px 4px 3px 0; background:#13263f; color:#b9c8da; }}
.tg.hot {{ background:rgba(255,77,94,.16); color:#ff8a95; }} .tg.ok {{ background:rgba(34,211,138,.15); color:{HIJAU}; }}
.tg.pr {{ background:rgba(255,201,60,.15); color:{KUNING}; }}
.box {{ background:#091626; border:1px solid {GARIS}; border-radius:8px; padding:8px 11px; font-size:.74rem; color:#c9d6e6; margin: 6px 0; }}
.rek {{ background:#091626; border:1px solid {GARIS}; border-top:3px solid {KUNING}; border-radius:8px; padding:8px 11px; font-size:.73rem; color:#c9d6e6; height:100%; }}
.rek .h {{ font-size:.62rem; color:{REDUP}; letter-spacing:.06em; font-weight:700; }}
.rek .ap {{ color:{TEKS}; font-weight:700; font-size:.8rem; margin:2px 0 1px; }}
.rek .it {{ border-top:1px dashed {GARIS}; padding-top:6px; margin-top:6px; }}
.dot {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin:0 4px 0 10px; vertical-align:-1px; }}
[data-testid="stExpander"] {{ background:{PANEL}; border:1px solid {GARIS}; border-radius:10px; }}
</style>
""", unsafe_allow_html=True)


# gaya peta dasar kosong (hanya latar navy): tidak memuat peta dasar dari luar
GAYA_KOSONG = "data:application/json;charset=utf-8," + __import__("urllib.parse").parse.quote(json.dumps(
    {"version": 8, "sources": {}, "layers": [{"id": "latar", "type": "background", "paint": {"background-color": "#0a1729"}}]}))


def rb(x):
    return f"{int(round(x)):,}".replace(",", ".")


def koma(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


def kepala(no, judul, ket="", tanda="DUMMY"):
    kelas = "dum" if tanda == "DUMMY" else ""
    st.markdown(f'<div class="ph"><b>{no}. {judul}<small>{ket}</small></b><span class="{kelas}">{tanda}</span></div>',
                unsafe_allow_html=True)


def catatan(teks):
    st.markdown(f'<div class="cap">{teks}</div>', unsafe_allow_html=True)


def delta(kini, lalu, buruk_naik=True):
    if not lalu:
        return '<span class="d net">–</span>'
    r = (kini - lalu) / lalu
    naik = r > 0
    kls = ("naik" if naik else "turun") if buruk_naik else ("turun" if naik else "naik")
    return f'<span class="d {kls}">{"▲" if naik else "▼"} {koma(abs(r) * 100, 1)}% vs 2025</span>'


def warna_peluang(p):
    return PELUANG_RAMP[int(np.searchsorted(BATAS, p))]


def hex_rgb(h, a=255):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [a]


# ---------------- Muat data dan model
@st.cache_data
def muat_data():
    ruas = pd.read_csv(DATA / "ruas.csv")
    skor = pd.read_csv(DATA / "fitur_skoring.csv")
    titik = pd.read_csv(DATA / "titik_rawan.csv")
    tl = pd.read_csv(DATA / "tindak_lanjut.csv", parse_dates=["tgl_rekomendasi", "tgl_selesai"])
    pred_test = pd.read_csv(DATA / "prediksi_test.csv")
    penting = pd.read_csv(DATA / "fitur_penting.csv")
    metrik = json.loads((DATA / "metrik.json").read_text(encoding="utf-8"))
    geo = json.loads((DATA / "kabkota.geojson").read_text(encoding="utf-8"))
    ruas_kab = pd.read_csv(DATA / "ruas_kab.csv", dtype={"kode_kab": str})
    return ruas, skor, titik, tl, pred_test, penting, metrik, geo, ruas_kab


@st.cache_resource
def muat_model():
    with open(DATA / "model_tugasA.pkl", "rb") as f:
        return pickle.load(f)


def nama_dasar(f, cat):
    f = f.split("__", 1)[-1].replace("missingindicator_", "")
    for c in cat:
        if f.startswith(c + "_"):
            return c
    for akhir in ["_3b", "_12b"]:
        if f.endswith(akhir) and not f.startswith(("md_per", "rek_")):
            return f[: -len(akhir)]
    return f


def kalibrasi(p, kal):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1 / (1 + np.exp(-(kal["A"] * np.log(p / (1 - p)) + kal["B"])))


@st.cache_data
def prediksi(_model, skor, num, cat, kal):
    """Peluang beban korban > BKA pada Jan 2027 + 3 faktor pendorong (kontribusi koefisien x nilai terstandar)."""
    X = skor[num + cat]
    hasil = skor[["kode_ruas"]].copy()
    hasil["skor_mentah"] = _model.predict_proba(X)[:, 1]
    hasil["prob"] = kalibrasi(hasil["skor_mentah"].to_numpy(), kal)
    hasil["risiko_tinggi"] = hasil["prob"] >= kal["ambang_peluang"]
    est = _model.named_steps["model"]
    if hasattr(est, "coef_"):
        pra = _model.named_steps["pra"]
        Z = pra.transform(X)
        Z = Z.toarray() if hasattr(Z, "toarray") else Z
        kontrib = pd.DataFrame(Z * est.coef_[0], columns=[nama_dasar(f, cat) for f in pra.get_feature_names_out()])
        kontrib = kontrib.T.groupby(level=0).sum().T.drop(columns=["nama_kanwil", "bulan_target"], errors="ignore")
        faktor, aksi, riwayat = [], [], []
        for i, baris in kontrib.iterrows():
            urut = baris[baris > 0].sort_values(ascending=False).index
            # alasan = faktor kondisi yang bisa ditindak; riwayat laka dan kalender bulan target dipisah
            kondisi = [t for t in urut if not (t.startswith(RIWAYAT) or t in KALENDER)]
            positif = list(dict.fromkeys(f"{LABEL[t]} {skor.at[i, t]}" if t in cat else LABEL.get(t, t) for t in kondisi))
            faktor.append(", ".join(positif[:3]) or "tidak ada faktor kondisi yang menonjol")
            aksi.append(next((a for a in map(aksi_dari, positif) if a), AKSI_UMUM))
            riwayat.append(any(t.startswith(RIWAYAT) for t in urut[:3]))
        hasil["faktor"], hasil["aksi"], hasil["riwayat_naik"] = faktor, aksi, riwayat
    else:
        hasil["faktor"], hasil["aksi"], hasil["riwayat_naik"] = "", AKSI_UMUM, False
    return hasil


ruas, skor, titik, tl, pred_test, penting, metrik, GEO, ruas_kab = muat_data()
model = muat_model()
NUM, CAT = metrik["fitur"]["num"], metrik["fitur"]["cat"]
pemenang = metrik["model_terpilih"]
KAL, TGT = metrik["kalibrasi"], metrik["target"]
AMBANG = KAL["ambang_peluang"]
pred = prediksi(model, skor, NUM, CAT, KAL).merge(ruas, on="kode_ruas", how="left")
pred = pred.merge(skor.drop(columns=["nama_kanwil"]), on="kode_ruas", how="left").merge(ruas_kab, on="kode_ruas", how="left")
pred["peringkat_nasional"] = pred["prob"].rank(ascending=False, method="first").astype(int)
pred["peringkat_kanwil"] = pred.groupby("nama_kanwil")["prob"].rank(ascending=False, method="first").astype(int)
BATAS = np.quantile(pred["prob"], [0.5, 0.8, 0.9, 0.97])
RATA_NAS = {k: pred[f"porsi_{k}_12b"].mean() for k in PORSI}
tl["status"] = tl["status"].fillna("belum")
KANWIL = sorted(ruas["nama_kanwil"].dropna().unique())
uji = pd.DataFrame(metrik["test"]).set_index("model")

# ================================================================ HEADER (judul + filter dalam satu baris) + TICKER
TINGGI_C, TINGGI_D, TINGGI_E = 560, 560, 420   # tinggi panel per baris (piksel) supaya rata
with st.container(key="kepala_atas"):
    h1, h2, h3, h4, h5 = st.columns([3.6, 2.1, 2.0, 1.9, 1.5], vertical_alignment="center")
    h1.markdown('<div class="t">PETA TITIK RAWAN LAKA</div><div class="s">UC-08 · SISTEM KECERDASAN BUATAN · PRIORITAS RUAS JANUARI 2027</div>',
                unsafe_allow_html=True)
    h2.markdown('<div class="chip"><i></i>DATA DUMMY</div>', unsafe_allow_html=True)
    pilih = h3.selectbox("Kantor wilayah", ["NASIONAL"] + KANWIL,
                         format_func=lambda x: "Semua kanwil (nasional)" if x == "NASIONAL" else x.replace("WILAYAH ", "").title())
    nasional = pilih == "NASIONAL"
    k = h4.slider("Ruas prioritas (Top-K)", 5, 60, 30 if nasional else 10, step=5)
    h5.markdown(f'<div class="w">Prediksi Januari 2027<small>Data lengkap s.d. {metrik["tanggal_tarik_data"][:10]}</small></div>',
                unsafe_allow_html=True)

p = pred if nasional else pred[pred["nama_kanwil"] == pilih]
t = titik if nasional else titik[titik["nama_kanwil"] == pilih]
item = tl if nasional else tl[tl["nama_kanwil"] == pilih]
kol_rank = "peringkat_nasional" if nasional else "peringkat_kanwil"
top = p.sort_values("prob", ascending=False).head(k)
nama_wil = "Nasional" if nasional else pilih.replace("WILAYAH ", "").title()
berita = "".join(f"<span>P{int(getattr(r, kol_rank))} {html.escape(r.nama_ruas)} ({html.escape(str(r.kab_kota).title())}) · peluang {r.prob:.0%} · "
                 f"saran: {html.escape(r.aksi)}</span>" for r in top.head(6).itertuples())
st.markdown(f'<div class="tick"><b>INFO PRIORITAS · {nama_wil.upper()}</b><div class="jalur"><div class="isi">{berita}</div></div>'
            f'<b style="background:#0e2240;color:{REDUP};font-weight:500">{len(p)} ruas · {len(t)} titik rawan · BKA {koma(TGT["BKA"])}</b></div>',
            unsafe_allow_html=True)

# ================================================================ BARIS 1: RINGKASAN
with st.container(key="pnl_ringkas"):
    kepala(1, "Ringkasan", f"cakupan {nama_wil.lower()} · alur: titik rawan → prediksi → tindak lanjut → evaluasi")
    sel = [("TITIK RAWAN (DBSCAN)", f"{len(t)}", f'<span class="d net">{int(t["jumlah_ruas"].sum()) if len(t) else 0} ruas terlibat</span>', CYAN),
           ("RUAS BERISIKO JAN 2027", f"{int(p['risiko_tinggi'].sum())}", f'<span class="d naik">dari {len(p)} ruas</span>', MERAH),
           ("KECELAKAAN 2026", rb(p["laka_2026"].sum()), delta(p["laka_2026"].sum(), p["laka_2025"].sum()), TEKS),
           ("KORBAN MD 2026", rb(p["md_2026"].sum()), delta(p["md_2026"].sum(), p["md_2025"].sum()), KUNING),
           ("BOBOT KORBAN 2026", rb(p["bobot_2026"].sum()), delta(p["bobot_2026"].sum(), p["bobot_2025"].sum()), TEKS),
       ("TINDAK LANJUT SELESAI", f"{(item['status'] == 'selesai').mean():.0%}" if len(item) else "–", f'<span class="d net">{rb(len(item))} item</span>', HIJAU)]
    st.markdown('<div class="kp" style="grid-template-columns:repeat(6,1fr)">' + "".join(
        f'<div class="k"><div class="l">{a}</div><div class="v" style="color:{w}">{b}</div>{c}</div>' for a, b, c, w in sel)
        + "</div>", unsafe_allow_html=True)
    catatan(f"Bobot korban = 10·MD + 5·LB + 1·LR per korban (adaptasi pedoman blackspot Korlantas). "
            f"Perkiraan jumlah ruas yang benar-benar melewati BKA Jan 2027: <b style='color:{TEKS}'>{p['prob'].sum():.0f}</b> ruas.")

# ================================================================ BARIS 2: KLASTER (peta + daftar titik rawan) dan PREDIKSI
c1, c2, c3 = st.columns([5.0, 2.6, 4.4])
with c1:
    with st.container(key="pnl_peta", height=TINGGI_C, border=False):
        kepala(2, "Peta titik rawan dan risiko ruas", "klik titik merah untuk melihat detail di panel 6")
        semua = st.toggle(f"Tampilkan semua {len(p)} ruas", value=False)
        risk_kab = p[p["risiko_tinggi"]].groupby("kode_kab").size()
        bobot_kab = p.groupby("kode_kab")["bobot_2026"].sum()
        kab_ada = set(p["kode_kab"])
        fitur = []
        for f in GEO["features"]:
            kk = f["properties"]["kode_kab"]
            if not nasional and kk not in kab_ada:
                warna = [14, 27, 45, 255]
            else:
                n = int(risk_kab.get(kk, 0))
                warna = list(KAB_RAMP[min(n, 5)]) + [235 if n else 255]
            fitur.append({"type": "Feature", "geometry": f["geometry"],
                          "properties": {"warna": warna,
                                         "info": f"<b>{html.escape(f['properties']['nama'])}</b><br>Ruas berisiko Jan 2027: "
                                                 f"{int(risk_kab.get(kk, 0))}<br>Bobot korban 2026: {rb(bobot_kab.get(kk, 0))}"}})
        if nasional:
            pandang = pdk.ViewState(latitude=-2.2, longitude=118.0, zoom=3.55)
        else:
            lebar = max(p["lon"].max() - p["lon"].min(), (p["lat"].max() - p["lat"].min()) * 1.6, 0.5)
            pandang = pdk.ViewState(latitude=p["lat"].median(), longitude=p["lon"].median(), zoom=float(np.clip(np.log2(360 / lebar) - 0.9, 4, 10)))
        MPP = 156543.03 * np.cos(np.radians(pandang.latitude)) / 2 ** (pandang.zoom + 1)   # meter per piksel pada zoom awal
        lap_kab = pdk.Layer("GeoJsonLayer", {"type": "FeatureCollection", "features": fitur}, id="kab", pickable=True,
                            stroked=True, filled=True, get_fill_color="properties.warna", get_line_color=[88, 128, 176, 255],
                            line_width_min_pixels=0.7)
        dt = t.assign(info=[f"<b>Titik rawan #{r.id_klaster}</b><br>{html.escape(str(r.ruas_utama))}<br>{html.escape(str(r.kab_kota))}"
                            f"<br>Laka {rb(r.jumlah_laka)} · MD {rb(r.korban_md)} · bobot {rb(r.total_bobot)}" for r in t.itertuples()],
                      rad=3 + np.sqrt(t["jumlah_laka"]) / 4.5)
        lap_titik = pdk.Layer("ScatterplotLayer", dt, id="titik", get_position=["pusat_lon", "pusat_lat"], get_radius=f"rad * {MPP:.1f}",
                              radius_min_pixels=2, radius_max_pixels=32, get_fill_color=[255, 201, 60, 0], get_line_color=[255, 201, 60, 255],
                              stroked=True, line_width_min_pixels=2, pickable=True)
        tampil = (p if semua else top).copy()
        tampil["besar"] = tampil["kode_ruas"].isin(top["kode_ruas"])
        tampil["rad"] = np.where(tampil["besar"], 4.5, 2.4)
        tampil["warna"] = [hex_rgb(MERAH if b else "#c98a92", 255 if b else 200) for b in tampil["besar"]]
        tampil["info"] = [f"<b>#{int(getattr(r, kol_rank))} {html.escape(r.nama_ruas)}</b><br>{r.kode_ruas} · {html.escape(str(r.kab_kota))}"
                          f"<br>Peluang bobot &gt; BKA: {r.prob:.0%}<br>Saran: {html.escape(r.aksi)}" for r in tampil.itertuples()]
        lap_ruas = pdk.Layer("ScatterplotLayer", tampil[["kode_ruas", "lon", "lat", "rad", "warna", "info"]], id="ruas",
                             get_position=["lon", "lat"], get_radius=f"rad * {MPP:.1f}", radius_min_pixels=1.5, radius_max_pixels=14, get_fill_color="warna",
                             get_line_color=[255, 255, 255, 255], stroked=True, line_width_min_pixels=1.2, pickable=True,
                             auto_highlight=True, highlight_color=[255, 255, 255, 120])
        deck = pdk.Deck(layers=[lap_kab, lap_titik, lap_ruas], initial_view_state=pandang, map_style=GAYA_KOSONG,
                        tooltip={"html": "{info}", "style": {"backgroundColor": "#0b1a2e", "color": TEKS, "fontSize": "12px",
                                                              "border": f"1px solid {GARIS}", "borderRadius": "6px"}})
        acara = st.pydeck_chart(deck, height=TINGGI_C - 128, on_select="rerun", selection_mode="single-object", key=f"peta_{pilih}")
        st.markdown('<div class="cap">' + "".join(f'<span class="dot" style="background:rgb{tuple(c)};margin-left:{0 if i == 0 else 2}px;border-radius:2px"></span>'
                                              for i, c in enumerate(KAB_RAMP[1:]))
                    + f' kab/kota: 1 → 5+ ruas berisiko <span class="dot" style="border:2px solid {KUNING}"></span>titik rawan (ukuran = jumlah laka)'
                      f' <span class="dot" style="background:{MERAH};border:1px solid #fff"></span>Top-{k} ruas prioritas'
                      ' · koordinat di dalam kab/kota yang benar, tidak tepat di geometri jalan</div>', unsafe_allow_html=True)
with c2:
    with st.container(key="pnl_titik", height=TINGGI_C, border=False):
        kepala(3, "Titik rawan (DBSCAN)", f"{len(t)} klaster · urut bobot korban")
        dt = t.sort_values("total_bobot", ascending=False)
        maks = titik["total_bobot"].max()
        st.markdown(f'<div class="lst" style="max-height:{TINGGI_C - 110}px"><table class="t"><tr><th>ID</th><th>Ruas utama</th><th class="r">Laka</th>'
                    '<th class="r">MD</th><th class="r">Bobot</th></tr>' + "".join(
                        f'<tr><td style="color:{KUNING};font-weight:700">#{r.id_klaster}</td><td>{html.escape(str(r.ruas_utama))}'
                        f'<div class="sub">{html.escape(str(r.kab_kota).title())}</div></td><td class="r">{rb(r.jumlah_laka)}</td>'
                        f'<td class="r">{rb(r.korban_md)}</td><td class="r"><b>{rb(r.total_bobot)}</b>'
                        f'<span class="bar"><i style="width:{100 * r.total_bobot / maks:.0f}%;background:{KUNING}"></i></span></td></tr>'
                        for r in dt.itertuples()) + "</table></div>", unsafe_allow_html=True)
        catatan("Titik rawan = klaster DBSCAN (haversine) dari kejadian laka periode latih.")
with c3:
    with st.container(key="pnl_prior", height=TINGGI_C, border=False):
        kepala(4, "Prediksi: prioritas ruas Jan 2027", f"Top-{k} · {nama_wil.lower()} · klik judul kolom untuk mengurutkan")
        tabel_p = top[[kol_rank, "nama_ruas", "prob", "faktor", "aksi", "kab_kota", "bobot_2026"]].rename(columns={
            kol_rank: "P", "nama_ruas": "Ruas", "prob": "Peluang", "faktor": "Alasan (faktor kondisi)",
            "aksi": "Saran action plan", "kab_kota": "Kab/kota", "bobot_2026": "Bobot 2026"})
        tabel_p["Kab/kota"] = tabel_p["Kab/kota"].str.title()
        st.dataframe(tabel_p, hide_index=True, width="stretch", height=TINGGI_C - 150,
                     column_config={"P": st.column_config.NumberColumn(width="small"),
                                    "Ruas": st.column_config.TextColumn(width="medium", pinned=True),
                                    "Peluang": st.column_config.ProgressColumn(format="%.2f", min_value=0, max_value=1, width="small"),
                                    "Bobot 2026": st.column_config.NumberColumn(format="%d", width="small"),
                                    "Alasan (faktor kondisi)": st.column_config.TextColumn(width="large", help="Faktor kondisi dengan kontribusi model terbesar, di luar riwayat laka"),
                                    "Saran action plan": st.column_config.TextColumn(width="medium")})
        unduh = top[[kol_rank, "kode_ruas", "nama_ruas", "nama_kanwil", "kab_kota", "prob", "bobot_2026", "laka_2026", "faktor", "aksi"]]
        st.download_button("Unduh daftar prioritas (CSV)", unduh.to_csv(index=False), width="stretch",
                           file_name=f"prioritas_jan2027_{nama_wil.lower().replace(' ', '_')}.csv", mime="text/csv")

# ================================================================ BARIS 3: FAKTOR, DETAIL + REKOMENDASI, MONITORING
pilihan_peta = (acara.selection.get("objects", {}).get("ruas") or []) if acara is not None and hasattr(acara, "selection") else []
urutan = p.sort_values("prob", ascending=False)
opsi = urutan["kode_ruas"].tolist()
label_opsi = dict(zip(urutan["kode_ruas"], "#" + urutan[kol_rank].astype(str) + " · " + urutan["kode_ruas"] + " · " + urutan["nama_ruas"]))
if pilihan_peta:   # klik di peta hanya dipakai kalau berbeda dari klik sebelumnya, supaya pilihan di daftar tidak tertimpa
    klik = pilihan_peta[0]["kode_ruas"]
    if st.session_state.get(f"klik_{pilih}") != klik and klik in opsi:
        st.session_state[f"klik_{pilih}"] = klik
        st.session_state[f"ruas_{pilih}"] = klik
c1, c2, c3 = st.columns([2.9, 6.6, 2.5])
with c1:
    with st.container(key="pnl_faktor", height=TINGGI_D, border=False):
        kepala(5, "Faktor risiko model", "odds ratio Logistic Regression")
        d = penting[(penting["model"] == "logreg") & ~penting["fitur"].str.contains("nama_kanwil_|missingindicator_|bulan_target")].copy()
        d = d.reindex(d["nilai"].abs().sort_values(ascending=False).index).head(12)

        def label_fitur(f):
            for c in CAT:
                if f.startswith(c + "_"):
                    return f"{c.replace('_dominan', '').replace('_', ' ').capitalize()}: {f[len(c) + 1:].title()}"
            for kunci, nama in PORSI.items():
                if f.startswith(f"porsi_{kunci}_"):
                    return f"Porsi {nama.lower()} {f.rsplit('_', 1)[1].replace('b', ' bln')}"
            return LABEL_FITUR.get(f, f)

        d["faktor"] = d["fitur"].map(label_fitur)
        d["OR"] = np.exp(d["nilai"])
        d["arah"] = np.where(d["OR"] >= 1, "menaikkan risiko", "menurunkan risiko")
        d["teks"] = "×" + d["OR"].map(lambda v: koma(v))
        urut = d.sort_values("OR", ascending=False)["faktor"].tolist()
        skala = alt.Scale(domain=["menaikkan risiko", "menurunkan risiko"], range=[ORANYE, CYAN])
        y = alt.Y("faktor:N", sort=urut, title=None, axis=alt.Axis(labelLimit=190, labelFontSize=10.5, labelColor="#c9d6e6"))
        x = alt.X("OR:Q", scale=alt.Scale(type="log", domain=[0.75, 1.75]), title="odds ratio (skala log)",
                  axis=alt.Axis(values=[0.75, 1, 1.25, 1.5, 1.75], gridColor="#13263f", labelColor=REDUP, titleColor=REDUP))
        garis = alt.Chart(d).mark_rule(strokeWidth=2).encode(y=y, x=x, x2=alt.datum(1), color=alt.Color("arah:N", scale=skala, legend=None))
        bulat = alt.Chart(d).mark_circle(size=80, opacity=1).encode(
            y=y, x=x, color=alt.Color("arah:N", scale=skala, legend=alt.Legend(orient="top", title=None, labelColor="#c9d6e6")),
            tooltip=[alt.Tooltip("faktor", title="Faktor"), alt.Tooltip("OR:Q", title="Odds ratio", format=".2f")])
        satu = alt.Chart(pd.DataFrame({"x": [1]})).mark_rule(color="#3d5675", strokeDash=[3, 3]).encode(x="x:Q")
        st.altair_chart((satu + garis + bulat).properties(height=TINGGI_D - 190, background="transparent")
                        .configure_view(stroke=None), width="stretch")
        catatan("Per kenaikan 1 simpangan baku (fitur angka) atau dibanding kategori acuan. Efek wilayah tidak ditampilkan. "
                "Fitur saling berkorelasi: dibaca sebagai asosiasi, bukan sebab-akibat.")
with c2:
    with st.container(key="pnl_detail", height=TINGGI_D, border=False):
        kepala(6, "Detail ruas dan rekomendasi tindak lanjut", "pilih dari daftar atau klik titik ruas di peta")
        kode = st.selectbox("Ruas", opsi, key=f"ruas_{pilih}", format_func=lambda x: label_opsi[x], label_visibility="collapsed")
        r = pred[pred["kode_ruas"] == kode].iloc[0]
        kiri, kanan = st.columns([4.6, 5.4])
        with kiri:
            status = (f'<span class="tg hot">Berisiko tinggi</span>' if r["risiko_tinggi"] else '<span class="tg">Di bawah ambang</span>')
            dekat = "ya" if r["punya_titik_rawan"] else f"{koma(r['jarak_ke_titik_rawan_km'], 1)} km"
            st.markdown(f'<div class="det"><h3>{r["kode_ruas"]} · {html.escape(r["nama_ruas"])}</h3>{status}'
                        f'<div class="cap" style="margin-top:2px">{html.escape(str(r["kab_kota"]).title())} · {html.escape(r["nama_kanwil"].title())} · '
                        f'peringkat {int(r["peringkat_nasional"])} nasional, {int(r["peringkat_kanwil"])} di kanwil · angka laka/MD/bobot tahun 2026</div>'
                        f'<div class="st5"><div>PELUANG<b style="color:{MERAH}">{r["prob"]:.0%}</b></div><div>LAKA<b>{rb(r["laka_2026"])}</b></div>'
                        f'<div>MD<b style="color:{KUNING}">{rb(r["md_2026"])}</b></div><div>BOBOT<b>{rb(r["bobot_2026"])}</b></div>'
                        f'<div>DI KLASTER<b style="color:{KUNING}">{dekat}</b></div></div></div>', unsafe_allow_html=True)
            chip = []
            for kunci, nama in PORSI.items():
                v, n = r[f"porsi_{kunci}_12b"], RATA_NAS[kunci]
                if pd.isna(v):
                    continue
                chip.append(f'<span class="tg {"hot" if v - n >= 0.05 else ""}">{nama} {v:.0%} <span style="opacity:.6">(nas. {n:.0%})</span></span>')
            st.markdown(f'<div class="box"><b style="color:{TEKS}">Profil kejadian 12 bulan</b> · merah = di atas rata-rata nasional ≥ 5 poin<br>'
                        f'{"".join(chip)}</div><div class="box"><b style="color:{TEKS}">Faktor kondisi pendorong:</b> {html.escape(r["faktor"] or "-")}{" · riwayat laka 12 bulan juga menaikkan risiko" if r["riwayat_naik"] else ""}<br>'
                        f'<b style="color:{TEKS}">Saran action plan:</b> <span style="color:{KUNING}">{html.escape(r["aksi"])}</span></div>',
                        unsafe_allow_html=True)
        with kanan:
            riwayat = tl[tl["kode_ruas"] == kode].sort_values(["tgl_rekomendasi", "id_item"], ascending=[False, True])
            st.markdown(f'<div class="ph" style="margin-bottom:6px"><b style="font-size:.78rem">Riwayat rekomendasi'
                        f'<small>{riwayat["id_rekomendasi"].nunique()} rekomendasi · {len(riwayat)} item</small></b></div>', unsafe_allow_html=True)
            if riwayat.empty:
                st.markdown('<div class="box">Belum ada rekomendasi untuk ruas ini.</div>', unsafe_allow_html=True)
            else:
                for kol, (idr, g) in zip(st.columns(3), list(riwayat.groupby("id_rekomendasi", sort=False))[:3]):
                    warna_atas = HIJAU if (g["status"] == "selesai").all() else KUNING if (g["status"] != "belum").any() else STATUS_WARNA["belum"]
                    isi = "".join(
                        f'<div class="it"><span class="tg">{x.kategori}</span><span class="tg {"ok" if x.status == "selesai" else "pr" if x.status == "proses" else ""}">'
                        f'{x.status}</span><div class="ap">{html.escape(x.action_plan)}</div><div>{html.escape(str(x.detail_kegiatan))}</div>'
                        f'<div class="cap" style="margin-top:2px">{html.escape(str(x.pelaksana))}</div></div>' for x in g.itertuples())
                    kol.markdown(f'<div class="rek" style="border-top-color:{warna_atas}"><div class="h">{idr} · {g["tgl_rekomendasi"].iloc[0]:%d %b %Y}</div>'
                                 f'<div class="cap" style="margin-top:2px">Faktor: {html.escape(str(g["faktor_risiko_dominan"].iloc[0]))}</div>{isi}</div>',
                                 unsafe_allow_html=True)
with c3:
    with st.container(key="pnl_status", height=TINGGI_D, border=False):
        kepala(7, "Monitoring tindak lanjut", f"{rb(len(item))} item rekomendasi")
        hit = item["status"].value_counts()
        st.markdown('<div class="big3">' + "".join(
            f'<div><b style="color:{STATUS_WARNA[s]}">{rb(hit.get(s, 0))}</b><small>{s.upper()}</small></div>' for s in STATUS_WARNA)
            + "</div>", unsafe_allow_html=True)
        kat = item.groupby("kategori")["status"].apply(lambda s: (s == "selesai").mean())
        st.markdown("".join(
            f'<div style="display:flex;justify-content:space-between;font-size:.72rem;color:#c9d6e6;margin-top:9px">'
            f'<span>{"Fisik (sarana & prasarana)" if kk == "fisik" else "Program (non-fisik)"}</span><b>{v:.0%} selesai</b></div>'
            f'<span class="bar"><i style="width:{100 * v:.0f}%;background:{HIJAU}"></i></span>' for kk, v in kat.items()),
            unsafe_allow_html=True)
        grup = "nama_kanwil" if nasional else "kategori"
        s = item.groupby([grup, "status"]).size().unstack(fill_value=0).reindex(columns=list(STATUS_WARNA), fill_value=0)
        s = s.div(s.sum(axis=1), axis=0).sort_values("selesai", ascending=False)
        st.markdown(f'<div class="cap" style="margin-top:10px;color:{TEKS};font-weight:600">Per {"kanwil" if nasional else "kategori"} · urut porsi selesai '
                    + "".join(f'<span class="dot" style="background:{w};border-radius:2px"></span>{n}' for n, w in STATUS_WARNA.items()) + "</div>"
                    + f'<div class="lst" style="max-height:{TINGGI_D - 260}px">' + "".join(
                        f'<div style="display:grid;grid-template-columns:1fr 38px;gap:6px;align-items:center;font-size:.68rem;color:#c9d6e6;margin-top:6px">'
                        f'<span>{html.escape(str(g).replace("WILAYAH ", "").title())}</span><b style="text-align:right">{v["selesai"]:.0%}</b></div>'
                        f'<div style="display:flex;height:6px;border-radius:3px;overflow:hidden;background:#13263f">'
                        + "".join(f'<i style="width:{100 * v[n]:.1f}%;background:{w}"></i>' for n, w in STATUS_WARNA.items()) + "</div>"
                        for g, v in s.iterrows()) + "</div>", unsafe_allow_html=True)

# ================================================================ BARIS 4: EVALUASI
c1, c2 = st.columns([4, 8])
with c1:
    with st.container(key="pnl_kinerja", height=TINGGI_E, border=False):
        kepala(8, "Evaluasi: kinerja model data uji 2026", f"{pemenang} vs baseline persistence")
        m, bp = uji.loc[pemenang], uji.loc["baseline persistence"]
        baris = ""
        for kol, nama in [("PR-AUC", "PR-AUC (metrik utama)"), ("ROC-AUC", "ROC-AUC"), ("F1", "F1 (ambang validasi)"),
                          ("precision@30 nasional", "Precision@30 nasional"), ("precision@5 per kanwil", "Precision@5 per kanwil")]:
            s = m[kol] - bp[kol]
            baris += (f'<tr><td>{nama}</td><td class="r"><b>{koma(m[kol], 3)}</b></td><td class="r">{koma(bp[kol], 3)}</td>'
                      f'<td class="r {"pos" if s >= 0 else "neg"}">{"+" if s >= 0 else "−"}{koma(abs(s), 3)}</td></tr>')
        st.markdown(f'<table class="t"><tr><th>Indikator</th><th class="r">Model</th><th class="r">Baseline</th><th class="r">Selisih</th></tr>'
                    f'{baris}</table>', unsafe_allow_html=True)
        st.markdown(f'<div class="kp" style="grid-template-columns:repeat(3,1fr);margin-top:12px">'
                    f'<div class="k"><div class="l">AMBANG BKA</div><div class="v" style="font-size:1.5rem">{koma(TGT["BKA"])}</div>'
                    f'<span class="d net">C = {koma(TGT["C"])}</span></div>'
                    f'<div class="k"><div class="l">PROPORSI POSITIF</div><div class="v" style="font-size:1.5rem">{koma(TGT["positif_uji"] * 100, 1)}%</div>'
                    f'<span class="d net">PR-AUC acak</span></div>'
                    f'<div class="k"><div class="l">BRIER SCORE</div><div class="v" style="font-size:1.5rem;color:{HIJAU}">{koma(KAL["brier_kalibrasi"], 3)}</div>'
                    f'<span class="d turun">dari {koma(KAL["brier_mentah"], 3)}</span></div></div>', unsafe_allow_html=True)
        bs = pd.DataFrame(metrik["bootstrap"]["tabel"]).set_index("model")
        st.markdown(f'<div class="box">PR-AUC 95% CI (bootstrap per ruas): model <b style="color:{TEKS}">{koma(bs.loc[pemenang, "CI 2,5%"], 3)}–{koma(bs.loc[pemenang, "CI 97,5%"], 3)}</b>'
                    f' · baseline {koma(bs.loc["baseline persistence", "CI 2,5%"], 3)}–{koma(bs.loc["baseline persistence", "CI 97,5%"], 3)}'
                    f' · selisih <b class="pos">+{koma(bs.loc[pemenang, "selisih vs persistence"], 3)} '
                    f'({koma(bs.loc[pemenang, "CI selisih 2,5%"], 3)}–{koma(bs.loc[pemenang, "CI selisih 97,5%"], 3)})</b></div>',
                    unsafe_allow_html=True)
        catatan("Split waktu: latih s.d. Nov 2025, uji Des 2025 – Nov 2026. <b style='color:#ffc93c'>Keterbatasan:</b> DATA DUMMY dengan sinyal yang ditanam; "
                "metrik menunjukkan pipeline bekerja, bukan kinerja pada data nyata. Ketiga model setara (selisih PR-AUC 0,006).")
with c2:
    with st.container(key="pnl_sens", height=TINGGI_E, border=False):
        kepala(9, "Evaluasi: uji sensitivitas definisi target", "semua skenario berujukan")
        sens = pd.DataFrame(metrik["sensitivitas"]["tabel"])
        baris = "".join(
            f'<tr><td>{html.escape(x["pembobotan"])}</td><td>{html.escape(x["ambang"])}</td><td class="r">{koma(x["nilai_ambang"])}</td>'
            f'<td class="r">{koma(x["positif_uji"] * 100, 1)}%</td><td class="r">{koma(x["PR-AUC"], 3)}</td><td class="r">{koma(x["precision@30 nasional"], 3)}</td>'
            f'<td class="r">{int(x["Top-30 sama"])}/30</td><td class="r {"pos" if x["Spearman 750 ruas"] >= 0.95 else ""}">{koma(x["Spearman 750 ruas"], 3)}</td></tr>'
            for x in sens.to_dict("records"))
        st.markdown('<table class="t"><tr><th>Pembobotan</th><th>Ambang</th><th class="r">Nilai</th><th class="r">Positif</th>'
                    '<th class="r">PR-AUC</th><th class="r">P@30</th><th class="r">Top-30 sama</th><th class="r">Spearman</th></tr>'
                    f'{baris}</table>', unsafe_allow_html=True)
        catatan("Ambang BKA = C + k√C (k = 3 batas aksi/utama, k = 2 batas peringatan) atau UCL Pd T-09-2004-B (Bina Marga); "
                "pembobotan Korlantas per korban (utama), Korlantas per kejadian, atau AEK Bina Marga 12/3/3. "
                "Kestabilan daftar prioritas: irisan Top-30 Januari 2027 dan korelasi Spearman 750 ruas terhadap definisi utama.")

# ================================================================ METODOLOGI LENGKAP
with st.expander("Metodologi lengkap: kurva PR, validasi silang, kalibrasi, SHAP, klaster, keterbatasan"):
    kiri, kanan = st.columns(2)
    with kiri:
        st.markdown("**Kurva precision–recall (data uji, skor mentah)**")
        target = [c for c in pred_test.columns if c not in ("kode_ruas", "periode", "nama_kanwil") and not c.startswith(("prob_", "peluang_"))][0]
        baris = []
        for c in [c for c in pred_test.columns if c.startswith("prob_")]:
            pr, rc, _ = precision_recall_curve(pred_test[target].astype(int), pred_test[c])
            idx = np.linspace(0, len(pr) - 1, 200).astype(int)
            baris.append(pd.DataFrame({"model": c[5:], "recall": rc[idx], "precision": pr[idx]}))
        dasar = pred_test[target].mean()
        st.altair_chart((alt.Chart(pd.concat(baris)).mark_line(strokeWidth=2).encode(
            x=alt.X("recall:Q", scale=alt.Scale(domain=[0, 1])), y=alt.Y("precision:Q", scale=alt.Scale(domain=[0, 1])),
            color=alt.Color("model:N", scale=alt.Scale(range=[CYAN, ORANYE, HIJAU]), legend=alt.Legend(orient="top", title=None)),
            tooltip=["model", alt.Tooltip("recall:Q", format=".2f"), alt.Tooltip("precision:Q", format=".2f")])
            + alt.Chart(pd.DataFrame({"y": [dasar]})).mark_rule(strokeDash=[4, 4], color=REDUP).encode(y="y:Q")
        ).properties(height=280), width="stretch")
        catatan(f"Garis putus-putus = proporsi positif ({dasar:.1%}), yaitu PR-AUC model acak.")
        st.markdown("**Validasi silang berurutan waktu (4 lipatan)**")
        st.dataframe(pd.DataFrame(metrik["cv"]), hide_index=True, width="stretch")
    with kanan:
        st.markdown("**Kalibrasi peluang (Platt)**")
        tk = pd.DataFrame(KAL["tabel"])
        dk = tk.melt(id_vars=["kelompok", "aktual"], value_vars=["skor_mentah", "peluang_kalibrasi"], var_name="jenis", value_name="prediksi")
        dk["jenis"] = dk["jenis"].map({"skor_mentah": "skor mentah", "peluang_kalibrasi": "terkalibrasi"})
        st.altair_chart((alt.Chart(pd.DataFrame({"x": [0, 1], "y": [0, 1]})).mark_line(strokeDash=[4, 4], color=REDUP).encode(x="x:Q", y="y:Q")
                         + alt.Chart(dk).mark_line(point=alt.OverlayMarkDef(size=60, filled=True), strokeWidth=2).encode(
                             x=alt.X("prediksi:Q", title="Rata-rata prediksi", scale=alt.Scale(domain=[0, 1])),
                             y=alt.Y("aktual:Q", title="Proporsi aktual", scale=alt.Scale(domain=[0, 1])),
                             color=alt.Color("jenis:N", scale=alt.Scale(domain=["skor mentah", "terkalibrasi"], range=[ORANYE, CYAN]),
                                             legend=alt.Legend(orient="top", title=None)),
                             tooltip=["jenis", "kelompok", alt.Tooltip("prediksi:Q", format=".3f"), alt.Tooltip("aktual:Q", format=".3f")])
                         ).properties(height=280), width="stretch")
        st.dataframe(tk, hide_index=True, width="stretch")
    kiri, kanan = st.columns(2)
    with kiri:
        st.markdown("**Pembanding: rata-rata |SHAP| HistGradientBoosting (15 teratas)**")
        d = penting[penting["model"] == "hgb"].copy()
        d = d.reindex(d["nilai"].abs().sort_values(ascending=False).index).head(15)
        st.altair_chart(alt.Chart(d).mark_bar(cornerRadiusEnd=3, color=CYAN).encode(
            x=alt.X("nilai:Q", title=d["jenis"].iloc[0]), y=alt.Y("fitur:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            tooltip=["fitur", alt.Tooltip("nilai:Q", format=".3f")]).properties(height=22 * len(d)), width="stretch")
    with kanan:
        kl = metrik["klaster"]
        st.markdown("**Klasterisasi titik rawan (DBSCAN haversine vs K-Means)**")
        st.markdown(f'<div class="kp" style="grid-template-columns:repeat(3,1fr)">'
                    f'<div class="k"><div class="l">EPS / MIN_SAMPLES</div><div class="v" style="font-size:1.3rem">{kl["eps_km"]} km / {kl["min_samples"]}</div></div>'
                    f'<div class="k"><div class="l">JUMLAH KLASTER</div><div class="v" style="font-size:1.3rem">{kl["n_klaster"]}</div>'
                    f'<span class="d net">noise {kl["porsi_noise"]:.0%}</span></div>'
                    f'<div class="k"><div class="l">SILHOUETTE</div><div class="v" style="font-size:1.3rem">{koma(kl["silhouette_dbscan"])}</div>'
                    f'<span class="d net">K-Means {koma(kl["silhouette_kmeans"])}</span></div></div>', unsafe_allow_html=True)
        catatan("Silhouette DBSCAN dihitung tanpa noise sehingga tampak sangat tinggi pada skala nasional; dibaca bersama porsi noise dan "
                "pengecekan visual. K-Means memaksa semua kejadian masuk klaster, jadi kurang cocok untuk hotspot.")
        st.markdown(f"""<div class="box" style="margin-top:12px"><b style="color:{TEKS}">Keterbatasan</b><br>
• Data sintetis (DATA DUMMY) dengan sinyal yang ditanam; metrik tidak mewakili kinerja di data nyata.<br>
• Koordinat berada di dalam poligon kab/kota, tetapi tidak di atas geometri jalan.<br>
• Faktor pendorong adalah asosiasi statistik model, bukan bukti sebab-akibat.<br>
• Volume lalu lintas harian (LHR) tidak tersedia; risiko diukur sebagai beban korban absolut.<br>
• Bobot korban mengadaptasi pedoman blackspot Korlantas (MD 10, LB 5, LR 1), dihitung per korban.</div>""", unsafe_allow_html=True)


from pathlib import Path
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="Analisis Churn & Segmentasi Pelanggan Telco",
    page_icon="📊",
    layout="wide"
)

#judul & pengantar singkat
st.title("Segmentasi Pelanggan & Analisis Churn Telco")
st.caption(
    "Eksplorasi data pelanggan telco berdasarkan tenure, MonthlyCharges, dan status churn."
)

#fungsi baca data & pembagian segmen
def baca_file_data(sumber):
    if hasattr(sumber, "name"):
        nama = sumber.name.lower()
        if nama.endswith((".xlsx", ".xls")):
            return pd.read_excel(sumber)
        return pd.read_csv(sumber)
    return pd.read_csv(sumber)


def kelompokkan_pelanggan(baris):
    if baris["tenure"] <= 12 and baris["MonthlyCharges"] >= 70:
        return "High Risk New High-Spender"
    elif baris["tenure"] <= 12:
        return "New Customer"
    elif baris["tenure"] > 36 and baris["MonthlyCharges"] >= 70:
        return "Loyal High-Value"
    else:
        return "Steady Core"


@st.cache_data
def siapkan_data(file_unggah):
    if file_unggah is not None:
        data = baca_file_data(file_unggah)
    else:
        folder_ini = Path(__file__).resolve().parent
        file_utama = folder_ini / "WA_Fn-UseC_-Telco-Customer-Churn.csv"

        if file_utama.exists():
            data = pd.read_csv(file_utama)
        else:
            daftar_csv = list(folder_ini.glob("*.csv"))
            daftar_excel = [
                f for f in folder_ini.glob("*.xlsx") if not f.name.startswith("~$")
            ] + [
                f for f in folder_ini.glob("*.xls") if not f.name.startswith("~$")
            ]

            if len(daftar_csv) == 1:
                data = pd.read_csv(daftar_csv[0])
            elif len(daftar_excel) == 1:
                data = pd.read_excel(daftar_excel[0])
            else:
                raise FileNotFoundError(
                    f"File dataset tidak ditemukan di folder `{folder_ini}`."
                )

    data["TotalCharges_bersih"] = pd.to_numeric(
        data["TotalCharges"], errors="coerce"
    ).fillna(0.0)
    data["Status_Churn"] = (data["Churn"] == "Yes").astype(int)
    data["Segmen"] = data.apply(kelompokkan_pelanggan, axis=1)
    return data


#panel filter di samping
st.sidebar.header("Filter Data")
unggah_csv = st.sidebar.file_uploader(
    "Upload file CSV atau Excel", type=["csv", "xlsx", "xls"]
)

try:
    df = siapkan_data(unggah_csv)
except Exception as err:
    st.error(f"Gagal memuat data: {err}")
    st.stop()

urutan_segmen = [
    "High Risk New High-Spender",
    "New Customer",
    "Loyal High-Value",
    "Steady Core"
]

segmen_aktif = st.sidebar.multiselect(
    "Pilih Segmen",
    options=urutan_segmen,
    default=urutan_segmen
)

rentang_tagihan = st.sidebar.slider(
    "Rentang Monthly Charges ($)",
    min_value=float(df["MonthlyCharges"].min()),
    max_value=float(df["MonthlyCharges"].max()),
    value=(float(df["MonthlyCharges"].min()), float(df["MonthlyCharges"].max()))
)

df_saring = df[
    (df["Segmen"].isin(segmen_aktif))
    & (df["MonthlyCharges"] >= rentang_tagihan[0])
    & (df["MonthlyCharges"] <= rentang_tagihan[1])
].copy()

if df_saring.empty:
    st.warning("Tidak ada data yang sesuai dengan filter yang dipilih.")
    st.stop()

#ringkasan angka utama
st.header("1. Ringkasan Utama")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Pelanggan", f"{len(df_saring):,}")
k2.metric("Churn Rate", f"{df_saring['Status_Churn'].mean() * 100:.2f}%")
k3.metric("Rata-rata Tenure", f"{df_saring['tenure'].mean():.1f} bulan")
k4.metric("Rata-rata Monthly Charges", f"${df_saring['MonthlyCharges'].mean():.2f}")

#aturan pembagian segmen
st.header("2. Pembagian Segmen")
st.write(
    "Pelanggan dikelompokkan ke dalam 4 segmen berdasarkan `tenure` dan `MonthlyCharges`:"
)
st.write("- **High Risk New High-Spender**: `tenure <= 12` bulan dan `MonthlyCharges >= 70`")
st.write("- **New Customer**: `tenure <= 12` bulan dan `MonthlyCharges < 70`")
st.write("- **Loyal High-Value**: `tenure > 36` bulan dan `MonthlyCharges >= 70`")
st.write("- **Steady Core**: pelanggan di luar ketiga kategori tersebut")

#tabel rekap tiap segmen
st.header("3. Rekap per Segmen")
rekap = (
    df_saring.groupby("Segmen")
    .agg(
        Jumlah_Pelanggan=("customerID", "count"),
        Rata_Tenure=("tenure", "mean"),
        Rata_MonthlyCharges=("MonthlyCharges", "mean"),
        Rata_TotalCharges=("TotalCharges_bersih", "mean"),
        Churn_Pct=("Status_Churn", lambda s: s.mean() * 100)
    )
    .reindex(urutan_segmen)
    .dropna(how="all")
    .round(2)
    .reset_index()
)
st.dataframe(rekap, use_container_width=True, hide_index=True)

#perbandingan visual antar-segmen
st.header("4. Grafik per Segmen")
g1, g2 = st.columns(2)
with g1:
    st.subheader("Jumlah Pelanggan")
    st.bar_chart(rekap.set_index("Segmen")["Jumlah_Pelanggan"])
with g2:
    st.subheader("Churn Rate (%)")
    st.bar_chart(rekap.set_index("Segmen")["Churn_Pct"])

#pola churn berdasarkan fitur pendukung
st.header("5. Churn per Fitur")
fitur_pilihan = st.selectbox(
    "Pilih variabel",
    options=["Contract", "InternetService", "PaymentMethod"]
)
if fitur_pilihan in df_saring.columns:
    rekap_fitur = (
        df_saring.groupby(fitur_pilihan)
        .agg(
            Jumlah=("customerID", "count"),
            Churn_Pct=("Status_Churn", lambda s: s.mean() * 100)
        )
        .round(2)
        .reset_index()
    )
    st.dataframe(rekap_fitur, use_container_width=True, hide_index=True)
    st.bar_chart(rekap_fitur.set_index(fitur_pilihan)["Churn_Pct"])

#cuplikan data mentah hasil segmentasi
st.header("6. Cuplikan Data")
kolom_tampil = [
    c for c in [
        "customerID", "Segmen", "tenure", "MonthlyCharges",
        "TotalCharges_bersih", "Contract", "Churn"
    ] if c in df_saring.columns
]
st.dataframe(df_saring[kolom_tampil].head(25), use_container_width=True, hide_index=True)

#catatan awal & langkah lanjutan
st.header("7. Catatan & Tindak Lanjut")
tertinggi = rekap.sort_values("Churn_Pct", ascending=False).iloc[0]
st.info(
    f"Berdasarkan filter aktif, churn rate tertinggi berada pada segmen "
    f"**{tertinggi['Segmen']}** sebesar {tertinggi['Churn_Pct']:.2f}%. "
    "Bagian ini bisa dilanjutkan dengan uji beda proporsi atau pemodelan churn."
)
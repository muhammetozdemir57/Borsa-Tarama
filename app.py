import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timedelta

# --- SEVİYE 1: SAYFA AYARLARI ---
st.set_page_config(page_title="BIST Momentum Tarayıcı", layout="wide", initial_sidebar_state="expanded")
st.title("🚀 BIST Algoritmik Momentum Tarama Robotu")
st.markdown("Bu robot, seçilen BIST hisselerini teknik indikatör filtrelerine göre tarar ve momentum kırılımlarını tespit eder.")

# --- SEVİYE 2: YARDIMCI HESAPLAMA FONKSİYONLARI ---
def teknik_indikatorleri_hesapla(df):
    """Matematiksel modellerle teknik göstergeleri hesaplar."""
    if len(df) < 50:
        return None
    
    # Kapanış Fiyatları
    close = df['Close']
    
    # 1. Hareketli Ortalamalar (EMA)
    df['EMA20'] = close.ewm(span=20, adjust=False).mean()
    df['EMA50'] = close.ewm(span=50, adjust=False).mean()
    
    # 2. RSI Hesaplaması (14 Periyot)
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / (loss + 1e-10) # Sıfıra bölünme hatasını engellemek için tolerans eklendi
    df['RSI'] = 100 - (100 / (1 + rs))
    
    # 3. MACD Hesaplaması (12, 26, 9)
    df['EMA12'] = close.ewm(span=12, adjust=False).mean()
    df['EMA26'] = close.ewm(span=26, adjust=False).mean()
    df['MACD'] = df['EMA12'] - df['EMA26']
    df['Signal'] = df['MACD'].ewm(span=9, adjust=False).mean()
    
    # 4. Momentum (Fiyat Değişim Oranı - ROC 14)
    df['Momentum'] = ((close - close.shift(14)) / close.shift(14)) * 100
    
    return df

# --- SEVİYE 3: YAN PANEL (SIDEBAR) VE SEÇENEKLER ---
st.sidebar.header("🔧 Tarama Parametreleri")

# Örnek BIST Hisse Listesi (İstenildiği gibi genişletilebilir)
varsayilan_hisseler = [
    "THYAO.IS", "ASELS.IS", "EREGL.IS", "KCHOL.IS", "SISE.IS", 
    "TUPRS.IS", "EUROPEN.IS", "ADEL.IS", "KOCMT.IS", "KOPOL.IS",
    "BIMAS.IS", "GARAN.IS", "AKBNK.IS", "SAHOL.IS", "YKBNK.IS"
]

hisse_girdisi = st.sidebar.text_area(
    "Taranacak Hisseler (Her satıra bir adet, sonuna .IS ekleyerek):", 
    value="\n".join(varsayilan_hisseler), 
    height=200
)
hisse_listesi = [h.strip().upper() for h in hisse_girdisi.split("\n") if h.strip()]

# Filtre Seçenekleri
st.sidebar.subheader("🎯 Filtre Süzgeçleri")
filtre_rsi_50 = st.sidebar.checkbox("RSI > 50 (Boğa Bölgesi)", value=True)
filtre_ema_trend = st.sidebar.checkbox("Fiyat > EMA50 (Yükseliş Trendi)", value=True)
filtre_macd_kesisim = st.sidebar.checkbox("MACD > Sinyal (Al Pozisyonu)", value=False)
filtre_pozitif_momentum = st.sidebar.checkbox("Pozitif Momentum (> 0)", value=True)

# --- SEVİYE 4: VERİ ÇEKME VE TARAMA MOTORU ---
if st.sidebar.button("🔍 Taramayı Başlat"):
    tarama_sonuclari = []
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    end_date = datetime.today()
    start_date = end_date - timedelta(days=200) # İndikatör sıhhati için yeterli geçmiş veri
    
    for i, ticker in enumerate(hisse_listesi):
        status_text.text(f"Veri çekiliyor ve analiz ediliyor: {ticker}")
        progress_bar.progress((i + 1) / len(hisse_listesi))
        
        try:
            # yfinance üzerinden veri çekme
            data = yf.download(ticker, start=start_date, end=end_date, progress=False)
            if data.empty:
                continue
                
            df = teknik_indikatorleri_hesapla(data)
            if df is None:
                continue
                
            # Son günün verilerini alıyoruz
            son_row = df.iloc[-1]
            guncel_fiyat = float(son_row['Close'])
            rsi_degeri = float(son_row['RSI'])
            ema50_degeri = float(son_row['EMA50'])
            macd_degeri = float(son_row['MACD'])
            signal_degeri = float(son_row['Signal'])
            momentum_degeri = float(son_row['Momentum'])
            
            # Filtreleme Mantığı (Checkbox kontrolleri)
            gecerli = True
            if filtre_rsi_50 and not (rsi_degeri > 50):
                gecerli = False
            if filtre_ema_trend and not (guncel_fiyat > list(df['EMA50'])[-1]): # Multi-index veya seri uyumu için korumalı
                gecerli = False
            if filtre_macd_kesisim and not (macd_degeri > signal_degeri):
                gecerli = False
            if filtre_pozitif_momentum and not (momentum_degeri > 0):
                gecerli = False
                
            if gecerli:
                tarama_sonuclari.append({
                    "Hisse Kodu": ticker.replace(".IS", ""),
                    "Son Fiyat (TL)": round(guncel_fiyat, 2),
                    "RSI (14)": round(rsi_degeri, 2),
                    "Momentum (%)": round(momentum_degeri, 2),
                    "MACD Durumu": "BOĞA" if macd_degeri > signal_degeri else "AYI",
                    "Trend (EMA50)": "Üstünde" if guncel_fiyat > ema50_degeri else "Altında"
                })
        except Exception as e:
            st.warning(f"{ticker} analiz edilirken hata oluştu: {str(e)}")
            
    status_text.text("Tarama tamamlandı!")
    progress_bar.empty()
    
    # --- SEVİYE 5: SONUÇLARIN GÖSTERİLMESİ ---
    if len(tarama_sonuclari) > 0:
        sonuc_df = pd.DataFrame(tarama_sonuclari)
        
        st.subheader(f"📋 Filtrelere Uyan Hisseler ({len(sonuc_df)} adet)")
        st.dataframe(sonuc_df, use_container_width=True)
        
        # Detaylı Grafik İnceleme Bölümü
        st.divider()
        st.subheader("📊 Seçilen Hissenin Detaylı Grafik İncelemesi")
        secilen_hisse = st.selectbox("Grafiğini incelemek istediğiniz hisseyi seçin:", sonuc_df["Hisse Kodu"])
        
        if secilen_hisse:
            full_ticker = f"{secilen_hisse}.IS"
            plot_data = yf.download(full_ticker, start=start_date, end=end_date, progress=False)
            plot_df = teknik_indikatorleri_hesapla(plot_data)
            
            # Plotly ile İnteraktif Mum Grafiği
            fig = go.Figure()
            
            # Mumlar
            fig.add_trace(go.Candlestick(
                x=plot_df.index,
                open=plot_df['Open'],
                high=plot_df['High'],
                low=plot_df['Low'],
                close=plot_df['Close'],
                name='Fiyat (OHLC)'
            ))
            
            # EMA Çizgileri
            fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA20'], name='EMA 20', line=dict(color='orange', width=1.5)))
            fig.add_trace(go.Scatter(x=plot_df.index, y=plot_df['EMA50'], name='EMA 50', line=dict(color='blue', width=1.5)))
            
            fig.update_layout(
                title=f"{secilen_hisse} Teknik Analiz Grafiği",
                xaxis_title="Tarih",
                yaxis_title="Fiyat (TL)",
                xaxis_rangeslider_visible=False,
                height=600,
                template="plotly_dark"
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Metrik Kartları
            hisse_son = plot_df.iloc[-1]
            col1, col2, col3 = st.columns(3)
            col1.metric("Mevcut RSI", round(float(hisse_son['RSI']), 2))
            col2.metric("14 Günlük İvme (Momentum)", f"% {round(float(hisse_son['Momentum']), 2)}")
            col3.metric("MACD Değeri", round(float(hisse_son['MACD']), 4))
            
    else:
        st.info("Kriterlerinize uygun hiçbir hisse bulunamadı. Filtreleri esnetmeyi deneyebilirsiniz.")
else:
    st.info("Taramayı başlatmak için sol paneldeki 'Taramayı Başlat' butonuna basın.")

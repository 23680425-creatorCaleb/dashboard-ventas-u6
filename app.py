import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ==========================================
# CONFIGURACIÓN GENERAL
# ==========================================
st.set_page_config(
    page_title="Ventas y Ticket Promedio | Narrativa Ejecutiva",
    page_icon="📊",
    layout="wide"
)

MEDIANA_BASE_GLOBAL = 220.61

try:
    CODIGO_INTERNO = st.secrets["ACCESS_CODE"]
except Exception:
    CODIGO_INTERNO = "ANALISIS2026"

@st.cache_data
def cargar_datos(ruta="ventas_procesadas_u6.csv"):
    df = pd.read_csv(ruta)
    nombres_segmentos = {
        0: "0 · Compra media equilibrada",
        1: "1 · Consumo ligero económico",
        2: "2 · VIP de alto volumen y precio",
        3: "3 · Compra unitaria de alto precio",
        4: "4 · Carrito de volumen económico"
    }
    df["nombre_segmento"] = df["segmento"].map(nombres_segmentos).fillna(df["segmento"].astype(str))
    return df

try:
    df = cargar_datos()
except FileNotFoundError:
    st.error("No se encontró 'ventas_procesadas_u6.csv'. Colócalo en la misma carpeta que app.py.")
    st.stop()

# ==========================================
# BARRA LATERAL: VISIBILIDAD Y FILTROS
# ==========================================
st.sidebar.header("Modo de visualización")
modo_vista = st.sidebar.radio(
    "Nivel de detalle visible",
    options=["Vista Pública / Ejecutiva", "Vista Interna / Analista"],
    index=0
)

vista_interna_activa = False
if modo_vista == "Vista Interna / Analista":
    clave = st.sidebar.text_input("Código de acceso interno", type="password", placeholder="Ingresa el código")
    if clave == CODIGO_INTERNO:
        vista_interna_activa = True
        st.sidebar.success("Vista interna habilitada (gráficas visibles)")
    elif clave != "":
        st.sidebar.error("Código incorrecto. Se mantiene la vista pública.")

st.sidebar.divider()
st.sidebar.header("Filtros interactivos")
st.sidebar.caption("Explora cómo cambian el ticket, las tendencias y los segmentos.")

tipos_dia = sorted(df["tipo_dia"].dropna().unique())
sel_dia = st.sidebar.multiselect("Tipo de día", options=tipos_dia, default=tipos_dia)

categorias = sorted(df["categoria"].dropna().unique())
sel_cat = st.sidebar.multiselect("Categoría", options=categorias, default=categorias)

# Este filtro solo se muestra en Vista Interna
if vista_interna_activa:
    segmentos = sorted(df["nombre_segmento"].dropna().unique())
    sel_seg = st.sidebar.multiselect("Segmento (K-means, k=5)", options=segmentos, default=segmentos)
else:
    sel_seg = sorted(df["nombre_segmento"].dropna().unique())

min_u, max_u = int(df["unidades"].min()), int(df["unidades"].max())
sel_unidades = st.sidebar.slider("Rango de unidades por ticket", min_value=min_u, max_value=max_u, value=(min_u, max_u))

df_f = df[
    (df["tipo_dia"].isin(sel_dia)) &
    (df["categoria"].isin(sel_cat)) &
    (df["nombre_segmento"].isin(sel_seg)) &
    (df["unidades"].between(sel_unidades[0], sel_unidades[1]))
].copy()

if df_f.empty:
    st.warning("No hay registros con la combinación actual de filtros. Ajusta los filtros en la barra lateral.")
    st.stop()

# ==========================================
# ENCABEZADO Y NARRATIVA INTRODUCTORIA
# ==========================================
st.header("Del Ticket al Ingreso: ¿Qué impulsa el gasto y dónde actuar?")
st.markdown(
    """
    **Narrativa del análisis:** La distribución del ticket muestra asimetría positiva (mediana base de **220.61** vs. media limpia de **258.47**),
    los **fines de semana** superan de forma significativa a los días entre semana (**349.76** vs. **201.72**, $p < 0.001$),
    el **volumen de unidades** impulsa fuertemente el monto ($r = 0.6857$) y **5 segmentos** revelan estrategias distintas para crecer sin erosionar el margen.
    """
)

# ==========================================
# FRANJA SUPERIOR: KPIs CON CONTEXTO
# ==========================================
tickets_count = len(df_f)
ticket_prom = df_f["monto_ticket_capped"].mean()
ticket_med = df_f["monto_ticket_capped"].median()
unidades_prom = df_f["unidades"].mean()
delta_vs_base = ((ticket_prom - MEDIANA_BASE_GLOBAL) / MEDIANA_BASE_GLOBAL) * 100

c1, c2, c3, c4 = st.columns(4)
c1.metric(
    label="Ticket prom. (limpio)",
    value=f"${ticket_prom:,.2f}",
    delta=f"{delta_vs_base:+.1f}% vs. med. (${MEDIANA_BASE_GLOBAL:.2f})"
)
c2.metric(
    label="Ticket mediano",
    value=f"${ticket_med:,.2f}",
    delta=f"Ref. global: ${MEDIANA_BASE_GLOBAL:.2f}"
)
c3.metric(
    label="Unidades / ticket",
    value=f"{unidades_prom:.2f}",
    delta="Impulsor lineal (r = 0.69)"
)
c4.metric(
    label="Tickets analizados",
    value=f"{tickets_count:,}",
    delta=f"de {len(df):,} totales"
)

st.divider()

# ==========================================
# BLOQUE CENTRAL Y SEGMENTACIÓN: VISIBLE EN VISTA INTERNA, OCULTO EN VISTA PÚBLICA
# ==========================================
perfil_seg = (
    df_f.groupby("nombre_segmento", as_index=False)
    .agg(
        tickets=("id_ticket", "count"),
        unidades_prom=("unidades", "mean"),
        precio_unit_prom=("precio_unitario", "mean"),
        descuento_prom=("descuento_pct", "mean"),
        ticket_prom=("monto_ticket_capped", "mean")
    )
    .sort_values("ticket_prom", ascending=False)
)

if vista_interna_activa:
    col_izq, col_der = st.columns(2)

    with col_izq:
        st.subheader("Los fines de semana concentran un ticket marcadamente mayor")
        res_dia = (
            df_f.groupby("tipo_dia", as_index=False)
            .agg(ticket_promedio=("monto_ticket_capped", "mean"), tickets=("id_ticket", "count"))
        )
        fig_dia = px.bar(
            res_dia,
            x="tipo_dia",
            y="ticket_promedio",
            text=res_dia["ticket_promedio"].map(lambda v: f"${v:,.2f}"),
            color="tipo_dia",
            color_discrete_sequence=["#7A8B99", "#1F4E78"],
            labels={"tipo_dia": "Tipo de día", "ticket_promedio": "Ticket promedio ($)"},
            template="plotly_white"
        )
        fig_dia.update_traces(textposition="outside")
        fig_dia.update_layout(showlegend=False, margin=dict(t=20, b=20))
        st.plotly_chart(fig_dia, use_container_width=True)

    with col_der:
        st.subheader("A mayor cantidad de unidades, mayor monto de ticket")
        fig_reg = px.scatter(
            df_f,
            x="unidades",
            y="monto_ticket_capped",
            color="nombre_segmento",
            hover_data=["categoria", "tipo_dia", "precio_unitario", "descuento_pct"],
            labels={
                "unidades": "Unidades por ticket",
                "monto_ticket_capped": "Monto del ticket ($)",
                "nombre_segmento": "Segmento"
            },
            template="plotly_white"
        )
        x_line = np.linspace(df_f["unidades"].min(), df_f["unidades"].max(), 50)
        y_line = 40.20 + 65.61 * x_line
        fig_reg.add_scatter(x=x_line, y=y_line, mode="lines", name="Tendencia (r = 0.69)", line=dict(color="#D95F02", dash="dash"))
        fig_reg.update_layout(margin=dict(t=20, b=20))
        st.plotly_chart(fig_reg, use_container_width=True)

    st.subheader("Cinco segmentos (silueta máx. en k = 5) exigen acciones distintas")
    fig_seg = px.bar(
        perfil_seg,
        x="ticket_prom",
        y="nombre_segmento",
        orientation="h",
        text=perfil_seg["ticket_prom"].map(lambda v: f"${v:,.2f}"),
        color="ticket_prom",
        color_continuous_scale="Blues",
        labels={"ticket_prom": "Ticket promedio ($)", "nombre_segmento": "Segmento"},
        template="plotly_white"
    )
    fig_seg.update_traces(textposition="outside")
    fig_seg.update_layout(coloraxis_showscale=False, margin=dict(t=20, b=20))
    st.plotly_chart(fig_seg, use_container_width=True)

    st.markdown("#### Detalle interno por segmento (precios, descuentos y volumen)")
    st.dataframe(
        perfil_seg.rename(columns={
            "nombre_segmento": "Segmento",
            "tickets": "Tickets",
            "unidades_prom": "Unidades prom.",
            "precio_unit_prom": "Precio unit. prom. ($)",
            "descuento_prom": "Descuento prom. (%)",
            "ticket_prom": "Ticket prom. ($)"
        }).round(2),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("Las gráficas y el desglose detallado están ocultos en la Vista Pública / Ejecutiva. Cambia a Vista Interna / Analista para verlos.")

# ==========================================
# RECOMENDACIONES SUSTENTADAS (CIERRE DE NARRATIVA)
# ==========================================
st.markdown("### Recomendaciones accionables")
st.markdown(
    """
    1. **Proteger el margen en VIP de alto volumen y precio (~$621.19):** Mantener beneficios de fidelidad y atención prioritaria sin depender de descuentos altos.
    2. **Subir ticket en Consumo ligero económico (~$122.89, 104 tickets) y Compra unitaria de alto precio (~$155.12):** Impulsar *add-ons* económicos en caja y venta cruzada (*cross-selling*) para incrementar unidades sin fricción.
    3. **Empaquetar y cuidar márgenes en Carrito de volumen económico (~$336.94) y Compra media equilibrada (~$338.53):** Diseñar *multipacks* por volumen y revisar descuentos en compras medias, recordando que la correlación no implica causalidad directa por sí sola.
    """
)

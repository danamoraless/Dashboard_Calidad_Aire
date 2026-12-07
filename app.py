import streamlit as st
import pandas as pd
import requests
import plotly.express as px

st.set_page_config(
    page_title="Calidad del Aire",
    page_icon="🌎",
    layout="wide"
)

TOKEN = st.secrets["mi_token"]

SENSORES = {
    8956473: "Sensor de calidad del aire"
}

COLORES = [
    "#B9C3D1",
    "#1C4C9A",
    "#E69F00",
    "#56B4E9",
    "#009E73",
    "#0072B2"
]


@st.cache_data(ttl=3600)
def obtener_mediciones(token):

    registros = []

    for sensor_id, nombre in SENSORES.items():

        for pagina in range(1, 3):

            respuesta = requests.get(
                f"https://api.openaq.org/v3/sensors/{sensor_id}/hours",
                headers={"X-API-Key": token},
                params={
                    "limit": 100,
                    "page": pagina
                },
                timeout=30
            )

            respuesta.raise_for_status()

            datos = respuesta.json()

            for medicion in datos.get("results", []):

                periodo = medicion.get("period") or {}
                fecha = periodo.get("datetimeFrom") or {}
                parametro = medicion.get("parameter") or {}

                registros.append({
                    "Sensor": nombre,
                    "ID sensor": sensor_id,
                    "Contaminante": parametro.get("displayName") or parametro.get("name", "No especificado"),
                    "Valor": medicion.get("value"),
                    "Unidad": parametro.get("units", ""),
                    "Fecha": fecha.get("utc")
                })

    return pd.DataFrame(registros)


st.title("🌎 Dashboard de Calidad del Aire")
st.markdown(
    "### Análisis de mediciones de calidad del aire mediante OpenAQ"
)

try:

    df = obtener_mediciones(TOKEN)

    if df.empty:
        st.warning("La API no devolvió mediciones.")
        st.stop()

    df["Valor"] = pd.to_numeric(df["Valor"], errors="coerce")
    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce", utc=True)

    df = df.dropna(subset=["Valor", "Fecha"]).copy()

    if df.empty:
        st.warning("No hay datos válidos para analizar.")
        st.stop()

    df["Fecha"] = df["Fecha"].dt.tz_convert(None)
    df["Hora"] = df["Fecha"].dt.hour
    df["Día"] = df["Fecha"].dt.date

    unidad = df["Unidad"].dropna().iloc[0] if not df["Unidad"].dropna().empty else ""

    st.success(f"Se descargaron {len(df)} mediciones limpias correctamente.")

    # FILTROS

    st.sidebar.title("Filtros")

    fecha_min = df["Fecha"].min().date()
    fecha_max = df["Fecha"].max().date()

    fechas = st.sidebar.date_input(
        "Selecciona el periodo",
        value=(fecha_min, fecha_max),
        min_value=fecha_min,
        max_value=fecha_max
    )

    valor_min = float(df["Valor"].min())
    valor_max = float(df["Valor"].max())

    if valor_min < valor_max:

        umbral = st.sidebar.slider(
            "Valor mínimo de contaminación",
            min_value=valor_min,
            max_value=valor_max,
            value=valor_min
        )

    else:
        umbral = valor_min
        st.sidebar.info("Todas las mediciones tienen el mismo valor.")

    if len(fechas) == 2:

        inicio, fin = fechas

        filtrado = df[
            (df["Fecha"].dt.date >= inicio) &
            (df["Fecha"].dt.date <= fin) &
            (df["Valor"] >= umbral)
        ].copy()

    else:
        filtrado = df[
            (df["Fecha"].dt.date == fechas[0]) &
            (df["Valor"] >= umbral)
        ].copy()

    if filtrado.empty:
        st.warning("No hay mediciones con los filtros seleccionados.")
        st.stop()

    # INDICADORES

    st.subheader("Indicadores principales")

    promedio = filtrado["Valor"].mean()
    maximo = filtrado["Valor"].max()
    total = len(filtrado)

    col1, col2, col3 = st.columns(3)

    col1.metric("Total de mediciones", total)

    col2.metric(
        "Promedio de contaminación",
        f"{promedio:.2f} {unidad}"
    )

    col3.metric(
        "Valor máximo registrado",
        f"{maximo:.2f} {unidad}"
    )

    # GRAFICA 1: DISTRIBUCION

    st.subheader("1. Distribución de las mediciones")

    fig1 = px.histogram(
        filtrado,
        x="Valor",
        nbins=20,
        title="La mayoría de las mediciones se concentra en determinados niveles",
        labels={
            "Valor": f"Concentración ({unidad})",
            "count": "Número de mediciones"
        },
        color_discrete_sequence=["#1C4C9A"]
    )

    st.plotly_chart(fig1, use_container_width=True)

    # GRAFICA 2: EVOLUCION

    st.subheader("2. Evolución de la contaminación")

    evolucion = (
        filtrado.groupby("Día", as_index=False)["Valor"]
        .mean()
    )

    fig2 = px.line(
        evolucion,
        x="Día",
        y="Valor",
        markers=True,
        title="El promedio de contaminación cambia a lo largo del periodo",
        labels={
            "Día": "Fecha",
            "Valor": f"Promedio ({unidad})"
        },
        color_discrete_sequence=["#0072B2"]
    )

    st.plotly_chart(fig2, use_container_width=True)

    # GRAFICA 3: COMPARACION

    st.subheader("3. Comparación de contaminación por hora")

    por_hora = (
        filtrado.groupby("Hora", as_index=False)["Valor"]
        .mean()
    )

    fig3 = px.bar(
        por_hora,
        x="Hora",
        y="Valor",
        title="Las horas presentan diferentes niveles promedio de contaminación",
        labels={
            "Hora": "Hora del día",
            "Valor": f"Promedio ({unidad})"
        },
        color_discrete_sequence=["#E69F00"]
    )

    st.plotly_chart(fig3, use_container_width=True)

    # GRAFICA 4: RELACION

    st.subheader("4. Relación entre la hora y la contaminación")

    fig4 = px.scatter(
        filtrado,
        x="Hora",
        y="Valor",
        title="La concentración registrada varía según la hora del día",
        labels={
            "Hora": "Hora del día",
            "Valor": f"Concentración ({unidad})"
        },
        color_discrete_sequence=["#009E73"]
    )

    st.plotly_chart(fig4, use_container_width=True)

    # TABLA

    st.subheader("Mediciones registradas")

    st.dataframe(
        filtrado.sort_values("Fecha", ascending=False),
        use_container_width=True
    )

    # RESUMEN

    st.subheader("Resumen estadístico")

    st.dataframe(
        filtrado[["Valor", "Hora"]].describe(),
        use_container_width=True
    )

except requests.exceptions.RequestException as e:

    st.error(f"Error al consultar OpenAQ: {e}")

except Exception as e:

    st.error(f"Error al procesar los datos: {e}")

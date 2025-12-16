# ================================================
# IMPORTS PRINCIPALES
# ================================================
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import requests
import json
import time
import io
import base64
import tempfile
import os

# Supabase
from supabase import create_client, Client

# Librerías para PDF y exportaciones
from reportlab.lib.pagesizes import A4, letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import plotly.io as pio

# Configuración de la página
st.set_page_config(
    page_title="Sistema de Gestión de Fatiga",
    page_icon="🏗️",
    layout="wide"
)

# Conexión a Supabase
@st.cache_resource
def init_connection():
    SUPABASE_URL = "https://kcooevaofevuhrrraobx.supabase.co"
    SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Imtjb29ldmFvZmV2dWhycnJhb2J4Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI5NjUyODAsImV4cCI6MjA3ODU0MTI4MH0.yEc6XlAVxeL2BD5mtdOSjTX_hcZcmdy25X0X1cZa6p8"
    
    try:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
        return supabase_client
    except Exception as e:
        st.error(f"Error conectando al cliente API de Supabase: {e}")
        return None

supabase = init_connection()

# ================================================
# Función de Consultas para Supabase (NUEVA VERSIÓN)
# ================================================
def run_query(table, method='select', data=None, filters=None, count=None, order_by=None, limit=None, columns='*'):
    """
    Ejecuta operaciones con el cliente Supabase (SELECT, INSERT, UPDATE).
    
    'filters' debe ser una LISTA de TUPLAS para mayor flexibilidad: 
    ej: [('columna', 'operador', 'valor')]. Operadores: 'eq', 'gte', 'lt'.
    Para SELECTs sin filtros complejos (como en el historial), puedes usar
    la sintaxis antigua de diccionario: {'col': 'val'}
    """
    if supabase is None:
        return []
    
    query = supabase.table(table)
    
    try:
        if method == 'select':
            query = query.select(columns, count=count if count else None)

            # Aplicar Filtros: Maneja lista de tuplas (nueva) o diccionario (antigua)
            if filters:
                if isinstance(filters, list):
                    for col, op, val in filters:
                        if op == 'eq':
                            query = query.eq(col, val)
                        elif op == 'gte':
                            query = query.gte(col, val)
                        elif op == 'lt':
                            query = query.lt(col, val)
                elif isinstance(filters, dict):
                    for col, val in filters.items():
                        query = query.eq(col, val)
            
            # Aplicar Orden y Límite
            if order_by:
                ascending = order_by.get('ascending', True)
                query = query.order(order_by['column'], desc=not ascending)
            if limit:
                query = query.limit(limit)

            response = query.execute()
            
            if count == 'exact':
                 return response.count
            
            return response.data
            
        elif method == 'insert':
            response = query.insert(data).execute()
            return response.data
        
        elif method == 'update':
            # Requiere que filters sea una LISTA DE TUPLAS
            if filters and isinstance(filters, list):
                for col, op, val in filters:
                    if op == 'eq':
                        query = query.eq(col, val)
                response = query.update(data).execute()
                return response.data
            st.error("UPDATE requiere filtros en formato de lista de tuplas: [('col', 'eq', 'val')]")
            return []
        
    except Exception as e:
        st.error(f"Error en la consulta API a tabla {table} (Método: {method}): {e}")
        return []

# ================================================
# FUNCIONES AUXILIARES PARA CONSULTAS ESPECÍFICAS (CORREGIDAS)
# ================================================
def parse_fecha(fecha_str):
    """Parsea fechas ISO con microsegundos variables"""
    try:
        fecha_str = str(fecha_str).replace('Z', '').replace('+00:00', '')
        if '.' in fecha_str:
            partes = fecha_str.split('.')
            microsegundos = partes[1][:6].ljust(6, '0')
            fecha_str = f"{partes[0]}.{microsegundos}"
        return datetime.fromisoformat(fecha_str)
    except:
        return datetime.now()

def get_count(table, filters=None):
    """Obtiene el conteo de registros en una tabla"""
    result = run_query(table, 'select', filters=filters, count='exact')
    return result if result is not None else 0

def get_today_start_iso():
    """Obtiene solo la fecha de hoy (sin hora)"""
    return datetime.now().date().isoformat()  # Retorna '2025-11-12'

def get_tomorrow_start_iso():
    """Obtiene la fecha de mañana"""
    tomorrow = datetime.now().date() + timedelta(days=1)
    return tomorrow.isoformat()  # Retorna '2025-11-13'
# ================================================
# INTERFAZ DE STREAMLIT
# ================================================

# Sidebar
st.sidebar.title("🏗️ Sistema de Fatiga")
menu = st.sidebar.selectbox("Navegación", [
    "Dashboard Principal",
    "Registro de Datos",
    "Gestión de Operadores",
    "Gestión de Maquinaria",
    "Asignaciones",
    "Alertas",
    "Reportes"
])

# Dashboard Principal
if menu == "Dashboard Principal":
    st.title("Dashboard de Monitoreo de Fatiga")
    
    # Métricas principales
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        operadores_activos = get_count('operadores', {'estado': 'ACTIVO'})
        st.metric("Operadores Activos", operadores_activos)
    
    with col2:
        # AHORA BUSCA ENTRE LAS 00:00:00 DE HOY Y LAS 00:00:00 DE MAÑANA
        alertas_hoy = get_count('alertas_fatiga', filters=[
            ('fecha_alerta', 'gte', get_today_start_iso()),
            ('fecha_alerta', 'lt', get_tomorrow_start_iso()),
            ('leida', 'eq', False)
        ])
        st.metric("Alertas Hoy", alertas_hoy, delta=f"{alertas_hoy} sin leer")
    with col3:
        # Calcular fatiga promedio para hoy
        datos_hoy = run_query('datos_fatiga', 
                            filters=[
                                  ('fecha_registro', 'gte', get_today_start_iso()),
                                  ('fecha_registro', 'lt', get_tomorrow_start_iso())
                              ],
                            columns='nivel_fatiga')
        if datos_hoy:
            fatiga_promedio = sum(item['nivel_fatiga'] for item in datos_hoy) / len(datos_hoy)
        else:
            fatiga_promedio = 0
        st.metric("Fatiga Promedio", f"{fatiga_promedio:.1f}/10")
    
    with col4:
        # Operadores únicos con alertas hoy
        alertas_operadores = run_query('alertas_fatiga',
                                     filters=[
                                           ('fecha_alerta', 'gte', get_today_start_iso()),
                                           ('fecha_alerta', 'lt', get_tomorrow_start_iso()),
                                           ('leida', 'eq', False)
                                       ],
                                     columns='operador_id')
        operadores_alerta = len(set(item['operador_id'] for item in alertas_operadores))
        st.metric("Operadores en Alerta", operadores_alerta)
    
    # Gráficos
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Niveles de Fatiga por Operador (Hoy)")
        datos_fatiga = run_query('datos_fatiga',
                               filters=[
                                     ('fecha_registro', 'gte', get_today_start_iso()),
                                     ('fecha_registro', 'lt', get_tomorrow_start_iso())
                                 ],
                               order_by={'column': 'fecha_registro', 'ascending': False},
                               limit=10,
                               columns='operador_id, nivel_fatiga, prediccion_fatiga')
        
        if datos_fatiga:
            # Obtener nombres de operadores
            df_fatiga_data = []
            for dato in datos_fatiga:
                operador = run_query('operadores', 
                                   filters={'id': dato['operador_id']},
                                   columns='nombre')
                if operador:
                    df_fatiga_data.append({
                        'nombre': operador[0]['nombre'],
                        'nivel_fatiga': dato['nivel_fatiga'],
                        'prediccion_fatiga': dato['prediccion_fatiga']
                    })
            
            if df_fatiga_data:
                df_fatiga = pd.DataFrame(df_fatiga_data)
                fig = px.bar(df_fatiga, x='nombre', y='nivel_fatiga', 
                            color='prediccion_fatiga',
                            title="Niveles de Fatiga por Operador",
                            color_discrete_map={
                                'BAJA': 'green',
                                'MEDIA': 'yellow',
                                'ALTA': 'orange',
                                'CRITICA': 'red'
                            })
                st.plotly_chart(fig, width='stretch')
    
    with col2:
        st.subheader("Distribución de Alertas")
        alertas_tipo = run_query('alertas_fatiga',
                               filters=[
                                     ('fecha_alerta', 'gte', get_today_start_iso()),
                                     ('fecha_alerta', 'lt', get_tomorrow_start_iso())
                                 ],
                               columns='tipo_alerta')
        
        if alertas_tipo:
            # Contar por tipo
            conteo_alertas = {}
            for alerta in alertas_tipo:
                tipo = alerta['tipo_alerta']
                conteo_alertas[tipo] = conteo_alertas.get(tipo, 0) + 1
            
            df_alertas = pd.DataFrame([{'tipo_alerta': k, 'count': v} for k, v in conteo_alertas.items()])
            fig = px.pie(df_alertas, values='count', names='tipo_alerta',
                        title="Distribución de Tipos de Alerta",
                        color='tipo_alerta',
                        color_discrete_map={
                            'ADVERTENCIA': 'yellow',
                            'PELIGRO': 'orange',
                            'CRITICA': 'red'
                        })
            st.plotly_chart(fig, width='stretch')
    
    # Últimas alertas
    st.subheader("Últimas Alertas de Fatiga")
    alertas_recientes = run_query('alertas_fatiga',
                                filters={'leida': False},
                                order_by={'column': 'fecha_alerta', 'ascending': False},
                                limit=10)
    
    if alertas_recientes:
        for alerta in alertas_recientes:
            # Obtener datos relacionados
            operador = run_query('operadores', filters={'id': alerta['operador_id']}, columns='nombre')
            maquinaria = run_query('maquinaria', filters={'id': alerta['maquinaria_id']}, columns='tipo')
            
            color_map = {
                'ADVERTENCIA': '🟡',
                'PELIGRO': '🟠',
                'CRITICA': '🔴'
            }
            
            with st.container():
                col1, col2, col3, col4 = st.columns([1, 3, 1, 1])
                with col1:
                    st.write(f"{color_map.get(alerta['tipo_alerta'], '⚪')} **{alerta['tipo_alerta']}**")
                with col2:
                    operador_nombre = operador[0]['nombre'] if operador else 'N/A'
                    maquinaria_tipo = maquinaria[0]['tipo'] if maquinaria else 'N/A'
                    st.write(f"**{operador_nombre}** - {maquinaria_tipo}")
                    st.write(f"{alerta['mensaje']} (Fatiga: {alerta['nivel_fatiga']}/10)")
                with col3:
                    fecha = parse_fecha(alerta['fecha_alerta'])
                    st.write(f"🕐 {fecha.strftime('%H:%M')}")
                with col4: # BOTÓN DE "MARCAR LEÍDA" CORREGIDO
                    if st.button("Marcar Leída", key=f"leida_{alerta['id']}"):
                        run_query('alertas_fatiga', 'update', 
                                data={'leida': True}, 
                                # USAMOS EL FILTRO EN FORMATO LISTA DE TUPLAS PARA UPDATE
                                filters=[('id', 'eq', alerta['id'])]) 
                        st.rerun()
                st.divider()

# Registro de Datos
elif menu == "Registro de Datos":
    st.title("Registro de Datos de Fatiga")
    
    with st.form("registro_fatiga"):
        col1, col2 = st.columns(2)
        
        with col1:
            operadores = run_query("operadores", filters={'estado': 'ACTIVO'})
            operador_dict = {f"{op['nombre']}": op['id'] for op in operadores}
            operador_selected = st.selectbox("Operador", list(operador_dict.keys()))
            
            maquinarias = run_query("maquinaria", filters={'estado': 'OPERATIVA'})
            maquinaria_dict = {f"{maq['tipo']} - {maq['placa']}": maq['id'] for maq in maquinarias}
            maquinaria_selected = st.selectbox("Maquinaria", list(maquinaria_dict.keys()))
            
            nivel_fatiga = st.slider("Nivel de Fatiga (0-10)", 0.0, 10.0, 5.0, 0.1)
            
        with col2:
            ritmo_cardiaco = st.number_input("Ritmo Cardíaco (bpm)", min_value=40, max_value=200, value=80)
            horas_trabajo = st.number_input("Horas de Trabajo", min_value=0.0, max_value=24.0, value=8.0, step=0.5)
            calidad_sueno = st.slider("Calidad de Sueño (0-10)", 0.0, 10.0, 7.0, 0.1)
            nivel_estres = st.slider("Nivel de Estrés (0-10)", 0.0, 10.0, 5.0, 0.1)
        
        # Simular datos de sensores
        temperatura_corporal = st.number_input("Temperatura Corporal (°C)", min_value=35.0, max_value=42.0, value=36.5, step=0.1)
        movimiento_ocular = st.number_input("Movimiento Ocular (Hz)", min_value=0.0, max_value=10.0, value=3.5, step=0.1)
        
        submitted = st.form_submit_button("Registrar Datos y Predecir Fatiga")
        
        if submitted:
            # Predecir nivel de fatiga (modelo simplificado)
            factores = [
                nivel_fatiga * 0.3,
                (max(0, ritmo_cardiaco - 80) / 40) * 2.5,
                (horas_trabajo / 12) * 2.5,
                ((10 - calidad_sueno) / 10) * 1.5,
                nivel_estres * 0.2,
                (max(0, temperatura_corporal - 37) / 2) * 0.5
            ]
            
            riesgo_fatiga = min(10, sum(factores))
            
            if riesgo_fatiga <= 3:
                prediccion = "BAJA"
            elif riesgo_fatiga <= 6:
                prediccion = "MEDIA"
            elif riesgo_fatiga <= 8:
                prediccion = "ALTA"
            else:
                prediccion = "CRITICA"
            
            # Insertar datos
            data = {
                'operador_id': operador_dict[operador_selected],
                'maquinaria_id': maquinaria_dict[maquinaria_selected],
                'fecha_registro': datetime.now().isoformat(),
                'nivel_fatiga': nivel_fatiga,
                'ritmo_cardiaco': ritmo_cardiaco,
                'horas_trabajo': horas_trabajo,
                'calidad_sueno': calidad_sueno,
                'nivel_estres': nivel_estres,
                'temperatura_corporal': temperatura_corporal,
                'movimiento_ocular': movimiento_ocular,
                'prediccion_fatiga': prediccion
            }
            
            result = run_query('datos_fatiga', 'insert', data=data)
            
            # Verificar si generar alerta
            if prediccion in ["ALTA", "CRITICA"]:
                mensaje_alerta = f"Alerta de fatiga {prediccion}. Operador: {operador_selected}"
                data_alerta = {
                    'operador_id': operador_dict[operador_selected],
                    'maquinaria_id': maquinaria_dict[maquinaria_selected],
                    'tipo_alerta': "PELIGRO" if prediccion == "ALTA" else "CRITICA",
                    'mensaje': mensaje_alerta,
                    'nivel_fatiga': nivel_fatiga,
                    'fecha_alerta': datetime.now().isoformat(),
                    'leida': False
                }
                
                run_query('alertas_fatiga', 'insert', data=data_alerta)
                
                st.warning(f"🚨 Alerta generada: {mensaje_alerta}")
            
            st.success("Datos registrados exitosamente!")
            st.info(f"Predicción de fatiga: {prediccion} (Riesgo: {riesgo_fatiga:.1f}/10)")

            # LIMPIAR CACHÉ Y RECARGAR
            st.cache_resource.clear()
            st.cache_data.clear()
            time.sleep(0.5)
            st.rerun()

# Gestión de Operadores
elif menu == "Gestión de Operadores":
    st.title("Gestión de Operadores")
    
    tab1, tab2, tab3 = st.tabs(["Ver Operadores", "Agregar Operador", "Estadísticas"])
    
    with tab1:
        operadores = run_query("operadores", order_by={'column': 'nombre', 'ascending': True})
        if operadores:
            st.dataframe(operadores, width='stretch')
    
    with tab2:
        with st.form("agregar_operador"):
            nombre = st.text_input("Nombre Completo")
            cedula = st.text_input("Cédula")
            email = st.text_input("Email")
            telefono = st.text_input("Teléfono")
            fecha_contratacion = st.date_input("Fecha de Contratación")
            estado = st.selectbox("Estado", ["ACTIVO", "INACTIVO", "VACACIONES"])
            
            submitted = st.form_submit_button("Agregar Operador")
            if submitted:
                data = {
                    'nombre': nombre,
                    'cedula': cedula,
                    'email': email,
                    'telefono': telefono,
                    'fecha_contratacion': fecha_contratacion.isoformat(),
                    'estado': estado
                }
                run_query('operadores', 'insert', data=data)
                st.success("Operador agregado exitosamente!")
    
    with tab3:
        st.subheader("Estadísticas de Operadores")
        total = get_count('operadores')
        activos = get_count('operadores', {'estado': 'ACTIVO'})
        
        # Calcular fatiga promedio
        datos_fatiga = run_query('datos_fatiga', 
                               filters=[
                                     ('fecha_registro', 'gte', get_today_start_iso()),
                                     ('fecha_registro', 'lt', get_tomorrow_start_iso())
                                 ],
                               columns='nivel_fatiga')
        if datos_fatiga:
            fatiga_promedio = sum(item['nivel_fatiga'] for item in datos_fatiga) / len(datos_fatiga)
        else:
            fatiga_promedio = 0
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Operadores", total)
        col2.metric("Operadores Activos", activos)
        col3.metric("Fatiga Promedio", f"{fatiga_promedio:.1f}/10")

# Gestión de Maquinaria
elif menu == "Gestión de Maquinaria":
    st.title("Gestión de Maquinaria")
    
    tab1, tab2 = st.tabs(["Ver Maquinaria", "Agregar Maquinaria"])
    
    with tab1:
        maquinaria = run_query("maquinaria", order_by={'column': 'tipo', 'ascending': True})
        if maquinaria:
            st.dataframe(maquinaria, width='stretch')
    
    with tab2:
        with st.form("agregar_maquinaria"):
            tipo = st.text_input("Tipo de Maquinaria")
            modelo = st.text_input("Modelo")
            placa = st.text_input("Placa")
            estado = st.selectbox("Estado", ["OPERATIVA", "MANTENIMIENTO", "INACTIVA"])
            
            submitted = st.form_submit_button("Agregar Maquinaria")
            if submitted:
                data = {
                    'tipo': tipo,
                    'modelo': modelo,
                    'placa': placa,
                    'estado': estado
                }
                run_query('maquinaria', 'insert', data=data)
                st.success("Maquinaria agregada exitosamente!")

# Asignaciones
elif menu == "Asignaciones":
    st.title("Gestión de Asignaciones")
    
    # Ver asignaciones actuales
    st.subheader("Asignaciones Activas")
    asignaciones = run_query('asignaciones',
                           filters=[
                                ('fecha_asignacion', 'gte', get_today_start_iso()),
                                ('fecha_asignacion', 'lt', get_tomorrow_start_iso())
                            ],
                           order_by={'column': 'turno', 'ascending': True})
    
    if asignaciones:
        # Enriquecer datos con nombres
        asignaciones_enriquecidas = []
        for asignacion in asignaciones:
            operador = run_query('operadores', filters={'id': asignacion['operador_id']}, columns='nombre')
            maquinaria = run_query('maquinaria', filters={'id': asignacion['maquinaria_id']}, columns='tipo,placa')
            
            asignaciones_enriquecidas.append({
                'id': asignacion['id'],
                'operador': operador[0]['nombre'] if operador else 'N/A',
                'maquinaria': maquinaria[0]['tipo'] if maquinaria else 'N/A',
                'placa': maquinaria[0]['placa'] if maquinaria else 'N/A',
                'fecha_asignacion': asignacion['fecha_asignacion'],
                'turno': asignacion['turno'],
                'horas_asignadas': asignacion['horas_asignadas']
            })
        
        st.dataframe(asignaciones_enriquecidas, width='stretch')
    else:
        st.info("No hay asignaciones para hoy")
    
    # Crear nueva asignación
    st.subheader("Nueva Asignación")
    with st.form("nueva_asignacion"):
        col1, col2 = st.columns(2)
        
        with col1:
            operadores = run_query("operadores", filters={'estado': 'ACTIVO'})
            operador_dict = {f"{op['nombre']}": op['id'] for op in operadores}
            operador_selected = st.selectbox("Operador", list(operador_dict.keys()))
            
            fecha_asignacion = st.date_input("Fecha de Asignación")
        
        with col2:
            maquinarias = run_query("maquinaria", filters={'estado': 'OPERATIVA'})
            maquinaria_dict = {f"{maq['tipo']} - {maq['placa']}": maq['id'] for maq in maquinarias}
            maquinaria_selected = st.selectbox("Maquinaria", list(maquinaria_dict.keys()))
            
            turno = st.selectbox("Turno", ["MAÑANA", "TARDE", "NOCHE"])
            horas_asignadas = st.number_input("Horas Asignadas", min_value=1, max_value=12, value=8)
        
        submitted = st.form_submit_button("Crear Asignación")
        if submitted:
            data = {
                'operador_id': operador_dict[operador_selected],
                'maquinaria_id': maquinaria_dict[maquinaria_selected],
                'fecha_asignacion': fecha_asignacion.isoformat(),
                'turno': turno,
                'horas_asignadas': horas_asignadas
            }
            run_query('asignaciones', 'insert', data=data)
            st.success("Asignación creada exitosamente!")

# Alertas
elif menu == "Alertas":
    st.title("Gestión de Alertas")
    
    tab1, tab2 = st.tabs(["Alertas Activas", "Historial de Alertas"])
    
    with tab1:
        alertas = run_query('alertas_fatiga',
                          filters={'leida': False},
                          order_by={'column': 'fecha_alerta', 'ascending': False})
        
        if alertas:
            for alerta in alertas:
                # Obtener datos relacionados
                operador = run_query('operadores', filters={'id': alerta['operador_id']}, columns='nombre')
                maquinaria = run_query('maquinaria', filters={'id': alerta['maquinaria_id']}, columns='tipo')
                
                with st.container():
                    col1, col2, col3, col4 = st.columns([1, 3, 1, 1])
                    
                    with col1:
                        color = "🔴" if alerta['tipo_alerta'] == 'CRITICA' else "🟠" if alerta['tipo_alerta'] == 'PELIGRO' else "🟡"
                        st.write(f"{color} **{alerta['tipo_alerta']}**")
                    
                    with col2:
                        operador_nombre = operador[0]['nombre'] if operador else 'N/A'
                        maquinaria_tipo = maquinaria[0]['tipo'] if maquinaria else 'N/A'
                        st.write(f"**{operador_nombre}** - {maquinaria_tipo}")
                        st.write(f"{alerta['mensaje']}")
                        st.write(f"📊 Fatiga: {alerta['nivel_fatiga']}/10")
                    
                    with col3:
                        fecha = parse_fecha(alerta['fecha_alerta'])
                        st.write(f"🕐 {fecha.strftime('%H:%M')}")
                    
                    with col4:
                        if st.button("Marcar Leída", key=f"leida_{alerta['id']}"):
                            run_query('alertas_fatiga', 'update', 
                                    data={'leida': True}, 
                                    filters=[('id', 'eq', alerta['id'])])
                            st.rerun()
                    
                    st.divider()
        else:
            st.success("🎉 No hay alertas activas")
    
    with tab2:
        historial = run_query('alertas_fatiga',
                            order_by={'column': 'fecha_alerta', 'ascending': False},
                            limit=50)
        
        if historial:
            # Enriquecer datos
            historial_enriquecido = []
            for alerta in historial:
                operador = run_query('operadores', filters={'id': alerta['operador_id']}, columns='nombre')
                maquinaria = run_query('maquinaria', filters={'id': alerta['maquinaria_id']}, columns='tipo')
                
                historial_enriquecido.append({
                    'tipo_alerta': alerta['tipo_alerta'],
                    'operador': operador[0]['nombre'] if operador else 'N/A',
                    'maquinaria': maquinaria[0]['tipo'] if maquinaria else 'N/A',
                    'mensaje': alerta['mensaje'],
                    'nivel_fatiga': alerta['nivel_fatiga'],
                    'fecha_alerta': alerta['fecha_alerta'],
                    'leida': alerta['leida'],
                    'accion_tomada': alerta.get('accion_tomada', '')
                })
            
            st.dataframe(historial_enriquecido, width='stretch')

# Reportes
elif menu == "Reportes":
    st.title("Reportes y Análisis")
    
    col1, col2 = st.columns(2)
    with col1:
        fecha_inicio = st.date_input("Fecha Inicio")
    with col2:
        fecha_fin = st.date_input("Fecha Fin")
    
    if st.button("Generar Reporte"):
        # Reporte de fatiga por operador
        st.subheader("Reporte de Fatiga por Operador")
        
        # Obtener todos los datos en el rango de fechas
        datos_fatiga = run_query('datos_fatiga',
                               filters={'fecha_registro': f'{fecha_inicio} to {fecha_fin}'},
                               columns='operador_id, nivel_fatiga, prediccion_fatiga')
        
        if datos_fatiga:
            # Agrupar por operador
            operadores_stats = {}
            for dato in datos_fatiga:
                op_id = dato['operador_id']
                if op_id not in operadores_stats:
                    operadores_stats[op_id] = {
                        'niveles': [],
                        'criticas': 0,
                        'altas': 0
                    }
                
                operadores_stats[op_id]['niveles'].append(dato['nivel_fatiga'])
                if dato['prediccion_fatiga'] == 'CRITICA':
                    operadores_stats[op_id]['criticas'] += 1
                elif dato['prediccion_fatiga'] == 'ALTA':
                    operadores_stats[op_id]['altas'] += 1
            
            # Crear reporte final
            reporte_data = []
            for op_id, stats in operadores_stats.items():
                operador = run_query('operadores', filters={'id': op_id}, columns='nombre')
                if operador:
                    fatiga_promedio = sum(stats['niveles']) / len(stats['niveles'])
                    reporte_data.append({
                        'nombre': operador[0]['nombre'],
                        'fatiga_promedio': fatiga_promedio,
                        'alertas_criticas': stats['criticas'],
                        'alertas_altas': stats['altas']
                    })
            
            if reporte_data:
                df_reporte = pd.DataFrame(reporte_data)
                st.dataframe(df_reporte, width='stretch')
                
                # Gráfico de fatiga promedio
                fig = px.bar(df_reporte, x='nombre', y='fatiga_promedio',
                            title="Fatiga Promedio por Operador",
                            color='fatiga_promedio',
                            color_continuous_scale='RdYlGn_r')
                st.plotly_chart(fig,width='stretch')
        
        # Tendencias temporales
        st.subheader("Tendencias de Fatiga")
        tendencias_data = run_query('datos_fatiga',
                                  filters={'fecha_registro': f'{fecha_inicio} to {fecha_fin}'},
                                  columns='fecha_registro, nivel_fatiga')
        
        if tendencias_data:
            # Procesar datos para tendencias
            df_tendencias = pd.DataFrame(tendencias_data)
            df_tendencias['fecha'] = pd.to_datetime(df_tendencias['fecha_registro']).dt.date
            tendencias_agrupadas = df_tendencias.groupby('fecha')['nivel_fatiga'].mean().reset_index()
            
            fig = px.line(tendencias_agrupadas, x='fecha', y='nivel_fatiga',
                         title="Evolución de la Fatiga Promedio",
                         markers=True)
            st.plotly_chart(fig, width='stretch')

        # Exportar resultados
        st.subheader("Exportar Reporte")

        if 'df_reporte' in locals() and not df_reporte.empty:
            col1, col2 = st.columns(2)

            with col1:
                # Exportar a Excel
                excel_name = f"reporte_fatiga_{fecha_inicio}_{fecha_fin}.xlsx"
                df_reporte.to_excel(excel_name, index=False)
                with open(excel_name, "rb") as file:
                    st.download_button(
                        label="📊 Descargar en Excel",
                        data=file,
                        file_name=excel_name,
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )

            with col2:
                # Exportar a PDF
                pdf_name = f"reporte_fatiga_{fecha_inicio}_{fecha_fin}.pdf"

                def generar_pdf():
                    doc = SimpleDocTemplate(pdf_name, pagesize=A4)
                    styles = getSampleStyleSheet()
                    elements = []

                    titulo = Paragraph(
                        f"<b>Reporte de Fatiga por Operador</b><br/>{fecha_inicio} al {fecha_fin}",
                        styles["Title"]
                    )
                    elements.append(titulo)
                    elements.append(Spacer(1, 20))

                    # Tabla de resultados
                    data = [df_reporte.columns.tolist()] + df_reporte.values.tolist()
                    table = Table(data, hAlign='LEFT')
                    table.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
                        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
                        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                        ('BOTTOMPADDING', (0, 0), (-1, 0), 10),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                    ]))
                    elements.append(table)
                    elements.append(Spacer(1, 15))

                    promedio_global = df_reporte['fatiga_promedio'].mean()
                    resumen = Paragraph(
                        f"Promedio global de fatiga: <b>{promedio_global:.2f}/10</b><br/>"
                        f"Operadores con riesgo crítico: <b>{df_reporte['alertas_criticas'].sum()}</b>",
                        styles["Normal"]
                    )
                    elements.append(resumen)

                    doc.build(elements)
                    return pdf_name

                pdf_path = generar_pdf()
                with open(pdf_path, "rb") as pdf_file:
                    st.download_button(
                        label="🧾 Descargar en PDF",
                        data=pdf_file,
                        file_name=pdf_name,
                        mime="application/pdf"
                    )

    else:
        st.warning("⚠️ Selecciona un rango de fechas válido antes de generar el reporte.")

# =====================================================
# BLOQUE FINAL DE EJECUCIÓN
# =====================================================
if __name__ == "__main__":
    st.sidebar.info("Desarrollado por Equipo de Monitoreo · © 2025")

    # Verificar conexión
    if supabase:
        try:
            # Intentar una consulta simple para verificar la conexión
            test_query = run_query('operadores', limit=1)
            st.sidebar.success("✅ Conexión establecida con Supabase")
        except Exception as e:
            st.sidebar.error(f"❌ Error de conexión: {e}")
    else:
        st.sidebar.error("❌ No se pudo conectar a Supabase")

    st.sidebar.markdown("---")
    st.sidebar.markdown(
        """
        **Instrucciones rápidas:**
        - Usa *Registro de Datos* para ingresar valores manualmente o desde sensores.
        - Las *Alertas* se generan automáticamente cuando el nivel de fatiga supera el umbral.
        - En *Reportes*, puedes analizar tendencias y generar gráficos de evolución.
        """
    )

    st.sidebar.code("streamlit run app.py", language="bash")
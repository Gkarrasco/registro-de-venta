import streamlit as st
import pandas as pd
import hashlib
import urllib.parse
from datetime import datetime
from supabase import create_client


st.set_page_config(page_title="Mi Punto de Venta", layout="centered")
ARCHIVO_USUARIOS = "usuarios.json"

st.markdown("""
    <style>
    /* Botones más altos y fáciles de presionar en celular */
    div.stButton > button, div.stDownloadButton > button, div.stLinkButton > a {
        min-height: 48px !important;
        font-size: 16px !important;
        font-weight: 600 !important;
        border-radius: 10px !important;
    }
    /* Cajas de búsqueda y texto más amplias */
    div[data-baseweb="input"] > div {
        min-height: 46px !important;
        font-size: 16px !important;
    }
    /* Agrandar barra superior de herramientas de las tablas (lupa y descarga) */
    [data-testid="stElementToolbar"] button {
        transform: scale(1.3) !important;
        margin: 0 6px !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- CONEXIÓN A SUPABASE ---
@st.cache_resource
def init_supabase():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
    return create_client(url, key)

supabase = init_supabase()

# --- CREDENCIALES DEL SUPERADMIN Y CATÁLOGO MAESTRO ---
SUPERADMIN_USER = st.secrets["SUPERADMIN_USER"]
SUPERADMIN_PASS = st.secrets["SUPERADMIN_PASS"]
USUARIO_CATALOGO_MAESTRO = "13006492"



# --- FUNCIONES DE SEGURIDAD Y USUARIOS ---
def encriptar_pass(password):
    return hashlib.sha256(password.encode()).hexdigest()

def cargar_usuarios():
    res = supabase.table("archivos_jafra").select("contenido").eq("nombre_archivo", ARCHIVO_USUARIOS).execute()
    return res.data[0]["contenido"] if res.data else {}

def guardar_usuarios(usuarios):
    supabase.table("archivos_jafra").upsert({
        "nombre_archivo": ARCHIVO_USUARIOS,
        "contenido": usuarios
    }, on_conflict="nombre_archivo").execute()


# --- FUNCIONES DE BASE DE DATOS POR USUARIO ---
def obtener_archivo_usuario(usuario):
    user_limpio = "".join(c for c in usuario.lower() if c.isalnum())
    return f"datos_{user_limpio}.json"

def cargar_datos(archivo):
    res = supabase.table("archivos_jafra").select("contenido").eq("nombre_archivo", archivo).execute()
    return res.data[0]["contenido"] if res.data else None

def guardar_datos(archivo, datos):
    supabase.table("archivos_jafra").upsert({
        "nombre_archivo": archivo,
        "contenido": datos
    }, on_conflict="nombre_archivo").execute()

def estructura_base(precargar=True):
    if precargar:
        archivo_maestro = obtener_archivo_usuario(USUARIO_CATALOGO_MAESTRO)
        datos_maestro = cargar_datos(archivo_maestro)
        
        if datos_maestro and datos_maestro.get("productos"):
            productos_sin_stock = []
            for p in datos_maestro["productos"]:
                productos_sin_stock.append({
                    "codigo": p["codigo"],
                    "nombre": p["nombre"],
                    "costo": float(p.get("costo", 0.0)),
                    "precio": float(p.get("precio", 0.0)),
                    "stock": 0
                })
            return {
                "productos": productos_sin_stock,
                "clientes": [],
                "movimientos": []
            }
            
        return {
            "productos": [
                {"codigo": "10101", "nombre": "Navigo Homme 100ml", "costo": 428.0, "precio": 856.0, "stock": 0},
                {"codigo": "20201", "nombre": "Royal Jelly Suero 30ml", "costo": 275.0, "precio": 550.0, "stock": 0},
            ],
            "clientes": [],
            "movimientos": []
        }
    return {"productos": [], "clientes": [], "movimientos": []}

def sincronizar_catalogo_a_usuario(usuario_destino):
    if usuario_destino == USUARIO_CATALOGO_MAESTRO:
        return 0, 0

    archivo_maestro = obtener_archivo_usuario(USUARIO_CATALOGO_MAESTRO)
    datos_maestro = cargar_datos(archivo_maestro)
    if not datos_maestro or not datos_maestro.get("productos"):
        return None, None

    archivo_destino = obtener_archivo_usuario(usuario_destino)
    datos_destino = cargar_datos(archivo_destino) or estructura_base(precargar=False)

    mapa_destino = {str(p["codigo"]).strip(): p for p in datos_destino.get("productos", [])}
    nuevos, actualizados = 0, 0

    for p_m in datos_maestro["productos"]:
        cod = str(p_m["codigo"]).strip()
        if cod in mapa_destino:
            mapa_destino[cod]["nombre"] = str(p_m["nombre"]).strip()
            mapa_destino[cod]["costo"] = float(p_m.get("costo", 0.0))
            mapa_destino[cod]["precio"] = float(p_m.get("precio", 0.0))
            actualizados += 1
        else:
            datos_destino["productos"].append({
                "codigo": cod,
                "nombre": str(p_m["nombre"]).strip(),
                "costo": float(p_m.get("costo", 0.0)),
                "precio": float(p_m.get("precio", 0.0)),
                "stock": 0
            })
            nuevos += 1

    datos_destino["productos"] = sorted(datos_destino["productos"], key=lambda x: str(x["nombre"]).lower())
    guardar_datos(archivo_destino, datos_destino)
    return nuevos, actualizados


# --- PANTALLA DE LOGIN ---
if "usuario_actual" not in st.session_state:
    st.session_state["usuario_actual"] = None
if "es_superadmin" not in st.session_state:
    st.session_state["es_superadmin"] = False

if not st.session_state["usuario_actual"]:
    st.title("🔐 Acceso al Sistema")
    st.caption("Ingresa con tu cuenta de Consultora o Superadmin.")
    
    usuarios = cargar_usuarios()

    with st.form("form_login"):
        user_in = st.text_input("Usuario").strip().lower()
        pass_in = st.text_input("Contraseña", type="password")
        
        if st.form_submit_button("Entrar", type="primary"):
            if user_in == SUPERADMIN_USER.lower() and pass_in == SUPERADMIN_PASS:
                st.session_state["usuario_actual"] = SUPERADMIN_USER
                st.session_state["es_superadmin"] = True
                st.rerun()
            elif user_in in usuarios and usuarios[user_in]["password"] == encriptar_pass(pass_in):
                st.session_state["usuario_actual"] = user_in
                st.session_state["es_superadmin"] = False
                st.rerun()
            else:
                st.error("Usuario o contraseña incorrectos.")
    st.stop()


# ==============================================================================
# PANEL EXCLUSIVO DE SUPERADMIN (ALTA Y GESTIÓN DE CONSULTORAS)
# ==============================================================================
if st.session_state["es_superadmin"]:
    with st.sidebar:
        st.markdown("### 🛡️ Modo Superadmin")
        if st.button("🚪 Cerrar Sesión", use_container_width=True):
            st.session_state["usuario_actual"] = None
            st.session_state["es_superadmin"] = False
            st.rerun()

    st.title("🛡️ Panel de Superadmin - Gestión de Cuentas")
    usuarios = cargar_usuarios()

    tab_alta, tab_lista, tab_catalogo = st.tabs([
        "➕ Dar de Alta Consultora", 
        "📋 Cuentas Registradas", 
        "📦 Catálogo Maestro"
    ])

    with tab_alta:
        st.subheader("Registrar Nueva Cuenta")
        with st.form("form_alta_consultora"):
            c1, c2 = st.columns(2)
            nuevo_user = c1.text_input("Usuario de acceso (sin espacios)").strip().lower()
            nombre_completo = c2.text_input("Nombre de la Consultora / Cliente").strip()
            nueva_pass = st.text_input("Contraseña inicial", type="password")
            
            opcion_inicio = st.radio(
                "Configuración inicial de su base de datos:",
                [
                    "Desde cero (inventario y clientes vacíos)", 
                    f"Precargada (con todo el catálogo de '{USUARIO_CATALOGO_MAESTRO}' sin existencias)"
                ]
            )

            if st.form_submit_button("Crear Cuenta y Base de Datos", type="primary"):
                if not nuevo_user or not nueva_pass:
                    st.warning("Debes asignar un usuario y una contraseña.")
                elif nuevo_user == SUPERADMIN_USER.lower() or nuevo_user in usuarios:
                    st.error("Ese nombre de usuario ya está en uso. Elige otro.")
                else:
                    usuarios[nuevo_user] = {
                        "nombre": nombre_completo if nombre_completo else nuevo_user.capitalize(),
                        "password": encriptar_pass(nueva_pass),
                        "fecha_alta": datetime.now().strftime("%d/%m/%Y %H:%M")
                    }
                    guardar_usuarios(usuarios)

                    archivo_nuevo = obtener_archivo_usuario(nuevo_user)
                    usar_precarga = "Precargada" in opcion_inicio
                    guardar_datos(archivo_nuevo, estructura_base(precargar=usar_precarga))

                    st.success(f"¡Cuenta '{nuevo_user}' creada con éxito y lista para usar!")

    with tab_lista:
        st.subheader("Cuentas Activas en el Sistema")
        if not usuarios:
            st.info("Aún no has dado de alta ninguna cuenta.")
        else:
            lista_resumen = []
            for u_key, u_info in usuarios.items():
                arch = obtener_archivo_usuario(u_key)
                datos_u = cargar_datos(arch) or {"productos": [], "clientes": [], "movimientos": []}
                lista_resumen.append({
                    "Usuario": u_key,
                    "Nombre": u_info.get("nombre", u_key),
                    "Fecha Alta": u_info.get("fecha_alta", "N/A"),
                    "Productos": len(datos_u.get("productos", [])),
                    "Clientes": len(datos_u.get("clientes", [])),
                    "Archivo BD": arch
                })
            st.dataframe(pd.DataFrame(lista_resumen), use_container_width=True, hide_index=True)

            st.divider()
            st.markdown("#### 🔧 Administrar Cuenta Existente")
            user_editar = st.selectbox("Selecciona una cuenta", list(usuarios.keys()))
            
            col_reset_pass, col_reset_bd, col_del = st.columns(3)
            
            with col_reset_pass:
                nueva_clave = st.text_input("Nueva contraseña", type="password", key="new_p_admin")
                if st.button("🔑 Cambiar Contraseña", use_container_width=True):
                    if nueva_clave:
                        usuarios[user_editar]["password"] = encriptar_pass(nueva_clave)
                        guardar_usuarios(usuarios)
                        st.success(f"Contraseña actualizada para '{user_editar}'.")
                    else:
                        st.warning("Escribe una nueva contraseña.")

            with col_reset_bd:
                st.write("")
                st.write("")
                if st.button("🗑️ Reiniciar BD a Cero", use_container_width=True):
                    arch_u = obtener_archivo_usuario(user_editar)
                    guardar_datos(arch_u, estructura_base(precargar=False))
                    st.success(f"Base de datos de '{user_editar}' vaciada.")

            with col_del:
                st.write("")
                st.write("")
                if st.button("❌ Eliminar Cuenta", type="primary", use_container_width=True):
                    arch_u = obtener_archivo_usuario(user_editar)
                    supabase.table("archivos_jafra").delete().eq("nombre_archivo", arch_u).execute()
                    del usuarios[user_editar]
                    guardar_usuarios(usuarios)
                    st.success(f"Cuenta '{user_editar}' eliminada.")
                    st.rerun()

            st.divider()
            st.markdown("#### 🔄 Sincronizar Catálogo Maestro (Precios y Nuevos)")
            st.caption(f"Copia precios actuales y productos nuevos (con stock 0) desde `{USUARIO_CATALOGO_MAESTRO}` sin tocar las existencias actuales.")

            col_sync_uno, col_sync_todos = st.columns(2)

            with col_sync_uno:
                if st.button(f"🔄 Sincronizar solo a '{user_editar}'", use_container_width=True):
                    if user_editar == USUARIO_CATALOGO_MAESTRO:
                        st.info("Esa es tu cuenta maestra; ya tiene el catálogo actualizado.")
                    else:
                        nuevos, act = sincronizar_catalogo_a_usuario(user_editar)
                        if nuevos is None:
                            st.error(f"No se encontró catálogo en la cuenta maestra '{USUARIO_CATALOGO_MAESTRO}'.")
                        else:
                            st.success(f"¡Listo! '{user_editar}': {nuevos} productos nuevos y {act} actualizados.")
                            st.rerun()

            with col_sync_todos:
                if st.button("🌐 Sincronizar a TODAS las cuentas", type="primary", use_container_width=True):
                    total_cuentas = 0
                    for u_key in usuarios.keys():
                        if u_key != USUARIO_CATALOGO_MAESTRO:
                            n, a = sincronizar_catalogo_a_usuario(u_key)
                            if n is not None:
                                total_cuentas += 1
                    if total_cuentas > 0:
                        st.success(f"¡Catálogo sincronizado en {total_cuentas} cuenta(s) con éxito!")
                        st.rerun()
                    else:
                        st.warning(f"No hubo cuentas para actualizar o '{USUARIO_CATALOGO_MAESTRO}' está vacío.")

    with tab_catalogo:
        st.subheader(f"📦 Gestión del Catálogo Maestro ({USUARIO_CATALOGO_MAESTRO})")
        st.caption("Actualiza aquí los precios y productos nuevos directamente en la cuenta maestra sin salir de Superadmin.")

        archivo_maestro = obtener_archivo_usuario(USUARIO_CATALOGO_MAESTRO)
        datos_maestro = cargar_datos(archivo_maestro) or estructura_base(precargar=False)

        # 1. Subida masiva de Excel / CSV al Catálogo Maestro
        st.markdown("#### 📥 Actualizar desde Excel / CSV")
        st.info("Las claves existentes actualizarán su descripción, costo y precio (conservando su stock). Las claves nuevas se anexarán.")
        
        archivo_excel_maestro = st.file_uploader(
            "Selecciona tu archivo de catálogo (.csv o .xlsx)", 
            type=["csv", "xlsx"], 
            key="uploader_maestro_admin"
        )

        if archivo_excel_maestro is not None:
            try:
                if archivo_excel_maestro.name.endswith(".csv"):
                    df_imp_m = pd.read_csv(archivo_excel_maestro, dtype={"codigo": str})
                else:
                    df_imp_m = pd.read_excel(archivo_excel_maestro, dtype={"codigo": str})

                columnas_req = {"codigo", "nombre", "costo", "precio"}
                if not columnas_req.issubset(set(df_imp_m.columns)):
                    st.error("El archivo debe incluir al menos las columnas: codigo, nombre, costo, precio")
                else:
                    if st.button("🚀 Actualizar Catálogo Maestro", type="primary", use_container_width=True):
                        mapa_m = {str(p["codigo"]).strip(): p for p in datos_maestro.get("productos", [])}
                        nuevos_m, act_m = 0, 0
                        for _, fila in df_imp_m.iterrows():
                            cod_s = str(fila["codigo"]).strip()
                            if not cod_s or cod_s.lower() == "nan":
                                continue
                            if cod_s in mapa_m:
                                mapa_m[cod_s]["nombre"] = str(fila["nombre"]).strip()
                                mapa_m[cod_s]["costo"] = float(fila["costo"])
                                mapa_m[cod_s]["precio"] = float(fila["precio"])
                                act_m += 1
                            else:
                                stock_nuevo = int(fila["stock"]) if "stock" in df_imp_m.columns and pd.notna(fila["stock"]) else 0
                                datos_maestro["productos"].append({
                                    "codigo": cod_s,
                                    "nombre": str(fila["nombre"]).strip(),
                                    "costo": float(fila["costo"]),
                                    "precio": float(fila["precio"]),
                                    "stock": stock_nuevo
                                })
                                nuevos_m += 1
                        datos_maestro["productos"] = sorted(datos_maestro["productos"], key=lambda x: str(x["nombre"]).lower())
                        guardar_datos(archivo_maestro, datos_maestro)
                        st.success(f"¡Catálogo Maestro actualizado! {nuevos_m} productos nuevos anexados y {act_m} actualizados.")
                        st.rerun()
            except Exception as e:
                st.error(f"Error al procesar el archivo: {e}")

        st.divider()
        # 2. Vista rápida, buscador y descarga del Catálogo Maestro
        st.markdown(f"#### 📋 Productos en Catálogo Maestro ({len(datos_maestro.get('productos', []))})")
        
        if datos_maestro.get("productos"):
            busq_m = st.text_input("🔍 Buscar en Catálogo Maestro:", placeholder="Código o nombre...", key="busq_maestro_admin").strip().lower()
            df_m_vista = pd.DataFrame(datos_maestro["productos"])[["codigo", "nombre", "costo", "precio", "stock"]]
            df_m_vista = df_m_vista.sort_values(by="nombre", key=lambda col: col.astype(str).str.lower()).reset_index(drop=True)

            if busq_m:
                mask_m = (
                    df_m_vista["codigo"].astype(str).str.lower().str.contains(busq_m, na=False) |
                    df_m_vista["nombre"].astype(str).str.lower().str.contains(busq_m, na=False)
                )
                df_m_vista = df_m_vista[mask_m]

            st.dataframe(
                df_m_vista,
                use_container_width=True,
                hide_index=True,
                column_config={
                    "codigo": "Código",
                    "nombre": "Descripción",
                    "costo": st.column_config.NumberColumn("Costo ($)", format="$%.2f"),
                    "precio": st.column_config.NumberColumn("Precio Catálogo ($)", format="$%.2f"),
                    "stock": "Stock Maestro"
                }
            )

            csv_maestro_dl = df_m_vista.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 Descargar Catálogo Maestro en CSV",
                data=csv_maestro_dl,
                file_name=f"catalogo_maestro_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("El catálogo maestro aún está vacío. Sube tu archivo Excel arriba para llenarlo.")

    st.stop()


# ==============================================================================
# SISTEMA PRINCIPAL (CONSULTORAS AUTENTICADAS)
# ==============================================================================
usuario = st.session_state["usuario_actual"]
usuarios = cargar_usuarios()
nombre_mostrar = usuarios.get(usuario, {}).get("nombre", usuario.capitalize())

ARCHIVO_DATOS = obtener_archivo_usuario(usuario)
datos = cargar_datos(ARCHIVO_DATOS)

if datos is None:
    datos = estructura_base(precargar=False)
    guardar_datos(ARCHIVO_DATOS, datos)

with st.sidebar:
    st.markdown(f"### 👤 Bienvenida: **{nombre_mostrar}**")
    st.caption(f"Usuario: `{usuario}`")
    if st.button("🚪 Cerrar Sesión", use_container_width=True):
        st.session_state["usuario_actual"] = None
        st.session_state["carrito"] = []
        if "ultima_nota" in st.session_state:
            del st.session_state["ultima_nota"]
        if "ultimo_recibo" in st.session_state:
            del st.session_state["ultimo_recibo"]
        st.rerun()
    
    st.divider()
    with st.expander("⚙️ Opciones de Base de Datos"):
        st.caption("Reiniciar mi información:")
        if st.button("🔄 Cargar Catálogo Base (Stock 0)", use_container_width=True):
            datos = estructura_base(precargar=True)
            guardar_datos(ARCHIVO_DATOS, datos)
            st.rerun()
        if st.button("🗑️ Vaciar Todo (Iniciar de Cero)", use_container_width=True):
            datos = estructura_base(precargar=False)
            guardar_datos(ARCHIVO_DATOS, datos)
            st.rerun()


# --- INTERFAZ PRINCIPAL ---
st.subheader("🛍️ Mi Punto de Venta")

col1, col2, col3 = st.columns(3)
total_inventario = sum(p["precio"] * p["stock"] for p in datos["productos"])
total_por_cobrar = sum(c["saldo"] for c in datos["clientes"])
total_unidades = sum(p["stock"] for p in datos["productos"])

col1.metric("Valor Catálogo en Stock", f"${total_inventario:,.2f}")
col2.metric("Por Cobrar (Créditos)", f"${total_por_cobrar:,.2f}")
col3.metric("Productos Disponibles", f"{total_unidades} pzas")

st.divider()

tab_ventas, tab_abonos, tab_inventario, tab_clientes, tab_historial = st.tabs([
    "🛒 Registrar Venta", "💵 Registrar Abono", "📦 Inventario", "👥 Clientes", "📊 Historial y Ganancias"
])


# 1. PESTAÑA DE VENTAS
with tab_ventas:
    st.subheader("Nueva Nota de Venta")
    
    if "carrito" not in st.session_state:
        st.session_state["carrito"] = []

    productos_con_stock = [p for p in datos["productos"] if p["stock"] > 0]
    
    if not productos_con_stock or not datos["clientes"]:
        st.warning("Asegúrate de tener al menos un producto con stock disponible y un cliente registrado.")
    else:
        busqueda_venta = st.text_input(
            "🔍 Buscar producto por clave o nombre:",
            placeholder="Escribe código o descripción (ej. 10101, Navigo...)",
            key="buscar_prod_venta"
        ).strip().lower()

        en_carrito = {item["codigo"]: item["cantidad"] for item in st.session_state["carrito"]}
        opciones_disp = []
        mapa_disp = {}
        
        productos_ordenados = sorted(productos_con_stock, key=lambda x: str(x["nombre"]).lower())

        for p in productos_ordenados:
            disponible_real = p["stock"] - en_carrito.get(p["codigo"], 0)
            if disponible_real > 0:
                cod_str = str(p["codigo"]).lower()
                nom_str = str(p["nombre"]).lower()
                
                if not busqueda_venta or (busqueda_venta in cod_str or busqueda_venta in nom_str):
                    etiqueta = f"{p['codigo']} - {p['nombre']} (${p['precio']:,.2f}) | Disp: {disponible_real}"
                    opciones_disp.append(etiqueta)
                    mapa_disp[etiqueta] = (p, disponible_real)

        if opciones_disp:
            prod_sel = st.selectbox(
                f"Selecciona producto ({len(opciones_disp)} encontrados)", 
                opciones_disp, 
                key="sel_prod_carrito"
            )
            prod_obj, max_disp = mapa_disp[prod_sel]
            
            c1, c2, c3 = st.columns([1, 1, 1])
            cant_agregar = c1.number_input("Cantidad", min_value=1, max_value=int(max_disp), step=1, key="cant_carrito")
            precio_venta_unit = c2.number_input(
                "Precio Venta ($)", 
                min_value=0.0, 
                value=float(prod_obj["precio"]), 
                step=10.0,
                key=f"precio_unit_{prod_obj['codigo']}"
            )
            
            c3.write("")
            c3.write("")
            if c3.button("➕ Agregar", use_container_width=True):
                encontrado = False
                for item in st.session_state["carrito"]:
                    if item["codigo"] == prod_obj["codigo"]:
                        item["cantidad"] += cant_agregar
                        item["precio"] = float(precio_venta_unit)
                        item["subtotal"] = item["cantidad"] * item["precio"]
                        encontrado = True
                        break
                if not encontrado:
                    st.session_state["carrito"].append({
                        "codigo": prod_obj["codigo"],
                        "nombre": prod_obj["nombre"],
                        "precio_lista": float(prod_obj["precio"]),
                        "precio": float(precio_venta_unit),
                        "costo": float(prod_obj.get("costo", 0.0)),
                        "cantidad": cant_agregar,
                        "subtotal": float(precio_venta_unit) * cant_agregar
                    })
                st.rerun()
        elif busqueda_venta:
            st.warning(f"No se encontraron productos disponibles con '{busqueda_venta}'.")
        else:
            st.info("Ya agregaste todo el stock disponible al carrito actual.")

        if st.session_state["carrito"]:
            st.markdown("#### 🛍️ Productos en esta nota (puedes editar precio unitario en la tabla):")
            df_carrito_base = pd.DataFrame(st.session_state["carrito"])[["codigo", "nombre", "cantidad", "precio", "subtotal"]]
            
            df_carrito_edit = st.data_editor(
                df_carrito_base,
                use_container_width=True,
                hide_index=True,
                key="editor_carrito_venta",
                disabled=["codigo", "nombre", "cantidad", "subtotal"],
                column_config={
                    "codigo": "Código",
                    "nombre": "Producto",
                    "cantidad": "Cant.",
                    "precio": st.column_config.NumberColumn("Precio Unit. ($)", min_value=0.0, format="$%.2f"),
                    "subtotal": st.column_config.NumberColumn("Subtotal ($)", format="$%.2f")
                }
            )
            
            hubo_cambio_precio = False
            for idx, row in df_carrito_edit.iterrows():
                nuevo_p = float(row["precio"])
                if abs(st.session_state["carrito"][idx]["precio"] - nuevo_p) > 0.001:
                    st.session_state["carrito"][idx]["precio"] = nuevo_p
                    st.session_state["carrito"][idx]["subtotal"] = nuevo_p * st.session_state["carrito"][idx]["cantidad"]
                    hubo_cambio_precio = True
            if hubo_cambio_precio:
                st.rerun()
            
            subtotal_nota = sum(item["subtotal"] for item in st.session_state["carrito"])
            # --- SECCIÓN DE DESCUENTO GENERAL ---
            st.markdown("#### 🏷️ Descuento Adicional a la Nota")
            col_desc_tipo, col_desc_val = st.columns(2)
            tipo_descuento = col_desc_tipo.radio(
                "Tipo de descuento", 
                ["Sin descuento", "Porcentaje (%)", "Monto fijo ($)"], 
                horizontal=True, 
                key="tipo_desc_nota"
            )
            
            monto_descuento = 0.0
            if tipo_descuento == "Porcentaje (%)":
                pct_desc = col_desc_val.number_input("Porcentaje (%)", min_value=0.0, max_value=100.0, value=0.0, step=5.0, key="pct_desc_nota")
                monto_descuento = round(subtotal_nota * (pct_desc / 100.0), 2)
            elif tipo_descuento == "Monto fijo ($)":
                monto_descuento = col_desc_val.number_input("Descuento ($)", min_value=0.0, max_value=float(subtotal_nota), value=0.0, step=10.0, key="fijo_desc_nota")
            
            total_nota = max(0.0, subtotal_nota - monto_descuento)
            
            if monto_descuento > 0:
                st.write(f"Subtotal: **${subtotal_nota:,.2f}** | Descuento: **-${monto_descuento:,.2f}**")
            st.markdown(f"### Total a Cobrar: **${total_nota:,.2f}**")
            
            col_cli, col_pago = st.columns(2)
            cliente_sel = col_cli.selectbox("Cliente", [c["nombre"] for c in datos["clientes"]], key="cli_nota")
            tipo_venta = col_pago.radio("Tipo de Pago", ["Contado", "Crédito (Fiado)"], horizontal=True, key="pago_nota")
            
            btn_cobrar, btn_vaciar = st.columns([2, 1])
            
            if btn_cobrar.button("✅ Finalizar y Cobrar Nota", type="primary", use_container_width=True):
                for item in st.session_state["carrito"]:
                    for p in datos["productos"]:
                        if p["codigo"] == item["codigo"]:
                            p["stock"] -= item["cantidad"]
                            break
                
                tel_cliente = ""
                saldo_final = 0.0
                for c in datos["clientes"]:
                    if c["nombre"] == cliente_sel:
                        if tipo_venta == "Crédito (Fiado)":
                            c["saldo"] += total_nota
                        tel_cliente = str(c.get("telefono", "")).strip()
                        saldo_final = c["saldo"]
                        break
                
                fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
                resumen_items = ", ".join([f"{i['cantidad']}x {i['nombre']}" for i in st.session_state["carrito"]])
                if monto_descuento > 0:
                    resumen_items += f" (Desc: -${monto_descuento:,.2f})"
                
                costo_total_nota = sum(i["costo"] * i["cantidad"] for i in st.session_state["carrito"])
                ganancia_nota = total_nota - costo_total_nota
                
                datos["movimientos"].append({
                    "fecha": fecha_actual,
                    "tipo": f"Venta ({tipo_venta})",
                    "detalle": f"{resumen_items} -> {cliente_sel}",
                    "monto": total_nota,
                    "ganancia": ganancia_nota
                })
                guardar_datos(ARCHIVO_DATOS, datos)
                
                st.session_state["ultima_nota"] = {
                    "cliente": cliente_sel,
                    "telefono": tel_cliente,
                    "fecha": fecha_actual,
                    "items": list(st.session_state["carrito"]),
                    "subtotal": subtotal_nota,
                    "descuento": monto_descuento,
                    "total": total_nota,
                    "tipo": tipo_venta,
                    "saldo_actual": saldo_final
                }
                st.session_state["carrito"] = []
                st.rerun()
                
            if btn_vaciar.button("🗑️ Vaciar Carrito", use_container_width=True):
                st.session_state["carrito"] = []
                st.rerun()

    if "ultima_nota" in st.session_state:
        nota = st.session_state["ultima_nota"]
        st.divider()
        st.success(f"¡Nota registrada con éxito para {nota['cliente']}!")
        
        lineas_prod = "\n".join([f"• {i['cantidad']}x {i['nombre']} (${i['precio']:,.2f} c/u) - ${i['subtotal']:,.2f}" for i in nota["items"]])
        texto_nota = (
            f"*NOTA DE VENTA*\n"
            f"Fecha: {nota['fecha']}\n"
            f"Cliente: {nota['cliente']}\n"
            f"Forma de pago: {nota['tipo']}\n"
            f"-----------------------\n"
            f"{lineas_prod}\n"
            f"-----------------------\n"
        )
        if nota.get("descuento", 0) > 0:
            texto_nota += (
                f"Subtotal: ${nota['subtotal']:,.2f}\n"
                f"Descuento aplicado: -${nota['descuento']:,.2f}\n"
            )
        texto_nota += f"*TOTAL: ${nota['total']:,.2f}*\n"
        if nota["tipo"] == "Crédito (Fiado)":
            texto_nota += f"Saldo total pendiente: ${nota['saldo_actual']:,.2f}\n"
        texto_nota += "¡Gracias por tu preferencia!"
        
        st.text_area("Ticket de venta generado:", texto_nota, height=240)
        
        solo_numeros = "".join(filter(str.isdigit, nota["telefono"]))
        if len(solo_numeros) == 10:
            solo_numeros = "52" + solo_numeros
            
        if solo_numeros:
            link_wa_nota = f"https://wa.me/{solo_numeros}?text={urllib.parse.quote(texto_nota)}"
            st.link_button("📲 Enviar Nota de Venta por WhatsApp", link_wa_nota, type="primary")
        
        if st.button("Cerrar nota"):
            del st.session_state["ultima_nota"]
            st.rerun()


# 2. PESTAÑA DE ABONOS
with tab_abonos:
    st.subheader("Registrar Abono o Liquidación")
    deudores = [c for c in datos["clientes"] if c["saldo"] > 0]
    
    if not deudores:
        st.info("Ningún cliente tiene saldo pendiente.")
    else:
        opciones_deuda = [f"{c['nombre']} (Debe: ${c['saldo']:,.2f})" for c in deudores]
        deudor_sel = st.selectbox("Seleccionar Cliente", opciones_deuda, key="sel_deudor_abono")
        idx_deudor = opciones_deuda.index(deudor_sel)
        cliente_obj = deudores[idx_deudor]
        saldo_disp = float(cliente_obj["saldo"])
        
        col_monto, col_liq = st.columns([2, 1])
        
        # Botón rápido para poner el monto total de liquidación
        key_input = f"monto_abono_{cliente_obj['nombre']}"
        if key_input not in st.session_state:
            st.session_state[key_input] = min(50.0, saldo_disp)

        col_liq.write("")
        col_liq.write("")
        if col_liq.button("💯 Liquidar Total", use_container_width=True):
            st.session_state[key_input] = saldo_disp
            st.rerun()

        monto_abono = col_monto.number_input(
            "Monto a pagar ($)", 
            min_value=1.0, 
            max_value=saldo_disp, 
            step=10.0,
            key=key_input
        )
        
        if st.button("✅ Registrar Pago", type="primary", use_container_width=True):
            saldo_anterior = saldo_disp
            for c in datos["clientes"]:
                if c["nombre"] == cliente_obj["nombre"]:
                    c["saldo"] = max(0.0, round(c["saldo"] - float(monto_abono), 2))
                    nuevo_saldo = c["saldo"]
                    # Limpiar teléfono por si viene como número con .0 (ej. 7751234567.0)
                    tel_raw = str(c.get("telefono", "")).strip()
                    if tel_raw.endswith(".0"):
                        tel_raw = tel_raw[:-2]
                    tel_cliente = tel_raw
                    break
            
            es_liquidacion = (nuevo_saldo <= 0.01)
            tipo_mov = "Liquidación" if es_liquidacion else "Abono"
            fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
            
            datos["movimientos"].append({
                "fecha": fecha_actual,
                "tipo": "Abono",
                "detalle": f"{tipo_mov} de {cliente_obj['nombre']}",
                "monto": float(monto_abono),
                "cliente": cliente_obj["nombre"],
                "telefono": tel_cliente,
                "saldo_anterior": saldo_anterior,
                "saldo_restante": nuevo_saldo,
                "liquidado": es_liquidacion
            })

            guardar_datos(ARCHIVO_DATOS, datos)
            
            # Limpiar el estado del input para futuros pagos
            if key_input in st.session_state:
                del st.session_state[key_input]
                
            st.session_state["ultimo_recibo"] = {
                "cliente": cliente_obj["nombre"],
                "telefono": tel_cliente,
                "fecha": fecha_actual,
                "anterior": saldo_anterior,
                "abono": float(monto_abono),
                "restante": nuevo_saldo,
                "liquidado": es_liquidacion
            }
            st.rerun()

    # Bloque independiente: siempre se muestra aunque el cliente haya quedado en $0.00
    if "ultimo_recibo" in st.session_state:
        rec = st.session_state["ultimo_recibo"]
        st.divider()
        
        if rec.get("liquidado"):
            st.success(f"🎉 ¡Cuenta LIQUIDADA por {rec['cliente']}!")
            texto_recibo = (
                f"*COMPROBANTE DE LIQUIDACIÓN*\n"
                f"Fecha: {rec['fecha']}\n"
                f"Cliente: {rec['cliente']}\n"
                f"-----------------------\n"
                f"Saldo anterior: ${rec['anterior']:,.2f}\n"
                f"*Pago recibido: ${rec['abono']:,.2f}*\n"
                f"*Estado: ¡CUENTA LIQUIDADA! ($0.00)*\n"
                f"-----------------------\n"
                f"¡Muchas gracias por tu pago y preferencia!"
            )
            texto_boton = "📲 Enviar Comprobante de Liquidación por WhatsApp"
        else:
            st.success(f"Abono registrado correctamente para {rec['cliente']}.")
            texto_recibo = (
                f"*COMPROBANTE DE ABONO*\n"
                f"Fecha: {rec['fecha']}\n"
                f"Cliente: {rec['cliente']}\n"
                f"-----------------------\n"
                f"Saldo anterior: ${rec['anterior']:,.2f}\n"
                f"*Abono recibido: ${rec['abono']:,.2f}*\n"
                f"*Saldo pendiente: ${rec['restante']:,.2f}*\n"
                f"-----------------------\n"
                f"¡Muchas gracias por tu pago!"
            )
            texto_boton = "📲 Enviar Comprobante de Abono por WhatsApp"
        
        st.text_area("Vista previa del recibo:", texto_recibo, height=200)
        
        solo_numeros = "".join(filter(str.isdigit, rec["telefono"]))
        if len(solo_numeros) == 10:
            solo_numeros = "52" + solo_numeros
            
        mensaje_url = urllib.parse.quote(texto_recibo)
        
        if solo_numeros:
            link_wa = f"https://wa.me/{solo_numeros}?text={mensaje_url}"
            st.link_button(texto_boton, link_wa, type="primary", use_container_width=True)
        else:
            st.warning("Este cliente no tiene teléfono registrado. Copia el texto de arriba para enviarlo manualmente.")
            
        if st.button("Cerrar comprobante", use_container_width=True):
            del st.session_state["ultimo_recibo"]
            st.rerun()




# 3. PESTAÑA DE INVENTARIO
with tab_inventario:
    st.subheader("📦 Inventario Actual")
    
    busqueda_inv = st.text_input(
        "🔍 Buscar producto por código o descripción:",
        placeholder="Ej. Navigo, 10101, Royal...",
        key="buscar_inventario"
    ).strip().lower()
    
    df_prod = pd.DataFrame(datos["productos"]) if datos["productos"] else pd.DataFrame(columns=["codigo", "nombre", "costo", "precio", "stock"])
    
    if not df_prod.empty:
        df_prod = df_prod.sort_values(by="nombre", key=lambda col: col.astype(str).str.lower()).reset_index(drop=True)
    
    if busqueda_inv and not df_prod.empty:
        mascara = (
            df_prod["codigo"].astype(str).str.lower().str.contains(busqueda_inv, na=False) |
            df_prod["nombre"].astype(str).str.lower().str.contains(busqueda_inv, na=False)
        )
        df_mostrar_inv = df_prod[mascara].copy()
        st.caption(f"Mostrando {len(df_mostrar_inv)} resultado(s). Borra la búsqueda para agregar nuevos.")
    else:
        df_mostrar_inv = df_prod.copy()

    df_prod_editado = st.data_editor(
        df_mostrar_inv,
        num_rows="dynamic" if not busqueda_inv else "fixed",
        use_container_width=True,
        hide_index=True,
        key="editor_productos",
        column_order=["codigo", "nombre", "stock", "costo", "precio"],
        column_config={
            "codigo": st.column_config.TextColumn("Código", required=True),
            "nombre": st.column_config.TextColumn("Descripción", required=True),
            "stock": st.column_config.NumberColumn("Pzas", min_value=0, step=1),
            "costo": st.column_config.NumberColumn("Costo ($)", min_value=0.0, format="$%.2f"),
            "precio": st.column_config.NumberColumn("Precio Catálogo ($)", min_value=0.0, format="$%.2f")
        }
    )
    
    if st.button("💾 Guardar Cambios en Inventario", type="primary", use_container_width=True):
        df_limpio = df_prod_editado.dropna(subset=["codigo", "nombre"])
        if busqueda_inv:
            editados_dict = {str(row["codigo"]).strip(): row.to_dict() for _, row in df_limpio.iterrows()}
            for i, p in enumerate(datos["productos"]):
                cod = str(p["codigo"]).strip()
                if cod in editados_dict:
                    datos["productos"][i] = editados_dict[cod]
        else:
            datos["productos"] = df_limpio.to_dict(orient="records")
            
        datos["productos"] = sorted(datos["productos"], key=lambda x: str(x["nombre"]).lower())
        
        guardar_datos(ARCHIVO_DATOS, datos)
        st.success("¡Inventario actualizado y ordenado por descripción!")
        st.rerun()


    st.divider()
    with st.expander("📂 Carga Masiva y Respaldo de Catálogo (Excel / CSV)"):
        st.markdown("#### 📤 Descargar mi catálogo actual")
        if datos["productos"]:
            df_exportar = pd.DataFrame(datos["productos"])[["codigo", "nombre", "costo", "precio", "stock"]]
            df_exportar = df_exportar.sort_values(by="nombre", key=lambda col: col.astype(str).str.lower())
            csv_catalogo_actual = df_exportar.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label=f"📥 Descargar Mi Catálogo Actual ({len(df_exportar)} productos)",
                data=csv_catalogo_actual,
                file_name=f"catalogo_{usuario}_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("Tu inventario está vacío, aún no hay catálogo para descargar.")

        st.divider()
        st.markdown("#### 📥 Subir productos desde archivo")
        st.markdown("1. Descarga la plantilla vacía si vas a capturar desde cero:")
        df_plantilla = pd.DataFrame([
            {"codigo": "10103", "nombre": "Double Nature Sexy 50ml", "costo": 195.0, "precio": 390.0, "stock": 4},
            {"codigo": "30301", "nombre": "Royal Almond Aceite 475ml", "costo": 463.0, "precio": 926.0, "stock": 2}
        ])
        csv_ejemplo = df_plantilla.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar Plantilla Vacía CSV", data=csv_ejemplo, file_name="plantilla_catalogo_jafra.csv", mime="text/csv", use_container_width=True)
        
        st.markdown("2. Sube tu archivo completado:")
        archivo_subido = st.file_uploader("Selecciona tu archivo (.csv o .xlsx)", type=["csv", "xlsx"])
        
        if archivo_subido is not None:
            try:
                if archivo_subido.name.endswith(".csv"):
                    df_import = pd.read_csv(archivo_subido, dtype={"codigo": str})
                else:
                    df_import = pd.read_excel(archivo_subido, dtype={"codigo": str})
                
                columnas_req = {"codigo", "nombre", "costo", "precio", "stock"}
                if not columnas_req.issubset(set(df_import.columns)):
                    st.error(f"El archivo debe tener exactamente estas columnas: {', '.join(columnas_req)}")
                else:
                    if st.button("Procesar e Importar Productos", use_container_width=True):
                        mapa_actual = {str(p["codigo"]).strip(): p for p in datos["productos"]}
                        nuevos, actualizados = 0, 0
                        for _, fila in df_import.iterrows():
                            cod_str = str(fila["codigo"]).strip()
                            if cod_str in mapa_actual:
                                mapa_actual[cod_str]["nombre"] = str(fila["nombre"]).strip()
                                mapa_actual[cod_str]["costo"] = float(fila["costo"])
                                mapa_actual[cod_str]["precio"] = float(fila["precio"])
                                mapa_actual[cod_str]["stock"] += int(fila["stock"])
                                actualizados += 1
                            else:
                                datos["productos"].append({
                                    "codigo": cod_str,
                                    "nombre": str(fila["nombre"]).strip(),
                                    "costo": float(fila["costo"]),
                                    "precio": float(fila["precio"]),
                                    "stock": int(fila["stock"])
                                })
                                nuevos += 1
                        guardar_datos(ARCHIVO_DATOS, datos)
                        st.success(f"¡Importación exitosa! {nuevos} productos nuevos y {actualizados} actualizados.")
                        st.rerun()
            except Exception as e:
                st.error(f"Error al leer el archivo: {e}")


# 4. PESTAÑA DE CLIENTES
with tab_clientes:
    st.subheader("Directorio de Clientes (Haz doble clic para editar datos o usa '+' para agregar)")
    
    df_cli = pd.DataFrame(datos["clientes"]) if datos["clientes"] else pd.DataFrame(columns=["nombre", "telefono", "saldo"])
    df_cli_editado = st.data_editor(
        df_cli,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key="editor_clientes",
        column_config={
            "nombre": st.column_config.TextColumn("Nombre Completo", required=True),
            "telefono": st.column_config.TextColumn("Teléfono (WhatsApp)"),
            "saldo": st.column_config.NumberColumn("Saldo Pendiente ($)", min_value=0.0, format="$%.2f")
        }
    )
    
    if st.button("💾 Guardar Cambios en Clientes", type="primary"):
        df_cli_limpio = df_cli_editado.dropna(subset=["nombre"])
        datos["clientes"] = df_cli_limpio.to_dict(orient="records")
        guardar_datos(ARCHIVO_DATOS, datos)
        st.success("¡Directorio de clientes actualizado!")
        st.rerun()

                
# 5. PESTAÑA DE HISTORIAL Y GANANCIAS
with tab_historial:
    st.subheader("Historial de Movimientos y Ganancias")
    
    if not datos.get("movimientos"):
        st.info("Aún no hay ventas ni abonos registrados.")
    else:
        df_mov = pd.DataFrame(datos["movimientos"])
        
        if "ganancia" not in df_mov.columns:
            df_mov["ganancia"] = 0.0
        df_mov["ganancia"] = df_mov["ganancia"].fillna(0.0)
        
        df_ventas = df_mov[df_mov["tipo"].str.contains("Venta", na=False)]
        total_vendido = df_ventas["monto"].sum()
        ganancia_neta = df_ventas["ganancia"].sum()
        total_abonado = df_mov[df_mov["tipo"] == "Abono"]["monto"].sum()
        
        m1, m2, m3 = st.columns(3)
        m1.metric("Total Vendido", f"${total_vendido:,.2f}")
        m2.metric("Ganancia Neta Estimada", f"${ganancia_neta:,.2f}")
        m3.metric("Total Abonos Recibidos", f"${total_abonado:,.2f}")
        
        st.divider()
        
        filtro = st.radio("Filtrar por:", ["Todos", "Solo Ventas", "Solo Abonos"], horizontal=True)
        df_mostrar = df_mov.copy()
        
        if filtro == "Solo Ventas":
            df_mostrar = df_mostrar[df_mostrar["tipo"].str.contains("Venta", na=False)]
        elif filtro == "Solo Abonos":
            df_mostrar = df_mostrar[df_mostrar["tipo"] == "Abono"]
        # Mostrar columnas compactas y ordenadas para celular
        st.write("")
        cols_tabla = [c for c in ["fecha", "detalle", "monto", "tipo", "ganancia"] if c in df_mostrar.columns]
        st.dataframe(
            df_mostrar[cols_tabla].iloc[::-1],
            use_container_width=True,
            hide_index=True,
            column_config={
                "fecha": st.column_config.TextColumn("Fecha", width="small"),
                "detalle": st.column_config.TextColumn("Detalle", width="medium"),
                "monto": st.column_config.NumberColumn("Monto", format="$%.2f", width="small"),
                "tipo": st.column_config.TextColumn("Tipo", width="small"),
                "ganancia": st.column_config.NumberColumn("Ganancia", format="$%.2f", width="small")
            }
        )

        csv_historial = df_mostrar[cols_tabla].to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ Descargar Reporte en Excel (CSV)",
            data=csv_historial,
            file_name=f"reporte_{usuario}.csv",
            mime="text/csv"
        )

        # --- SECCIÓN PARA REENVIAR COMPROBANTES DE ABONO ---
        st.divider()
        st.subheader("📲 Reenviar Comprobante de Abono Anterior")
        abonos_hist = [m for m in reversed(datos["movimientos"]) if m.get("tipo") == "Abono"]
        
        if not abonos_hist:
            st.info("Aún no hay abonos en el historial.")
        else:
            opciones_abonos = [f"{a['fecha']} | {a['detalle']} (${a['monto']:,.2f})" for a in abonos_hist]
            abono_sel_txt = st.selectbox("Selecciona el abono a reenviar:", opciones_abonos, key="sel_reenviar_abono")
            idx_abono = opciones_abonos.index(abono_sel_txt)
            abono_obj = abonos_hist[idx_abono]

            
            # Recuperar cliente y teléfono (incluso para los abonos que ya habías hecho antes de este cambio)
            nombre_cli = abono_obj.get("cliente")
            if not nombre_cli:
                nombre_cli = abono_obj["detalle"].replace("Liquidación de ", "").replace("Abono de ", "").strip()
            
            tel_cli = abono_obj.get("telefono", "")
            if not tel_cli:
                for c in datos["clientes"]:
                    if c["nombre"] == nombre_cli:
                        tel_cli = str(c.get("telefono", "")).strip()
                        if tel_cli.endswith(".0"):
                            tel_cli = tel_cli[:-2]
                        break
            
            # Armar el recibo según si tiene datos históricos o es de los primeros que hiciste
            if "saldo_anterior" in abono_obj and "saldo_restante" in abono_obj:
                if abono_obj.get("liquidado"):
                    texto_reenvio = (
                        f"*COMPROBANTE DE LIQUIDACIÓN (Copia)*\n"
                        f"Fecha: {abono_obj['fecha']}\n"
                        f"Cliente: {nombre_cli}\n"
                        f"-----------------------\n"
                        f"Saldo anterior: ${abono_obj['saldo_anterior']:,.2f}\n"
                        f"*Pago recibido: ${abono_obj['monto']:,.2f}*\n"
                        f"*Estado: ¡CUENTA LIQUIDADA! ($0.00)*\n"
                        f"-----------------------\n"
                        f"¡Muchas gracias por tu pago y preferencia!"
                    )
                else:
                    texto_reenvio = (
                        f"*COMPROBANTE DE ABONO (Copia)*\n"
                        f"Fecha: {abono_obj['fecha']}\n"
                        f"Cliente: {nombre_cli}\n"
                        f"-----------------------\n"
                        f"Saldo anterior: ${abono_obj['saldo_anterior']:,.2f}\n"
                        f"*Abono recibido: ${abono_obj['monto']:,.2f}*\n"
                        f"*Saldo pendiente: ${abono_obj['saldo_restante']:,.2f}*\n"
                        f"-----------------------\n"
                        f"¡Muchas gracias por tu pago!"
                    )
            else:
                # Compatibilidad para los abonos que ya hiciste antes de agregar este código
                texto_reenvio = (
                    f"*COMPROBANTE DE ABONO (Copia)*\n"
                    f"Fecha: {abono_obj['fecha']}\n"
                    f"Cliente: {nombre_cli}\n"
                    f"-----------------------\n"
                    f"*Abono recibido: ${abono_obj['monto']:,.2f}*\n"
                    f"-----------------------\n"
                    f"¡Muchas gracias por tu pago!"
                )
            
            st.text_area("Vista previa del comprobante:", texto_reenvio, height=180, key=f"txt_reenvio_abono_{idx_abono}")
   
            solo_num = "".join(filter(str.isdigit, str(tel_cli)))
            if len(solo_num) == 10:
                solo_num = "52" + solo_num
                
            if solo_num:
                link_reenvio = f"https://wa.me/{solo_num}?text={urllib.parse.quote(texto_reenvio)}"
                st.link_button("📲 Reenviar Comprobante por WhatsApp", link_reenvio, type="primary", use_container_width=True)
            else:
                st.warning("Este cliente no tiene teléfono registrado. Copia el texto de arriba para enviarlo manualmente.")

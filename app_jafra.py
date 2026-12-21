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

# --- CREDENCIALES DEL SUPERADMIN ---
SUPERADMIN_USER = "admin"
SUPERADMIN_PASS = "admin123"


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

def estructura_base(precargar=True):
    if precargar:
        return {
            "productos": [
                {"codigo": "10101", "nombre": "Navigo Homme 100ml", "costo": 428.0, "precio": 856.0, "stock": 5},
                {"codigo": "20201", "nombre": "Royal Jelly Suero 30ml", "costo": 275.0, "precio": 550.0, "stock": 3},
            ],
            "clientes": [
                {"nombre": "María Pérez", "telefono": "7751234567", "saldo": 300.0},
                {"nombre": "Laura Gómez", "telefono": "7759876543", "saldo": 0.0},
            ],
            "movimientos": []
        }
    return {"productos": [], "clientes": [], "movimientos": []}

def cargar_datos(archivo):
    res = supabase.table("archivos_jafra").select("contenido").eq("nombre_archivo", archivo).execute()
    return res.data[0]["contenido"] if res.data else None

def guardar_datos(archivo, datos):
    supabase.table("archivos_jafra").upsert({
        "nombre_archivo": archivo,
        "contenido": datos
    }, on_conflict="nombre_archivo").execute()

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
            if user_in == SUPERADMIN_USER and pass_in == SUPERADMIN_PASS:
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

    tab_alta, tab_lista = st.tabs(["➕ Dar de Alta Consultora", "📋 Cuentas Registradas"])

    with tab_alta:
        st.subheader("Registrar Nueva Cuenta")
        with st.form("form_alta_consultora"):
            c1, c2 = st.columns(2)
            nuevo_user = c1.text_input("Usuario de acceso (sin espacios)").strip().lower()
            nombre_completo = c2.text_input("Nombre de la Consultora / Cliente").strip()
            nueva_pass = st.text_input("Contraseña inicial", type="password")
            
            opcion_inicio = st.radio(
                "Configuración inicial de su base de datos:",
                ["Desde cero (inventario y clientes vacíos)", "Precargada (con productos y clientes de ejemplo)"]
            )

            if st.form_submit_button("Crear Cuenta y Base de Datos", type="primary"):
                if not nuevo_user or not nueva_pass:
                    st.warning("Debes asignar un usuario y una contraseña.")
                elif nuevo_user == SUPERADMIN_USER or nuevo_user in usuarios:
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
        if st.button("🔄 Cargar Datos de Ejemplo", use_container_width=True):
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
        en_carrito = {item["codigo"]: item["cantidad"] for item in st.session_state["carrito"]}
        opciones_disp = []
        mapa_disp = {}
        
        for p in productos_con_stock:
            disponible_real = p["stock"] - en_carrito.get(p["codigo"], 0)
            if disponible_real > 0:
                etiqueta = f"{p['codigo']} - {p['nombre']} (${p['precio']:,.2f}) | Disp: {disponible_real}"
                opciones_disp.append(etiqueta)
                mapa_disp[etiqueta] = (p, disponible_real)

        if opciones_disp:
            c1, c2, c3 = st.columns([3, 1, 1])
            prod_sel = c1.selectbox("Selecciona producto", opciones_disp, key="sel_prod_carrito")
            prod_obj, max_disp = mapa_disp[prod_sel]
            cant_agregar = c2.number_input("Cantidad", min_value=1, max_value=int(max_disp), step=1, key="cant_carrito")
            
            c3.write("")
            c3.write("")
            if c3.button("➕ Agregar", use_container_width=True):
                encontrado = False
                for item in st.session_state["carrito"]:
                    if item["codigo"] == prod_obj["codigo"]:
                        item["cantidad"] += cant_agregar
                        item["subtotal"] = item["cantidad"] * item["precio"]
                        encontrado = True
                        break
                if not encontrado:
                    st.session_state["carrito"].append({
                        "codigo": prod_obj["codigo"],
                        "nombre": prod_obj["nombre"],
                        "precio": prod_obj["precio"],
                        "costo": prod_obj.get("costo", 0.0),
                        "cantidad": cant_agregar,
                        "subtotal": prod_obj["precio"] * cant_agregar
                    })
                st.rerun()
        else:
            st.info("Ya agregaste todo el stock disponible al carrito actual.")

        if st.session_state["carrito"]:
            st.markdown("#### 🛍️ Productos en esta nota:")
            df_carrito = pd.DataFrame(st.session_state["carrito"])[["codigo", "nombre", "cantidad", "precio", "subtotal"]]
            st.dataframe(df_carrito, use_container_width=True, hide_index=True)
            
            total_nota = sum(item["subtotal"] for item in st.session_state["carrito"])
            st.markdown(f"### Total de la Nota: **${total_nota:,.2f}**")
            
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
                ganancia_nota = sum((i["precio"] - i["costo"]) * i["cantidad"] for i in st.session_state["carrito"])
                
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
        
        lineas_prod = "\n".join([f"• {i['cantidad']}x {i['nombre']} - ${i['subtotal']:,.2f}" for i in nota["items"]])
        texto_nota = (
            f"*NOTA DE VENTA*\n"
            f"Fecha: {nota['fecha']}\n"
            f"Cliente: {nota['cliente']}\n"
            f"Forma de pago: {nota['tipo']}\n"
            f"-----------------------\n"
            f"{lineas_prod}\n"
            f"-----------------------\n"
            f"*TOTAL: ${nota['total']:,.2f}*\n"
        )
        if nota["tipo"] == "Crédito (Fiado)":
            texto_nota += f"Saldo total pendiente: ${nota['saldo_actual']:,.2f}\n"
        texto_nota += "¡Gracias por tu preferencia!"
        
        st.text_area("Ticket de venta generado:", texto_nota, height=220)
        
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
    st.subheader("Registrar Abono de Cliente")
    deudores = [c for c in datos["clientes"] if c["saldo"] > 0]
    
    if not deudores:
        st.info("Ningún cliente tiene saldo pendiente.")
    else:
        with st.form("form_abono"):
            opciones_deuda = [f"{c['nombre']} (Debe: ${c['saldo']:,.2f})" for c in deudores]
            deudor_sel = st.selectbox("Seleccionar Cliente", opciones_deuda)
            idx_deudor = opciones_deuda.index(deudor_sel)
            cliente_obj = deudores[idx_deudor]
            
            monto_abono = st.number_input("Monto a abonar ($)", min_value=1.0, max_value=float(cliente_obj["saldo"]), step=50.0)
            
            if st.form_submit_button("Registrar Abono"):
                saldo_anterior = cliente_obj["saldo"]
                for c in datos["clientes"]:
                    if c["nombre"] == cliente_obj["nombre"]:
                        c["saldo"] -= monto_abono
                        nuevo_saldo = c["saldo"]
                        tel_cliente = str(c.get("telefono", "")).strip()
                        break
                
                fecha_actual = datetime.now().strftime("%d/%m/%Y %H:%M")
                datos["movimientos"].append({
                    "fecha": fecha_actual,
                    "tipo": "Abono",
                    "detalle": f"Abono de {cliente_obj['nombre']}",
                    "monto": monto_abono
                })
                guardar_datos(ARCHIVO_DATOS, datos)
                
                st.session_state["ultimo_recibo"] = {
                    "cliente": cliente_obj["nombre"],
                    "telefono": tel_cliente,
                    "fecha": fecha_actual,
                    "anterior": saldo_anterior,
                    "abono": monto_abono,
                    "restante": nuevo_saldo
                }
                st.rerun()

    if "ultimo_recibo" in st.session_state:
        rec = st.session_state["ultimo_recibo"]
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
        
        st.text_area("Vista previa del recibo (puedes copiarlo o enviarlo directo):", texto_recibo, height=190)
        
        solo_numeros = "".join(filter(str.isdigit, rec["telefono"]))
        if len(solo_numeros) == 10:
            solo_numeros = "52" + solo_numeros
            
        mensaje_url = urllib.parse.quote(texto_recibo)
        
        if solo_numeros:
            link_wa = f"https://wa.me/{solo_numeros}?text={mensaje_url}"
            st.link_button("📲 Enviar Comprobante por WhatsApp", link_wa, type="primary")
        else:
            st.warning("Este cliente no tiene teléfono registrado. Copia el texto de arriba para enviarlo manualmente.")
            
        if st.button("Cerrar comprobante"):
            del st.session_state["ultimo_recibo"]
            st.rerun()


# 3. PESTAÑA DE INVENTARIO
with tab_inventario:
    st.subheader("📦 Inventario Actual")
    
    # Buscador grande y cómodo para celular
    busqueda_inv = st.text_input(
        "🔍 Buscar producto por código o descripción:",
        placeholder="Ej. Navigo, 10101, Royal...",
        key="buscar_inventario"
    ).strip().lower()
    
    df_prod = pd.DataFrame(datos["productos"]) if datos["productos"] else pd.DataFrame(columns=["codigo", "nombre", "costo", "precio", "stock"])
    
    # Asegurar tipos de datos válidos desde la carga
    if not df_prod.empty:
        df_prod["codigo"] = df_prod["codigo"].fillna("").astype(str)
        df_prod["nombre"] = df_prod["nombre"].fillna("").astype(str)
        df_prod["stock"] = pd.to_numeric(df_prod["stock"], errors="coerce").fillna(0).astype(int)
        df_prod["costo"] = pd.to_numeric(df_prod["costo"], errors="coerce").fillna(0.0)
        df_prod["precio"] = pd.to_numeric(df_prod["precio"], errors="coerce").fillna(0.0)
        
        # Ordenar alfabéticamente por Descripción ('nombre')
        df_prod = df_prod.sort_values(by="nombre", key=lambda col: col.astype(str).str.lower()).reset_index(drop=True)
    
    # Filtrar si hay texto en el buscador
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
            "stock": st.column_config.NumberColumn("Pzas", min_value=0, step=1, default=0),
            "costo": st.column_config.NumberColumn("Costo ($)", min_value=0.0, format="$%.2f", default=0.0),
            "precio": st.column_config.NumberColumn("Precio Catálogo ($)", min_value=0.0, format="$%.2f", default=0.0)
        }
    )
    
    if st.button("💾 Guardar Cambios en Inventario", type="primary", use_container_width=True):
        # Eliminar filas sin código o descripción
        df_limpio = df_prod_editado.dropna(subset=["codigo", "nombre"]).copy()
        df_limpio = df_limpio[
            (df_limpio["codigo"].astype(str).str.strip() != "") & 
            (df_limpio["nombre"].astype(str).str.strip() != "")
        ]
        
        # Limpiar textos y rellenar valores vacíos (NaN) antes de enviar a Supabase
        df_limpio["codigo"] = df_limpio["codigo"].astype(str).str.strip()
        df_limpio["nombre"] = df_limpio["nombre"].astype(str).str.strip()
        df_limpio["stock"] = pd.to_numeric(df_limpio["stock"], errors="coerce").fillna(0).astype(int)
        df_limpio["costo"] = pd.to_numeric(df_limpio["costo"], errors="coerce").fillna(0.0)
        df_limpio["precio"] = pd.to_numeric(df_limpio["precio"], errors="coerce").fillna(0.0)

        if busqueda_inv:
            editados_dict = {row["codigo"]: row.to_dict() for _, row in df_limpio.iterrows()}
            for i, p in enumerate(datos["productos"]):
                cod = str(p["codigo"]).strip()
                if cod in editados_dict:
                    datos["productos"][i] = editados_dict[cod]
        else:
            datos["productos"] = df_limpio.to_dict(orient="records")
            
        # Mantener siempre ordenado alfabéticamente por Descripción al guardar
        datos["productos"] = sorted(datos["productos"], key=lambda x: str(x["nombre"]).lower())
        
        guardar_datos(ARCHIVO_DATOS, datos)
        st.success("¡Inventario actualizado y ordenado por descripción!")
        st.rerun()

    st.divider()
    with st.expander("📂 Carga Masiva desde Excel / CSV"):
        st.markdown("1. Descarga la plantilla, llénala con tus productos y súbela aquí:")
        df_plantilla = pd.DataFrame([
            {"codigo": "10103", "nombre": "Double Nature Sexy 50ml", "costo": 195.0, "precio": 390.0, "stock": 4},
            {"codigo": "30301", "nombre": "Royal Almond Aceite 475ml", "costo": 463.0, "precio": 926.0, "stock": 2}
        ])
        csv_ejemplo = df_plantilla.to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ Descargar Plantilla CSV", data=csv_ejemplo, file_name="plantilla_catalogo_jafra.csv", mime="text/csv", use_container_width=True)
        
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
    st.subheader("👥 Directorio de Clientes")

    # 1. FORMULARIO RÁPIDO PARA AGREGAR CLIENTE NUEVO
    with st.expander("➕ Registrar Nuevo Cliente", expanded=False):
        with st.form("form_nuevo_cliente", clear_on_submit=True):
            c_nom, c_tel, c_sal = st.columns([2, 1.5, 1])
            nuevo_nombre = c_nom.text_input("Nombre Completo *").strip()
            nuevo_tel = c_tel.text_input("Teléfono (WhatsApp)").strip()
            nuevo_saldo = c_sal.number_input("Saldo Inicial ($)", min_value=0.0, value=0.0, step=50.0)

            if st.form_submit_button("✅ Guardar Cliente", type="primary", use_container_width=True):
                if not nuevo_nombre:
                    st.warning("El nombre del cliente es obligatorio.")
                elif any(c["nombre"].strip().lower() == nuevo_nombre.lower() for c in datos["clientes"]):
                    st.error("Ya existe un cliente registrado con ese nombre.")
                else:
                    datos["clientes"].append({
                        "nombre": nuevo_nombre,
                        "telefono": nuevo_tel,
                        "saldo": float(nuevo_saldo)
                    })
                    datos["clientes"] = sorted(datos["clientes"], key=lambda x: x["nombre"].lower())
                    guardar_datos(ARCHIVO_DATOS, datos)
                    st.success(f"¡Cliente '{nuevo_nombre}' agregado!")
                    st.rerun()

    # 2. TABLA EDITABLE DE CLIENTES EXISTENTES
    if not datos["clientes"]:
        st.info("Aún no tienes clientes registrados.")
    else:
        st.caption("Haz doble clic en cualquier celda para editar y luego presiona **Guardar Cambios**.")
        df_cli = pd.DataFrame(datos["clientes"])
        
        if "telefono" not in df_cli.columns:
            df_cli["telefono"] = ""
        if "saldo" not in df_cli.columns:
            df_cli["saldo"] = 0.0
            
        df_cli["telefono"] = df_cli["telefono"].fillna("").astype(str)
        df_cli["saldo"] = pd.to_numeric(df_cli["saldo"], errors="coerce").fillna(0.0)
        df_cli = df_cli.sort_values(by="nombre", key=lambda col: col.astype(str).str.lower()).reset_index(drop=True)

        df_cli_editado = st.data_editor(
            df_cli,
            num_rows="fixed",
            use_container_width=True,
            hide_index=True,
            key="editor_clientes",
            column_config={
                "nombre": st.column_config.TextColumn("Nombre Completo", required=True),
                "telefono": st.column_config.TextColumn("Teléfono (WhatsApp)", default=""),
                "saldo": st.column_config.NumberColumn("Saldo Pendiente ($)", min_value=0.0, format="$%.2f", default=0.0)
            }
        )

        if st.button("💾 Guardar Cambios Editados", type="primary", use_container_width=True):
            df_cli_limpio = df_cli_editado.dropna(subset=["nombre"]).copy()
            df_cli_limpio = df_cli_limpio[df_cli_limpio["nombre"].astype(str).str.strip() != ""]
            
            df_cli_limpio["nombre"] = df_cli_limpio["nombre"].astype(str).str.strip()
            df_cli_limpio["telefono"] = df_cli_limpio["telefono"].fillna("").astype(str).str.strip()
            df_cli_limpio["saldo"] = pd.to_numeric(df_cli_limpio["saldo"], errors="coerce").fillna(0.0)
            
            datos["clientes"] = sorted(df_cli_limpio.to_dict(orient="records"), key=lambda x: x["nombre"].lower())
            guardar_datos(ARCHIVO_DATOS, datos)
            st.success("¡Cambios guardados correctamente!")
            st.rerun()

        st.divider()

        # 3. SECCIÓN PARA EDITAR POR FORMULARIO O ELIMINAR CLIENTE (MUY CÓMODO EN CELULAR)
        with st.expander("✏️ Editar o Eliminar un Cliente Específico"):
            nombres_clientes = [c["nombre"] for c in datos["clientes"]]
            cliente_sel_gestion = st.selectbox("Selecciona el cliente:", nombres_clientes, key="sel_gestion_cli")
            
            idx_cli = next((i for i, c in enumerate(datos["clientes"]) if c["nombre"] == cliente_sel_gestion), None)
            
            if idx_cli is not None:
                cli_actual = datos["clientes"][idx_cli]
                
                with st.form("form_editar_individual"):
                    ed_nombre = st.text_input("Nombre", value=cli_actual["nombre"]).strip()
                    ed_tel = st.text_input("Teléfono (WhatsApp)", value=str(cli_actual.get("telefono", ""))).strip()
                    ed_saldo = st.number_input("Saldo Pendiente ($)", min_value=0.0, value=float(cli_actual.get("saldo", 0.0)), step=50.0)
                    
                    if st.form_submit_button("🔄 Actualizar Datos del Cliente", use_container_width=True):
                        if not ed_nombre:
                            st.warning("El nombre no puede quedar vacío.")
                        else:
                            datos["clientes"][idx_cli] = {
                                "nombre": ed_nombre,
                                "telefono": ed_tel,
                                "saldo": float(ed_saldo)
                            }
                            datos["clientes"] = sorted(datos["clientes"], key=lambda x: x["nombre"].lower())
                            guardar_datos(ARCHIVO_DATOS, datos)
                            st.success(f"Datos de '{ed_nombre}' actualizados.")
                            st.rerun()

                st.markdown("---")
                if cli_actual.get("saldo", 0) > 0:
                    st.warning(f"⚠️ Este cliente aún tiene un saldo pendiente de **${cli_actual['saldo']:,.2f}**.")
                
                confirmar_del = st.checkbox(f"Confirmo que deseo eliminar permanentemente a **{cliente_sel_gestion}**", key="chk_del_cli")
                if st.button("🗑️ Eliminar Cliente", type="primary", use_container_width=True, disabled=not confirmar_del):
                    datos["clientes"].pop(idx_cli)
                    guardar_datos(ARCHIVO_DATOS, datos)
                    st.success(f"Cliente '{cliente_sel_gestion}' eliminado del directorio.")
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
            
        st.dataframe(df_mostrar.iloc[::-1], use_container_width=True, hide_index=True)
        
        csv_historial = df_mostrar.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label="⬇️ Descargar Reporte en Excel (CSV)",
            data=csv_historial,
            file_name=f"reporte_{usuario}.csv",
            mime="text/csv"
        )

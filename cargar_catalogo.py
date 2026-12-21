import json, os

ARCHIVO = "datos_consultora.json"
datos = json.load(open(ARCHIVO, "r", encoding="utf-8")) if os.path.exists(ARCHIVO) else {"productos": [], "clientes": [], "movimientos": []}

# Muestra representativa de líneas clave (precio público estimado y costo consultora al 50%)
catalogo_base = [
    {"codigo": "10101", "nombre": "Navigo Homme 100ml", "costo": 428.0, "precio": 856.0, "stock": 3},
    {"codigo": "10102", "nombre": "Adorisse Perfume 50ml", "costo": 695.0, "precio": 1390.0, "stock": 2},
    {"codigo": "10103", "nombre": "Double Nature Sexy 50ml", "costo": 195.0, "precio": 390.0, "stock": 5},
    {"codigo": "10104", "nombre": "Double Nature Tender 50ml", "costo": 195.0, "precio": 390.0, "stock": 4},
    {"codigo": "10105", "nombre": "Vesen Agua Tocador 50ml", "costo": 374.5, "precio": 749.0, "stock": 3},
    {"codigo": "10106", "nombre": "JF9 Black Colonia 100ml", "costo": 410.0, "precio": 820.0, "stock": 4},
    {"codigo": "20201", "nombre": "Royal Jelly Suero 30ml", "costo": 275.0, "precio": 550.0, "stock": 3},
    {"codigo": "20202", "nombre": "Royal Jelly Crema Facial 50ml", "costo": 189.5, "precio": 379.0, "stock": 4},
    {"codigo": "20203", "nombre": "Revitalize Gel Limpiador", "costo": 218.0, "precio": 436.0, "stock": 3},
    {"codigo": "30301", "nombre": "Royal Almond Aceite 475ml", "costo": 463.0, "precio": 926.0, "stock": 4},
    {"codigo": "30302", "nombre": "Royal Almond Crema Manos", "costo": 141.5, "precio": 283.0, "stock": 6},
    {"codigo": "40401", "nombre": "Always Labial Liquido 5g", "costo": 185.5, "precio": 371.0, "stock": 5},
    {"codigo": "50501", "nombre": "Tender Moments Colonia 100ml", "costo": 229.5, "precio": 459.0, "stock": 4}
]

codigos_actuales = {p["codigo"] for p in datos["productos"]}
for item in catalogo_base:
    if item["codigo"] not in codigos_actuales:
        datos["productos"].append(item)

with open(ARCHIVO, "w", encoding="utf-8") as f:
    json.dump(datos, f, indent=4, ensure_ascii=False)
print(f"Listo. Total de productos en inventario: {len(datos['productos'])}")

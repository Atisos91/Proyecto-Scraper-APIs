# modules/biggie_api.py
import requests
import time

def obtener_precios_biggie(lista_productos):
    """
    Consulta la API de Biggie para obtener precios de los productos.
    Devuelve una lista de diccionarios con: nombre, precio, disponible y supermercado.
    """
    resultados = []

    for producto in lista_productos:
        nombre_producto = producto["Producto"]
        print(f"🔍 Consultando Biggie: {nombre_producto}")
        query = nombre_producto.replace(" ", "+")
        url_autocomplete = f"https://api.app.biggie.com.py/api/articles/autocomplete?query={query}"

        try:
            response = requests.get(url_autocomplete, timeout=10)
            response.raise_for_status()
            data = response.json()

            if data.get("count", 0) > 0:
                # Tomamos el primer resultado
                item_id = data["items"][0]["id"]
                url_detalle = f"https://api.app.biggie.com.py/api/articles/{item_id}"
                detalle_resp = requests.get(url_detalle, timeout=10)
                detalle_resp.raise_for_status()
                item_detalle = detalle_resp.json()

                # Precio con oferta si existe, sino precio normal
                precio = item_detalle.get("priceSaleOffer") or item_detalle.get("price")
                disponible = True if precio else False
            else:
                precio = None
                disponible = False

        except requests.RequestException as e:
            print(f"⚠ Error consultando Biggie: {e}")
            precio = None
            disponible = False

        resultados.append({
            "Producto": nombre_producto,
            "PrecioUnitario": precio,
            "Disponible": disponible,
            "Supermercado": "Biggie"
        })

        time.sleep(1)  # Respeto a la API para no saturar

    return resultados
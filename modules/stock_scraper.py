# modules/stock_scraper.py
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from webdriver_manager.chrome import ChromeDriverManager
import time
import re
import difflib

# Palabras irrelevantes a ignorar en el nombre
PALABRAS_IGNORAR = ["instantaneo", "tradicional", "clásico", "nuevo"]

# Patrones para extraer presentación
PATRONES_PRESENTACION = [
    r"(\d+\.?\d*)\s?(ml|l|litro|g|gramos|kg|unidades|u)"
]

# Factores de conversión a estándar
CONVERSIONES = {
    "l": 1000,       # 1 litro = 1000 ml
    "litro": 1000,
    "ml": 1,
    "g": 1,
    "gramos": 1,
    "kg": 1000,
    "unidades": 1,
    "u": 1
}

def normalizar(texto):
    """Normaliza texto a minúsculas y elimina caracteres especiales."""
    texto = texto.lower()
    texto = re.sub(r"[^\w\s]", "", texto)
    return texto.strip()

def limpiar(nombre):
    """Elimina palabras irrelevantes del nombre."""
    nombre = normalizar(nombre)
    for palabra in PALABRAS_IGNORAR:
        nombre = nombre.replace(palabra, "")
    return nombre.strip()

def extraer_presentacion(nombre):
    """
    Extrae la presentación como (cantidad estandarizada, unidad).
    Retorna (None, None) si no se encuentra presentación.
    """
    nombre = normalizar(nombre)
    for pat in PATRONES_PRESENTACION:
        m = re.search(pat, nombre)
        if m:
            cantidad, unidad = m.groups()
            cantidad = float(cantidad)
            if unidad in CONVERSIONES:
                cantidad *= CONVERSIONES[unidad]
                unidad_estandar = unidad
                if unidad in ["l", "litro"]:
                    unidad_estandar = "ml"
                elif unidad in ["g", "gramos", "kg"]:
                    unidad_estandar = "gramos"
                elif unidad in ["unidades", "u"]:
                    unidad_estandar = "unidades"
                return cantidad, unidad_estandar
    return None, None

def match_presentacion(cantidad_csv, unidad_csv, cantidad_stock, unidad_stock):
    """
    Retorna True si la presentación del CSV coincide con la del stock
    después de normalizar cantidades y unidades. Si no hay presentación en CSV, devuelve True.
    """
    if cantidad_csv is None:
        return True  # No hay presentación en CSV, se acepta cualquier cantidad
    if cantidad_stock is None:
        return False
    return unidad_csv == unidad_stock and abs(cantidad_csv - cantidad_stock) < 1e-3

def buscar_precio_stock(producto):
    """
    Busca un producto en Stock y devuelve nombre y precio correcto,
    priorizando coincidencia de presentación y precio promocional si existe.
    """
    nombre_producto = producto["Producto"]
    cantidad_csv, unidad_csv = extraer_presentacion(nombre_producto)
    nombre_producto_limpio = limpiar(nombre_producto)

    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--log-level=3")
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=options)

    try:
        query = nombre_producto.replace(" ", "+")
        url_busqueda = f"https://www.stock.com.py/search.aspx?searchterms={query}"
        driver.get(url_busqueda)
        time.sleep(3)

        productos_div = driver.find_elements(By.CSS_SELECTOR, "div.product-item")
        if not productos_div:
            return None, None

        nombre_final = None
        precio_final = None
        mejor_ratio = 0

        for div in productos_div:
            try:
                link = div.find_element(By.CSS_SELECTOR, "a.product-title-link")
                nombre = link.text.strip()
            except:
                continue

            # Tomar precio promocional si existe dentro del mismo div
            precio = None
            try:
                precio_span = div.find_element(By.CSS_SELECTOR, "span.promo-price")
                precio_text = precio_span.text.replace("₲", "").replace(".", "").strip()
                precio = int(precio_text)
            except:
                try:
                    precio_span = div.find_element(By.CSS_SELECTOR, "span.price-label")
                    precio_text = precio_span.text.replace("₲", "").replace(".", "").strip()
                    precio = int(precio_text)
                except:
                    continue

            nombre_limpio = limpiar(nombre)
            cantidad_stock, unidad_stock = extraer_presentacion(nombre)

            if not match_presentacion(cantidad_csv, unidad_csv, cantidad_stock, unidad_stock):
                continue

            # Similitud de nombres
            ratio = difflib.SequenceMatcher(None, nombre_producto_limpio, nombre_limpio).ratio()
            if ratio > mejor_ratio:
                mejor_ratio = ratio
                nombre_final = nombre
                precio_final = precio

        return nombre_final, precio_final

    except Exception as e:
        print(f"Error buscando {producto['Producto']}: {e}")
        return None, None
    finally:
        driver.quit()

def precios_stock(lista_productos):
    resultados = []
    for producto in lista_productos:
        print(f"Consultando '{producto['Producto']}' en Stock...")
        intentos = 0
        nombre, precio = None, None
        while intentos < 2:
            nombre, precio = buscar_precio_stock(producto)
            if precio is not None:
                break
            intentos += 1
            print(f"Reintentando {producto['Producto']} en 1 segundo...")
            time.sleep(1)
        if precio is None:
            print(f"No se pudo obtener {producto['Producto']} de Stock, marcando como no disponible.")
        resultados.append({
            "Producto": producto["Producto"],
            "PrecioUnitario": precio,
            "Disponible": bool(precio),
            "Supermercado": "Stock"
        })
    return resultados

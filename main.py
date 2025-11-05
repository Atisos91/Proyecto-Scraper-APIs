# main.py
import pandas as pd
import sqlite3
from datetime import datetime, timedelta
from modules.biggie_api import obtener_precios_biggie
from modules.stock_scraper import precios_stock

DB_PATH = "data/precios.db"
CADUCIDAD_DIAS = 7

def crear_tabla_si_no_existe():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS precios (
        Producto TEXT PRIMARY KEY,
        Biggie_PrecioUnitario INTEGER,
        Biggie_Disponible INTEGER,
        Stock_PrecioUnitario INTEGER,
        Stock_Disponible INTEGER,
        Fecha TIMESTAMP
    )
    """)
    conn.commit()
    conn.close()

def cargar_lista():
    df = pd.read_csv("data/lista_compras.csv")
    return df.to_dict(orient="records")

def obtener_precio_db(producto):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM precios WHERE Producto=?", (producto,))
    row = cursor.fetchone()
    conn.close()
    if row:
        fecha = datetime.fromisoformat(row[5])
        if datetime.now() - fecha < timedelta(days=CADUCIDAD_DIAS):
            return {
                "Biggie_PrecioUnitario": row[1],
                "Biggie_Disponible": bool(row[2]),
                "Stock_PrecioUnitario": row[3],
                "Stock_Disponible": bool(row[4])
            }
    return None

def guardar_precio_db(producto, biggie_precio, biggie_disp, stock_precio, stock_disp):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR REPLACE INTO precios
        (Producto, Biggie_PrecioUnitario, Biggie_Disponible,
         Stock_PrecioUnitario, Stock_Disponible, Fecha)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        producto, biggie_precio, int(biggie_disp),
        stock_precio, int(stock_disp), datetime.now().isoformat()
    ))
    conn.commit()
    conn.close()

def comparar_productos(lista_productos):
    print("=== Comparación de precios ===")
    resultados_final = []

    for producto in lista_productos:
        nombre = producto["Producto"]

        # 1️⃣ Revisar DB
        datos_db = obtener_precio_db(nombre)
        if datos_db:
            biggie_precio = datos_db["Biggie_PrecioUnitario"]
            biggie_disp = datos_db["Biggie_Disponible"]
            stock_precio = datos_db["Stock_PrecioUnitario"]
            stock_disp = datos_db["Stock_Disponible"]
        else:
            # 2️⃣ Consultar Biggie y Stock
            biggie_res = obtener_precios_biggie([producto])[0]
            stock_res = precios_stock([producto])[0]

            biggie_precio = biggie_res["PrecioUnitario"]
            biggie_disp = biggie_res["Disponible"]
            stock_precio = stock_res["PrecioUnitario"]
            stock_disp = stock_res["Disponible"]

            # Guardar en DB
            guardar_precio_db(nombre, biggie_precio, biggie_disp, stock_precio, stock_disp)

        total_biggie = biggie_precio if biggie_precio else 0
        total_stock = stock_precio if stock_precio else 0

        # Determinar mejor opción
        if total_biggie and total_stock:
            if total_biggie < total_stock:
                mejor = "Biggie"
            elif total_biggie > total_stock:
                mejor = "Stock"
            else:
                mejor = "Igual"
        elif total_biggie:
            mejor = "Biggie"
        elif total_stock:
            mejor = "Stock"
        else:
            mejor = "Ninguno"

        resultados_final.append({
            "Producto": nombre,
            "Biggie_PrecioUnitario": biggie_precio,
            "Biggie_Disponible": biggie_disp,
            "Stock_PrecioUnitario": stock_precio,
            "Stock_Disponible": stock_disp,
            "Biggie_Total": total_biggie,
            "Stock_Total": total_stock,
            "Mejor": mejor
        })

    df = pd.DataFrame(resultados_final)

    # Mostrar todos los productos en consola
    pd.set_option("display.max_rows", None)
    pd.set_option("display.max_columns", None)
    print(df)

    # Totales globales
    total_biggie = df["Biggie_Total"].sum()
    total_stock = df["Stock_Total"].sum()
    print(f"\n💰 Total Biggie: {total_biggie}  |  Total Stock: {total_stock}")
    if total_biggie < total_stock:
        print("✅ Mejor supermercado en total: Biggie")
    elif total_stock < total_biggie:
        print("✅ Mejor supermercado en total: Stock")
    else:
        print("✅ Totales iguales")

    return df

def exportar(df):
    df.to_csv("data/resultados.csv", index=False)
    print("✅ Resultados guardados en data/resultados.csv")

def main():
    crear_tabla_si_no_existe()
    lista_productos = cargar_lista()
    df_resultados = comparar_productos(lista_productos)
    exportar(df_resultados)

if __name__ == "__main__":
    main()

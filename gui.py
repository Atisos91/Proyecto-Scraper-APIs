import tkinter as tk 
from tkinter import messagebox
import customtkinter as ctk
import pandas as pd
from modules.biggie_api import obtener_precios_biggie
from modules.stock_scraper import precios_stock
import sqlite3
from datetime import datetime, timedelta
from io import StringIO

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

def comparar_producto(producto):
    nombre = producto["Producto"]

    # Revisar DB
    datos_db = obtener_precio_db(nombre)
    if datos_db:
        biggie_precio = datos_db["Biggie_PrecioUnitario"]
        biggie_disp = datos_db["Biggie_Disponible"]
        stock_precio = datos_db["Stock_PrecioUnitario"]
        stock_disp = datos_db["Stock_Disponible"]
    else:
        # Consultar Biggie y Stock
        biggie_res = obtener_precios_biggie([producto])[0]
        stock_res = precios_stock([producto])[0]

        biggie_precio = biggie_res["PrecioUnitario"]
        biggie_disp = biggie_res["Disponible"]
        stock_precio = stock_res["PrecioUnitario"]
        stock_disp = stock_res["Disponible"]

        # Guardar en DB
        guardar_precio_db(nombre, biggie_precio, biggie_disp, stock_precio, stock_disp)

    total_biggie = float(biggie_precio) if biggie_precio else 0
    total_stock = float(stock_precio) if stock_precio else 0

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

    return {
        "Producto": nombre,
        "Biggie_PrecioUnitario": biggie_precio,
        "Biggie_Disponible": biggie_disp,
        "Stock_PrecioUnitario": stock_precio,
        "Stock_Disponible": stock_disp,
        "Biggie_Total": total_biggie,
        "Stock_Total": total_stock,
        "Mejor": mejor
    }

class SmartShopGUI:
    def __init__(self, root):
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.root = root
        self.root.title("Smart Shop - Comparador de Precios")
        self.root.geometry("1200x800")

        # Inicializar carrito y totales
        self.cart = []
        self.total_biggie = 0
        self.total_stock = 0
        self.console_open = False
        self.results_list = []
        self.result_row = 0  # contador de filas de resultados

        # Frame principal
        main_frame = ctk.CTkFrame(root, corner_radius=15)
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)

        # Header frame
        header_frame = ctk.CTkFrame(main_frame, corner_radius=10)
        header_frame.pack(fill="x", padx=20, pady=10)

        title_label = ctk.CTkLabel(header_frame, text="SmartShop - Comparador de Precios", font=ctk.CTkFont(size=24, weight="bold"))
        title_label.pack(side="left", padx=10, pady=10)

        # Modo selector
        self.mode_var = ctk.StringVar(value="Online")
        mode_buttons_frame = ctk.CTkFrame(header_frame, corner_radius=5)
        mode_buttons_frame.pack(side="right", padx=10, pady=10)
        self.offline_button = ctk.CTkButton(mode_buttons_frame, text="Offline", command=lambda: self.set_mode("Offline"), font=ctk.CTkFont(size=12), corner_radius=5, width=80)
        self.offline_button.pack(side="left", padx=5)
        self.online_button = ctk.CTkButton(mode_buttons_frame, text="Online", command=lambda: self.set_mode("Online"), font=ctk.CTkFont(size=12), corner_radius=5, width=80)
        self.online_button.pack(side="left", padx=5)
        self.lista_button = ctk.CTkButton(mode_buttons_frame, text="Lista Completa", command=self.cargar_lista_completa, font=ctk.CTkFont(size=12), corner_radius=5, width=100)
        self.lista_button.pack(side="left", padx=5)
        self.update_mode_buttons()

        # Entrada de producto
        input_frame = ctk.CTkFrame(main_frame, corner_radius=10)
        input_frame.pack(pady=10, fill="x", padx=20)
        product_label = ctk.CTkLabel(input_frame, text="Producto:", font=ctk.CTkFont(size=14))
        product_label.pack(side="left", padx=10, pady=10)
        self.product_entry = ctk.CTkEntry(input_frame, width=400, font=ctk.CTkFont(size=14))
        self.product_entry.pack(side="left", padx=10, pady=10)
        self.search_button = ctk.CTkButton(input_frame, text="Buscar y Comparar", command=self.buscar_producto, font=ctk.CTkFont(size=14, weight="bold"), corner_radius=10)
        self.search_button.pack(side="right", padx=10, pady=10)
        self.product_entry.bind("<Return>", lambda event: self.buscar_producto())

        # Totales del carrito
        totals_frame = ctk.CTkFrame(main_frame, corner_radius=10)
        totals_frame.pack(pady=5, fill="x", padx=20)
        self.total_biggie_label = ctk.CTkLabel(totals_frame, text=f"Total Biggie: {self.total_biggie}", font=ctk.CTkFont(size=16, weight="bold"))
        self.total_biggie_label.pack(side="left", padx=10, pady=5)
        self.total_stock_label = ctk.CTkLabel(totals_frame, text=f"Total Stock: {self.total_stock}", font=ctk.CTkFont(size=16, weight="bold"))
        self.total_stock_label.pack(side="right", padx=10, pady=5)

        # Encabezados personalizados
        header_frame = ctk.CTkFrame(main_frame, corner_radius=10)
        header_frame.pack(pady=10, fill="x", padx=20)
        headers = ["Producto", "Biggie Precio", "Biggie Disp", "Stock Precio", "Stock Disp", "Mejor Opción"]
        colors = ["#444444", "#e74c3c", "#e74c3c", "#3498db", "#3498db", "#444444"]
        for i, (header, color) in enumerate(zip(headers, colors)):
            label = ctk.CTkLabel(header_frame, text=header, font=ctk.CTkFont(size=14, weight="bold"), fg_color=color, corner_radius=5)
            label.grid(row=0, column=i, padx=5, pady=5, sticky="ew")
            header_frame.grid_columnconfigure(i, weight=1)

        # Frame para resultados acumulativos
        self.results_frame = ctk.CTkScrollableFrame(main_frame, corner_radius=10)
        self.results_frame.pack(fill="both", expand=True, padx=20, pady=10)
        for i in range(6):
            self.results_frame.grid_columnconfigure(i, weight=1)

        # Área de texto para comparación completa
        self.text_area = ctk.CTkTextbox(main_frame, wrap="word", font=ctk.CTkFont(size=12))
        self.text_area.pack(fill="both", expand=True, padx=20, pady=10)
        self.text_area.pack_forget()

        crear_tabla_si_no_existe()

    def set_mode(self, mode):
        self.mode_var.set(mode)
        self.update_mode_buttons()

    def update_mode_buttons(self):
        mode = self.mode_var.get()
        self.offline_button.configure(fg_color="#1f538d" if mode == "Offline" else "#3b8ed0")
        self.online_button.configure(fg_color="#1f538d" if mode == "Online" else "#3b8ed0")
        self.lista_button.configure(fg_color="#1f538d" if mode == "Lista Completa" else "#3b8ed0")

    def buscar_producto(self):
        producto = self.product_entry.get().strip()
        if not producto:
            messagebox.showerror("Error", "Por favor ingresa un producto.")
            return

        try:
            resultado = comparar_producto({"Producto": producto})
            self.cart.append(resultado)
            self.total_biggie += resultado["Biggie_Total"]
            self.total_stock += resultado["Stock_Total"]
            self.update_totals()

            row = self.result_row
            self.result_row += 1

            biggie_precio = resultado["Biggie_PrecioUnitario"]
            stock_precio = resultado["Stock_PrecioUnitario"]
            biggie_disp = "✅" if resultado["Biggie_Disponible"] else "❌"
            stock_disp = "✅" if resultado["Stock_Disponible"] else "❌"

            color_disp_biggie = "#4CAF50" if biggie_disp == "✅" else "#F44336"
            color_disp_stock = "#4CAF50" if stock_disp == "✅" else "#F44336"

            ctk.CTkLabel(self.results_frame, text=resultado["Producto"], font=ctk.CTkFont(size=14)).grid(row=row, column=0, padx=5, pady=5, sticky="ew")

            if biggie_precio:
                color_biggie = "#4CAF50" if (stock_precio and biggie_precio < stock_precio) or not stock_precio else "#F44336"
                ctk.CTkLabel(self.results_frame, text=f"{biggie_precio}", font=ctk.CTkFont(size=14), text_color=color_biggie).grid(row=row, column=1, padx=5, pady=5, sticky="ew")
            else:
                ctk.CTkLabel(self.results_frame, text="N/A", font=ctk.CTkFont(size=14)).grid(row=row, column=1, padx=5, pady=5, sticky="ew")

            ctk.CTkLabel(self.results_frame, text=biggie_disp, font=ctk.CTkFont(size=14), text_color=color_disp_biggie).grid(row=row, column=2, padx=5, pady=5, sticky="ew")

            if stock_precio:
                color_stock = "#4CAF50" if (biggie_precio and stock_precio < biggie_precio) or not biggie_precio else "#F44336"
                ctk.CTkLabel(self.results_frame, text=f"{stock_precio}", font=ctk.CTkFont(size=14), text_color=color_stock).grid(row=row, column=3, padx=5, pady=5, sticky="ew")
            else:
                ctk.CTkLabel(self.results_frame, text="N/A", font=ctk.CTkFont(size=14)).grid(row=row, column=3, padx=5, pady=5, sticky="ew")

            ctk.CTkLabel(self.results_frame, text=stock_disp, font=ctk.CTkFont(size=14), text_color=color_disp_stock).grid(row=row, column=4, padx=5, pady=5, sticky="ew")
            ctk.CTkLabel(self.results_frame, text=resultado["Mejor"], font=ctk.CTkFont(size=14, weight="bold")).grid(row=row, column=5, padx=5, pady=5, sticky="ew")

        except Exception as e:
            messagebox.showerror("Error", f"Error al buscar: {str(e)}")

    def update_totals(self):
        self.total_biggie_label.configure(text=f"Total Biggie: {self.total_biggie}")
        self.total_stock_label.configure(text=f"Total Stock: {self.total_stock}")

    def cargar_lista_completa(self):
        self.results_frame.pack_forget()
        self.text_area.pack(fill="both", expand=True, padx=20, pady=10)
        self.console_open = True
        self.text_area.delete("1.0", tk.END)

        try:
            df = pd.read_csv("data/lista_compras.csv")
            lista_productos = df.to_dict(orient="records")
            self.results_list = []
            for producto in lista_productos:
                resultado = comparar_producto(producto)
                self.results_list.append(resultado)
            self.display_results_list()
        except Exception as e:
            self.text_area.insert(tk.END, f"Error al cargar lista completa: {str(e)}")

    def display_results_list(self):
        output = ""
        total_biggie = 0
        total_stock = 0
        for resultado in self.results_list:
            output += f"\nProducto: {resultado['Producto']}\n"
            output += f"Biggie: {resultado['Biggie_PrecioUnitario']} ({'Disponible' if resultado['Biggie_Disponible'] else 'No disponible'})\n"
            output += f"Stock: {resultado['Stock_PrecioUnitario']} ({'Disponible' if resultado['Stock_Disponible'] else 'No disponible'})\n"
            output += f"Mejor opción: {resultado['Mejor']}\n"
            total_biggie += resultado["Biggie_Total"]
            total_stock += resultado["Stock_Total"]

        output += f"\n\n💰 Total Biggie: {total_biggie}  |  Total Stock: {total_stock}"
        if total_biggie < total_stock:
            output += "\n✅ Mejor supermercado en total: Biggie"
        elif total_stock < total_biggie:
            output += "\n✅ Mejor supermercado en total: Stock"
        else:
            output += "\n✅ Totales iguales"

        self.text_area.delete("1.0", tk.END)
        self.text_area.insert(tk.END, output)

if __name__ == "__main__":
    root = ctk.CTk()
    app = SmartShopGUI(root)
    root.mainloop()

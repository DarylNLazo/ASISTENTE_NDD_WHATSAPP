import unicodedata
import re

print("=" * 50)
print("       ASISTENTE AUTOMATICO NDD")
print("             SOPORTE N1")
print("=" * 50)


def limpiar_texto(texto):
    texto = texto.lower()
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(
        letra for letra in texto
        if unicodedata.category(letra) != "Mn"
    )
    return texto


def procesar_mensaje(mensaje):

    texto = limpiar_texto(mensaje)

    palabras_clave = [
        "codigo pin",
        "codigo de impresion",
        "codigo del usuario",
        "pin del usuario"
    ]

    if any(palabra in texto for palabra in palabras_clave):

        print("\n[OK] SOLICITUD DETECTADA")

        # Extraer nombre y login
        patron = r"([A-Za-zÁÉÍÓÚáéíóúÑñ ]+)\s*-\s*([a-zA-Z0-9._-]+)"
        resultado = re.search(patron, mensaje)

        if resultado:
            nombre = resultado.group(1).strip()
            login = resultado.group(2).strip()

            print(f"[USUARIO] {nombre}")
            print(f"[LOGIN] {login}")

            print("\n[NDD] Preparando consulta...")
            print("[INFO] Consulta simulada, sin acceder al portal.")

        else:
            print("[AVISO] No se pudo identificar nombre y login.")

    else:
        print("\n[INFO] Mensaje no relacionado con códigos PIN.")


while True:

    mensaje = input("\nMensaje de Soporte N1 (SALIR para terminar): ")

    if mensaje.strip().lower() == "salir":
        print("\nAsistente detenido.")
        break

    procesar_mensaje(mensaje)
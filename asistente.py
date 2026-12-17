import csv
import os
import unicodedata
from datetime import datetime

from whatsapp import abrir_whatsapp
from buscar_usuario import consultar_usuario


CARPETA_PROYECTO = os.path.dirname(os.path.abspath(__file__))

ARCHIVO_HISTORIAL = os.path.join(
    CARPETA_PROYECTO,
    "historial_solicitudes.csv"
)


def normalizar(texto):

    texto = unicodedata.normalize("NFD", texto.casefold())

    texto = "".join(
        caracter
        for caracter in texto
        if unicodedata.category(caracter) != "Mn"
    )

    return " ".join(texto.split())


def guardar_historial(
    nombre_solicitado,
    login_solicitado,
    nombre_encontrado,
    estado_pin,
    resultado
):

    existe_archivo = os.path.isfile(ARCHIVO_HISTORIAL)

    try:

        with open(
            ARCHIVO_HISTORIAL,
            mode="a",
            newline="",
            encoding="utf-8-sig"
        ) as archivo:

            escritor = csv.writer(archivo, delimiter=";")

            if not existe_archivo:

                escritor.writerow([
                    "Fecha y hora",
                    "Nombre solicitado",
                    "Login",
                    "Nombre encontrado en NDD",
                    "Estado PIN",
                    "Resultado"
                ])

            escritor.writerow([
                datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                nombre_solicitado,
                login_solicitado,
                nombre_encontrado,
                estado_pin,
                resultado
            ])

        print("\nHISTORIAL GUARDADO CORRECTAMENTE")

    except Exception as error:

        print("\nERROR AL GUARDAR EL HISTORIAL:")
        print(error)


def procesar_solicitud(datos, contexto):

    # El nombre puede venir vacío cuando solo envían el login.
    nombre_solicitado = (
        datos.get("nombre") or ""
    ).strip()

    login_solicitado = (
        datos.get("login") or ""
    ).strip()

    if not login_solicitado:

        print("\nERROR: no se recibió un login válido.")

        return None

    print("\n====================================")
    print("       PROCESANDO SOLICITUD")
    print("====================================")

    if nombre_solicitado:

        print("Nombre solicitado:", nombre_solicitado)

    else:

        print("Solo se recibió el login.")
        print("El nombre se obtendrá desde NDD.")

    print("Login solicitado:", login_solicitado)

    try:

        resultado = consultar_usuario(
            contexto,
            login_solicitado
        )

    except Exception as error:

        print("\nERROR EN LA CONSULTA NDD:")
        print(error)

        guardar_historial(
            nombre_solicitado,
            login_solicitado,
            "",
            "NO IDENTIFICADO",
            "ERROR DE CONSULTA"
        )

        return None

    if not resultado:

        print("\nUSUARIO NO ENCONTRADO")

        guardar_historial(
            nombre_solicitado,
            login_solicitado,
            "",
            "NO IDENTIFICADO",
            "NO ENCONTRADO"
        )

        return None

    nombre_encontrado = resultado["nombre"]
    login_encontrado = resultado["login"]
    estado_pin = resultado["estado_pin"]
    accion_pin = resultado.get("accion_pin", "SIN CAMBIOS")
    valor_pin = resultado.get("pin", "")

    # El login siempre debe coincidir.
    login_coincide = (
        login_encontrado.strip().casefold()
        == login_solicitado.strip().casefold()
    )

    # Si enviaron nombre, también se valida.
    # Si solo enviaron login, se acepta el nombre obtenido de NDD.
    if nombre_solicitado:

        nombre_coincide = (
            normalizar(nombre_encontrado)
            == normalizar(nombre_solicitado)
        )

    else:

        nombre_coincide = True

    if not login_coincide or not nombre_coincide:

        print("\nDATOS NO COINCIDEN")

        print("Nombre encontrado:", nombre_encontrado)
        print("Login encontrado:", login_encontrado)

        guardar_historial(
            nombre_solicitado,
            login_solicitado,
            nombre_encontrado,
            estado_pin,
            "REQUIERE REVISION"
        )

        return None

    print("\n====================================")
    print("       USUARIO VALIDADO")
    print("====================================")

    print("Nombre:", nombre_encontrado)
    print("Login:", login_encontrado)

    if accion_pin == "GENERADO Y ENVIADO":

        print("\nPIN GENERADO Y ENVIADO")

        resultado_final = (
            "VALIDADO - PIN GENERADO Y ENVIADO"
        )

    elif estado_pin == "PIN EXISTENTE":

        print("\nPIN EXISTENTE")
        print("Se conserva el PIN actual.")

        resultado_final = (
            "VALIDADO - PIN EXISTENTE"
        )

    elif estado_pin == "SIN PIN":

        print("\nSIN PIN")

        resultado_final = (
            "VALIDADO - SIN PIN"
        )

    else:

        print("\nPIN NO IDENTIFICADO")

        resultado_final = (
            "VALIDADO - PIN NO IDENTIFICADO"
        )

    guardar_historial(
        nombre_solicitado,
        login_solicitado,
        nombre_encontrado,
        estado_pin,
        resultado_final
    )

    return {
        "ok": True,
        "nombre": nombre_encontrado,
        "login": login_encontrado,
        "estado_pin": estado_pin,
        "accion_pin": accion_pin,
        "pin": valor_pin,
        "resultado": resultado_final
    }


def iniciar_asistente():

    print("\n====================================")
    print("       ASISTENTE NDD INTEGRADO")
    print("====================================")

    print("\nHistorial automático activado.")
    print("Monitoreo automático activado.")
    print("Archivo:", ARCHIVO_HISTORIAL)

    try:

        abrir_whatsapp(procesar_solicitud)

    except KeyboardInterrupt:

        print("\nAsistente detenido por el usuario.")

    except Exception as error:

        print("\nERROR GENERAL DEL ASISTENTE:")
        print(error)

    finally:

        print("\n====================================")
        print("       ASISTENTE FINALIZADO")
        print("====================================")


if __name__ == "__main__":
    iniciar_asistente()
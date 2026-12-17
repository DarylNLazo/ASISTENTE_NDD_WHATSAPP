import re
import os
import json
import unicodedata
import hashlib

from playwright.sync_api import sync_playwright


URL_WHATSAPP = "https://web.whatsapp.com"
CARPETA_SESION = r"D:\ASISTENTE_NDD_WHATSAPP\perfil_whatsapp"
GRUPO_PRUEBAS = "EXPERIS"

INTERVALO_MONITOREO = 1000

ARCHIVO_MENSAJES = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "mensajes_procesados.json"
)

MAX_MENSAJES_GUARDADOS = 5000

PALABRAS_CLAVE = [
    "codigo pin",
    "codig pin",
    "cod pin",
    "codigo de impresion",
    "codigo impresion",
    "solicito pin",
    "solicitud de pin",
    "pin de impresion",
    "brindar el pin",
    "brindarme el pin",
    "brindan el pin",
    "me pueden brindar",
    "apoyo con el pin",
    "pin para imprimir",
    "impresion segura",
    "pin"
]


def normalizar(texto):

    texto = unicodedata.normalize(
        "NFD",
        texto.casefold()
    )

    return "".join(
        c for c in texto
        if unicodedata.category(c) != "Mn"
    ).strip()


def es_hora_mensaje(linea):

    linea = linea.strip().casefold()

    patrones = [
        r"^\d{1,2}:\d{2}$",
        r"^\d{1,2}:\d{2}\s*[ap]\.?\s*m\.?$",
        r"^\d{1,2}:\d{2}\s*[ap]m$"
    ]

    return any(
        re.fullmatch(patron, linea)
        for patron in patrones
    )


def es_login_individual(mensaje):

    lineas = [
        linea.strip()
        for linea in mensaje.splitlines()
        if linea.strip() and not es_hora_mensaje(linea)
    ]

    if len(lineas) != 1:
        return False

    linea = lineas[0].strip()

    return bool(
        re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._@-]{2,39}",
            linea
        )
    )


def es_solicitud_pin(mensaje):

    texto = normalizar(mensaje)

    # Reconocer frases relacionadas con solicitudes de PIN.
    for palabra in PALABRAS_CLAVE:

        palabra_normalizada = normalizar(palabra)

        if palabra_normalizada == "pin":

            if re.search(r"\bpin\b", texto):
                return True

        elif palabra_normalizada in texto:

            return True

    # También aceptar un mensaje que contenga únicamente un login.
    if es_login_individual(mensaje):
        return True

    return False


def extraer_datos(mensaje):

    # 1. Buscar nombre y login separados por guion.
    patron_nombre_login = re.compile(
        r"(?P<nombre>"
        r"[A-ZÁÉÍÓÚÜÑ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+"
        r"(?:[ \t]+"
        r"[A-ZÁÉÍÓÚÜÑ][A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+"
        r"){1,5}"
        r")"
        r"[ \t]*[-–—][ \t]*"
        r"(?P<login>[A-Za-z0-9._@-]{3,40})",
        flags=re.IGNORECASE
    )

    resultado = patron_nombre_login.search(mensaje)

    if resultado:

        return {
            "nombre": resultado.group("nombre").strip(),
            "login": resultado.group("login").strip()
        }

    # 2. Buscar login indicado después de las palabras usuario o login.
    patron_login_etiquetado = re.compile(
        r"\b(?:usuario|login)\s*[:\-]?\s*"
        r"(?P<login>[A-Za-z0-9][A-Za-z0-9._@-]{2,39})",
        flags=re.IGNORECASE
    )

    resultado = patron_login_etiquetado.search(mensaje)

    if resultado:

        return {
            "nombre": "",
            "login": resultado.group("login").strip()
        }

    # 3. Buscar un login enviado en una línea independiente.
    for linea in mensaje.splitlines():

        linea = linea.strip()

        if not linea or es_hora_mensaje(linea):
            continue

        resultado = re.fullmatch(
            r"(?P<login>[A-Za-z0-9][A-Za-z0-9._@-]{2,39})",
            linea
        )

        if resultado:

            return {
                "nombre": "",
                "login": resultado.group("login").strip()
            }

    return None


def cargar_estado():

    if not os.path.isfile(ARCHIVO_MENSAJES):
        return set()

    try:

        with open(
            ARCHIVO_MENSAJES,
            "r",
            encoding="utf-8"
        ) as archivo:

            datos = json.load(archivo)

        mensajes = datos.get("mensajes", [])

        return set(mensajes)

    except Exception as error:

        print("\nNo se pudo leer el registro de mensajes:")
        print(error)

        return set()


def guardar_estado(mensajes_procesados):

    try:

        mensajes = list(mensajes_procesados)

        mensajes = mensajes[-MAX_MENSAJES_GUARDADOS:]

        temporal = ARCHIVO_MENSAJES + ".tmp"

        with open(
            temporal,
            "w",
            encoding="utf-8"
        ) as archivo:

            json.dump(
                {"mensajes": mensajes},
                archivo,
                ensure_ascii=False,
                indent=2
            )

        os.replace(
            temporal,
            ARCHIVO_MENSAJES
        )

    except Exception as error:

        print("\nERROR AL GUARDAR LOS MENSAJES PROCESADOS:")
        print(error)


def obtener_pestana_whatsapp(contexto):

    for pestana in contexto.pages:

        try:

            if (
                not pestana.is_closed()
                and "web.whatsapp.com" in pestana.url
            ):

                print("\nReutilizando pestaña de WhatsApp.")
                return pestana

        except Exception:
            continue

    print("\nAbriendo WhatsApp Web...")

    pagina = contexto.new_page()

    pagina.goto(
        URL_WHATSAPP,
        wait_until="domcontentloaded"
    )

    return pagina


def conectar_whatsapp(contexto):

    pagina = obtener_pestana_whatsapp(contexto)

    print("\nEsperando carga de WhatsApp...")

    pagina.locator("#pane-side").wait_for(
        state="visible",
        timeout=120000
    )

    grupo = pagina.locator(
        "#pane-side"
    ).get_by_text(
        GRUPO_PRUEBAS,
        exact=False
    )

    grupo.first.wait_for(
        state="visible",
        timeout=30000
    )

    grupo.first.click()

    pagina.locator("#main").wait_for(
        state="visible",
        timeout=30000
    )

    pagina.wait_for_timeout(3000)

    print("\nWhatsApp conectado.")
    print("Grupo activo:", GRUPO_PRUEBAS)

    return pagina


def enviar_notificacion_whatsapp(pagina, resultado):

    if not resultado or not resultado.get("ok"):

        print(
            "\nNo se enviará notificación: "
            "solicitud no validada."
        )

        return False

    nombre = resultado["nombre"]
    login = resultado["login"]
    estado_pin = resultado["estado_pin"]
    accion_pin = resultado["accion_pin"]

    pin = (resultado.get("pin") or "").strip()

    if pin:
        bloque_pin = f"Código PIN: {pin}\n"
    else:
        bloque_pin = "Código PIN: no visible en NDD\n"

    if accion_pin == "GENERADO Y ENVIADO":

        estado = "PIN GENERADO Y ENVIADO"

        detalle = (
            "NDD confirmó la generación "
            "y el envío autorizado."
        )

    elif estado_pin == "PIN EXISTENTE":

        estado = "PIN EXISTENTE"

        detalle = (
            "Se conserva el PIN registrado en NDD."
        )

    else:

        estado = estado_pin

        detalle = (
            "Revisar el estado de la solicitud en NDD."
        )

    mensaje = (
        "ASISTENTE NDD - SOLICITUD PROCESADA\n\n"
        f"Usuario: {nombre}\n"
        f"Login: {login}\n"
        f"Estado: {estado}\n"
        f"{bloque_pin}\n"
        f"Resultado: {detalle}"
    )

    cuadro = pagina.locator(
        '#main footer [contenteditable="true"]'
    ).last

    cuadro.wait_for(
        state="visible",
        timeout=15000
    )

    cuadro.click()
    cuadro.fill(mensaje)
    cuadro.press("Enter")

    print("\nNOTIFICACIÓN ENVIADA A EXPERIS")

    return True


def obtener_firma(elemento, texto):

    try:

        identificador = elemento.get_attribute(
            "data-id",
            timeout=2000
        )

        if identificador:
            return "ID:" + identificador

        internos = elemento.locator("[data-id]")

        for i in range(internos.count()):

            identificador = internos.nth(i).get_attribute(
                "data-id",
                timeout=2000
            )

            if identificador:
                return "ID:" + identificador

        metadatos = elemento.locator(
            "[data-pre-plain-text]"
        )

        if metadatos.count() > 0:

            informacion = metadatos.first.get_attribute(
                "data-pre-plain-text",
                timeout=2000
            )

            if informacion:

                contenido = (
                    informacion
                    + "|"
                    + normalizar(texto)
                )

                return "META:" + hashlib.sha256(
                    contenido.encode("utf-8")
                ).hexdigest()

    except Exception:
        pass

    contenido = normalizar(texto)

    return "TEXTO:" + hashlib.sha256(
        contenido.encode("utf-8")
    ).hexdigest()


def obtener_mensajes(pagina):

    selector = '#main [data-testid="msg-container"]'

    mensajes = pagina.locator(selector)

    resultado = []

    try:

        cantidad = mensajes.count()

    except Exception as error:

        print("\nNo se pudieron contar los mensajes:")
        print(error)

        return resultado

    for i in range(cantidad):

        try:

            elemento = mensajes.nth(i)

            if not elemento.is_visible(timeout=2000):
                continue

            texto = elemento.inner_text(
                timeout=3000
            ).strip()

            if not texto:
                continue

            firma = obtener_firma(
                elemento,
                texto
            )

            resultado.append({
                "firma": firma,
                "texto": texto
            })

        except Exception:
            continue

    return resultado


def pagina_disponible(pagina):

    try:
        return not pagina.is_closed()

    except Exception:
        return False


def es_cierre_del_navegador(error):

    mensaje = str(error).casefold()

    indicadores = [
        "target page, context or browser has been closed",
        "target page has been closed",
        "target closed",
        "browser has been closed",
        "context has been closed",
        "connection closed",
        "browser disconnected"
    ]

    return any(
        indicador in mensaje
        for indicador in indicadores
    )


def abrir_whatsapp(al_recibir_solicitud):

    contexto = None
    cierre_usuario = False

    with sync_playwright() as p:

        try:

            contexto = p.chromium.launch_persistent_context(
                user_data_dir=CARPETA_SESION,
                channel="chrome",
                headless=False,
                viewport={
                    "width": 1366,
                    "height": 768
                }
            )

            print("\n====================================")
            print("       ASISTENTE NDD WHATSAPP")
            print("====================================")

            pagina = conectar_whatsapp(contexto)

            mensajes_procesados = cargar_estado()

            print("\nPreparando punto de inicio del monitoreo...")

            mensajes_iniciales = obtener_mensajes(pagina)

            if not mensajes_iniciales:

                print(
                    "\nADVERTENCIA: no se pudieron leer "
                    "los mensajes iniciales."
                )

                print(
                    "Se esperará a que WhatsApp cargue "
                    "correctamente."
                )

                while not mensajes_iniciales:

                    pagina.wait_for_timeout(2000)

                    mensajes_iniciales = obtener_mensajes(
                        pagina
                    )

            ultimo_mensaje = mensajes_iniciales[-1]["firma"]

            print(
                "Mensajes anteriores ignorados:",
                len(mensajes_iniciales)
            )

            print(
                "Mensajes registrados anteriormente:",
                len(mensajes_procesados)
            )

            print("\n====================================")
            print("       MONITOREO ACTIVADO")
            print("====================================")
            print("Grupo:", GRUPO_PRUEBAS)
            print("Inicio de monitoreo: ahora")
            print("Historial anterior: ignorado")
            print("Control de duplicados: activado")
            print("Registro persistente: activado")
            print("Notificaciones automáticas: activadas")
            print("Esperando nuevas solicitudes...")
            print("====================================")

            while True:

                if not pagina_disponible(pagina):

                    cierre_usuario = True
                    break

                try:

                    mensajes_actuales = obtener_mensajes(
                        pagina
                    )

                    if not mensajes_actuales:

                        pagina.wait_for_timeout(
                            INTERVALO_MONITOREO
                        )

                        continue

                    firmas_actuales = [
                        mensaje["firma"]
                        for mensaje in mensajes_actuales
                    ]

                    try:

                        posicion = firmas_actuales.index(
                            ultimo_mensaje
                        )

                    except ValueError:

                        pagina.wait_for_timeout(
                            INTERVALO_MONITOREO
                        )

                        continue

                    mensajes_nuevos = mensajes_actuales[
                        posicion + 1:
                    ]

                    for mensaje in mensajes_nuevos:

                        if not pagina_disponible(pagina):

                            cierre_usuario = True
                            break

                        firma = mensaje["firma"]
                        texto = mensaje["texto"]

                        ultimo_mensaje = firma

                        if firma in mensajes_procesados:
                            continue

                        mensajes_procesados.add(firma)

                        guardar_estado(
                            mensajes_procesados
                        )

                        print("\n------------------------------------")
                        print("NUEVO MENSAJE DETECTADO")
                        print("------------------------------------")
                        print("Texto recibido:")
                        print(texto)

                        if not es_solicitud_pin(texto):

                            print(
                                "No contiene una solicitud de PIN."
                            )

                            continue

                        print("\nSOLICITUD DE PIN RECONOCIDA")

                        datos = extraer_datos(texto)

                        if not datos:

                            print(
                                "No se pudo identificar el login."
                            )

                            print(
                                "Se requiere un login válido "
                                "o nombre y login."
                            )

                            continue

                        if datos.get("nombre"):

                            print(
                                "Nombre:",
                                datos["nombre"]
                            )

                        else:

                            print(
                                "Nombre no proporcionado. "
                                "Se consultará en NDD."
                            )

                        print("Login:", datos["login"])

                        print("\nEnviando solicitud a NDD...")

                        try:

                            resultado = al_recibir_solicitud(
                                datos,
                                contexto
                            )

                            if (
                                isinstance(resultado, dict)
                                and resultado.get("ok")
                            ):

                                print(
                                    "\nCONSULTA PROCESADA CORRECTAMENTE"
                                )

                                try:

                                    enviar_notificacion_whatsapp(
                                        pagina,
                                        resultado
                                    )

                                except Exception as error:

                                    print(
                                        "\nERROR AL ENVIAR NOTIFICACIÓN:"
                                    )

                                    print(error)

                            else:

                                print(
                                    "\nCONSULTA NO COMPLETADA."
                                )

                        except Exception as error:

                            print(
                                "\nERROR AL PROCESAR SOLICITUD:"
                            )

                            print(error)

                            print(
                                "WhatsApp continuará monitoreando."
                            )

                        print("------------------------------------")

                    if cierre_usuario:
                        break

                    pagina.wait_for_timeout(
                        INTERVALO_MONITOREO
                    )

                except Exception as error:

                    if (
                        es_cierre_del_navegador(error)
                        or not pagina_disponible(pagina)
                    ):

                        cierre_usuario = True
                        break

                    print("\nERROR DURANTE EL MONITOREO:")
                    print(error)

                    pagina.wait_for_timeout(2000)

        except KeyboardInterrupt:

            print("\nMonitoreo detenido por el usuario.")

        except Exception as error:

            if es_cierre_del_navegador(error):

                cierre_usuario = True

            else:

                print("\nERROR GENERAL EN WHATSAPP:")
                print(error)

        finally:

            if cierre_usuario:

                print("\nWhatsApp cerrado por el usuario.")

            print("Monitoreo detenido correctamente.")

            if contexto is not None:

                try:
                    contexto.close()

                except Exception:

                    pass

            print("Navegador cerrado.")

            print("\n====================================")
            print("       ASISTENTE FINALIZADO")
            print("====================================")
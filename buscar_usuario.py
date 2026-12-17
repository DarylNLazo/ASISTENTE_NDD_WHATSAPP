
import os
import unicodedata
from urllib.parse import urljoin

from dotenv import load_dotenv

load_dotenv()

URL_NDD = "http://info7391:8080/login/company"
URL_USUARIOS = "http://info7391:8080/users"

USUARIO = os.getenv("NDD_USER")
PASSWORD = os.getenv("NDD_PASSWORD")

_pagina_ndd = None


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.casefold())

    return "".join(
        c for c in texto
        if unicodedata.category(c) != "Mn"
    ).strip()


def obtener_pagina_ndd(contexto):
    global _pagina_ndd

    if _pagina_ndd is None or _pagina_ndd.is_closed():
        print("\nAbriendo pestaña NDD...")
        _pagina_ndd = contexto.new_page()

    return _pagina_ndd


def iniciar_sesion_si_es_necesario(pagina):

    pagina.goto(
        URL_USUARIOS,
        wait_until="domcontentloaded"
    )

    campo_usuario = pagina.locator(
        "#login-company-input-logon"
    )

    if campo_usuario.count() > 0 and campo_usuario.is_visible():

        print("NDD solicita iniciar sesión.")

        if not USUARIO or not PASSWORD:
            raise Exception(
                "Faltan las credenciales en el archivo .env"
            )

        campo_usuario.fill(USUARIO)

        pagina.locator(
            "#login-company-input-password"
        ).fill(PASSWORD)

        pagina.get_by_role(
            "button",
            name="Acceder"
        ).click()

        pagina.wait_for_timeout(3000)

        pagina.goto(
            URL_USUARIOS,
            wait_until="domcontentloaded"
        )

    else:

        print("Sesión de NDD ya iniciada.")

    pagina.locator(
        'input[placeholder="Buscar"]'
    ).wait_for(
        state="visible",
        timeout=30000
    )


def detectar_estado_pin(pagina):

    print("\nComprobando Código PIN...")

    pagina.locator(
        "dt.ndd-ng-data-group__title"
    ).get_by_text(
        "Código PIN",
        exact=True
    ).wait_for(
        state="visible",
        timeout=20000
    )

    resultado = pagina.evaluate("""
        () => {
            const titulos = Array.from(
                document.querySelectorAll(
                    "dt.ndd-ng-data-group__title"
                )
            );

            const titulo = titulos.find(
                elemento =>
                    elemento.textContent.trim() === "Código PIN"
            );

            if (!titulo) {
                return "NO_IDENTIFICADO";
            }

            let contenedor = titulo.parentElement;

            while (contenedor) {
                const valor = contenedor.querySelector(
                    "span.ndd-ng-data-item__value"
                );

                if (valor) {
                    const texto = valor.textContent.trim();

                    if (!texto) {
                        return "NO_IDENTIFICADO";
                    }

                    return texto === "-"
                        ? "SIN PIN"
                        : "PIN EXISTENTE";
                }

                contenedor = contenedor.parentElement;
            }

            return "NO_IDENTIFICADO";
        }
    """)

    if resultado == "SIN PIN":
        print("Estado del PIN: SIN PIN")
        return "SIN PIN"

    if resultado == "PIN EXISTENTE":
        print("Estado del PIN: PIN EXISTENTE")
        return "PIN EXISTENTE"

    raise Exception(
        "No se pudo identificar el estado de Código PIN."
    )


def generar_pin_automaticamente(pagina):

    print("\n====================================")
    print("       GENERACIÓN AUTOMÁTICA PIN")
    print("====================================")

    print("Abriendo Generar y enviar código PIN...")

    boton_generar = pagina.get_by_role(
        "button",
        name="Generar y enviar código PIN"
    )

    boton_generar.wait_for(
        state="visible",
        timeout=15000
    )

    boton_generar.click()

    formulario = pagina.locator(
        "#userauthinfo-form-generate-pincode"
    )

    formulario.wait_for(
        state="visible",
        timeout=15000
    )

    campo_digitos = formulario.locator(
        "#userprop-numeric-digits"
    )

    campo_digitos.wait_for(
        state="visible",
        timeout=10000
    )

    print("\nConfigurando cantidad de dígitos...")

    campo_digitos.fill("5")

    if campo_digitos.input_value() != "5":
        raise Exception(
            "No se pudo establecer la cantidad de 5 dígitos."
        )

    print("Cantidad configurada: 5 dígitos.")

    formulario_valido = formulario.evaluate(
        "(elemento) => elemento.checkValidity()"
    )

    if not formulario_valido:

        errores = formulario.locator(
            ":invalid"
        ).evaluate_all("""
            elementos => elementos.map(elemento => ({
                id: elemento.id,
                nombre: elemento.name,
                mensaje: elemento.validationMessage
            }))
        """)

        print("\nFORMULARIO CON ERRORES:")
        print(errores)

        raise Exception(
            "NDD indica que el formulario tiene campos inválidos."
        )

    # CORRECCIÓN:
    # El botón se busca directamente en la página,
    # no dentro del formulario.

    boton_enviar = pagina.locator(
        "#ndd-ng-button-save"
    )

    boton_enviar.wait_for(
        state="visible",
        timeout=15000
    )

    if not boton_enviar.is_enabled():
        raise Exception(
            "El botón Enviar no está habilitado."
        )

    boton_enviar.scroll_into_view_if_needed()

    print("\n====================================")
    print("       ENVIANDO A NDD")
    print("====================================")

    print("Pulsando el botón Enviar...")

    # Un solo clic. No repetir automáticamente.
    boton_enviar.click(
        timeout=15000
    )

    print("Clic realizado correctamente.")
    print("Esperando respuesta del portal...")

    confirmacion_formulario = False

    try:

        formulario.wait_for(
            state="hidden",
            timeout=30000
        )

        confirmacion_formulario = True

        print("\nNDD cerró el formulario.")

    except Exception:

        print("\nEl formulario continúa visible.")

        try:

            errores = formulario.locator(
                ":invalid"
            ).evaluate_all("""
                elementos => elementos.map(elemento => ({
                    id: elemento.id,
                    nombre: elemento.name,
                    mensaje: elemento.validationMessage
                }))
            """)

            if errores:
                print("Errores de validación:", errores)

        except Exception:
            pass

        try:

            mensajes = formulario.locator(
                '[role="alert"], .alert, .invalid-feedback'
            ).all_inner_texts()

            mensajes = [
                mensaje.strip()
                for mensaje in mensajes
                if mensaje.strip()
            ]

            if mensajes:
                print("Mensajes de NDD:", mensajes)

        except Exception:
            pass

    print("\n====================================")
    print("       VERIFICANDO RESULTADO")
    print("====================================")

    print("Intervalo de actualización: 10 segundos.")

    intento = 0

    # No se vuelve a pulsar Enviar.
    # Solo se comprueba el resultado de la solicitud.

    while True:

        intento += 1

        print("\n------------------------------------")
        print("VERIFICACIÓN DEL PIN")
        print("Intento:", intento)
        print("------------------------------------")

        print("Esperando 10 segundos...")

        pagina.wait_for_timeout(10000)

        print("Actualizando página de Autenticación...")

        pagina.reload(
            wait_until="domcontentloaded"
        )

        try:

            pagina.locator(
                "dt.ndd-ng-data-group__title"
            ).get_by_text(
                "Código PIN",
                exact=True
            ).wait_for(
                state="visible",
                timeout=30000
            )

            estado = detectar_estado_pin(pagina)

        except Exception as error:

            print("\nNo se pudo validar el estado todavía.")
            print("Detalle:", error)
            print("Se volverá a consultar en 10 segundos.")

            continue

        if estado == "PIN EXISTENTE":

            print("\n====================================")
            print("       PIN REGISTRADO EN NDD")
            print("====================================")

            print("NDD ya registra el PIN.")
            print("No se mostrará ni almacenará su valor.")
            print("====================================")

            return True

        print("\nNDD todavía muestra SIN PIN.")

        if not confirmacion_formulario:

            print(
                "El formulario no confirmó su cierre. "
                "No se repetirá el envío."
            )

        print("Se volverá a verificar en 10 segundos.")


def consultar_usuario(contexto, login_buscar):

    if not login_buscar or not login_buscar.strip():
        raise ValueError("El login está vacío.")

    login_buscar = login_buscar.strip()

    pagina = obtener_pagina_ndd(contexto)

    print("\n====================================")
    print("       CONSULTA NDD")
    print("====================================")

    try:

        iniciar_sesion_si_es_necesario(pagina)

        print("\nBuscando usuario:", login_buscar)

        buscador = pagina.locator(
            'input[placeholder="Buscar"]'
        )

        buscador.fill(login_buscar)

        pagina.locator(
            "span.fa.fa-search"
        ).click()

        pagina.locator(
            "table tbody"
        ).wait_for(
            state="visible",
            timeout=15000
        )

        pagina.wait_for_timeout(1500)

        filas = pagina.locator(
            "table tbody tr"
        )

        cantidad = filas.count()

        print("Filas encontradas:", cantidad)

        usuario_encontrado = None

        for i in range(cantidad):

            fila = filas.nth(i)
            celdas = fila.locator("td")

            if celdas.count() < 3:
                continue

            nombre = celdas.nth(1).inner_text().strip()
            login = celdas.nth(2).inner_text().strip()

            if normalizar(login) != normalizar(login_buscar):
                continue

            enlace_usuario = celdas.nth(2).locator("a")

            href = enlace_usuario.get_attribute("href")

            if not href:
                raise Exception(
                    "No se encontró el enlace de la ficha del usuario."
                )

            usuario_encontrado = {
                "nombre": nombre,
                "login": login,
                "href": href
            }

            break

        if not usuario_encontrado:

            print("\nUSUARIO NO ENCONTRADO")
            print("Login consultado:", login_buscar)

            return None

        nombre = usuario_encontrado["nombre"]
        login = usuario_encontrado["login"]

        print("\nUSUARIO ENCONTRADO")
        print("Nombre:", nombre)
        print("Login:", login)

        url_ficha = urljoin(
            URL_USUARIOS + "/",
            usuario_encontrado["href"]
        )

        url_autenticacion = (
            url_ficha.rstrip("/")
            + "/authentication-info"
        )

        print("\nAbriendo Autenticación...")

        pagina.goto(
            url_autenticacion,
            wait_until="domcontentloaded"
        )

        pagina.locator(
            "dt.ndd-ng-data-group__title"
        ).get_by_text(
            "Código PIN",
            exact=True
        ).wait_for(
            state="visible",
            timeout=20000
        )

        estado_pin = detectar_estado_pin(pagina)

        accion_pin = "SIN CAMBIOS"

        if estado_pin == "PIN EXISTENTE":

            print("\nEl usuario ya tiene PIN.")
            print("Se conserva el PIN actual.")
            print("No se generará otro.")

        elif estado_pin == "SIN PIN":

            print("\nEl usuario no tiene PIN.")

            generar_pin_automaticamente(pagina)

            estado_pin = "PIN EXISTENTE"
            accion_pin = "GENERADO Y ENVIADO"

        print("\n====================================")
        print("       CONSULTA NDD COMPLETADA")
        print("====================================")

        print("Nombre:", nombre)
        print("Login:", login)
        print("Estado final:", estado_pin)
        print("Acción:", accion_pin)
        print("Pestaña NDD reutilizable.")

        print("====================================")

        return {
            "nombre": nombre,
            "login": login,
            "estado_pin": estado_pin,
            "accion_pin": accion_pin
        }

    except Exception as error:

        print("\nERROR EN LA CONSULTA NDD:")
        print(error)

        raise


if __name__ == "__main__":

    print("Este módulo se ejecuta desde asistente.py.")

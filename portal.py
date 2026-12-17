import os
from dotenv import load_dotenv
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

load_dotenv()

URL_NDD = "http://info7391:8080/login/company"
URL_USUARIOS = "http://info7391:8080/users"

USUARIO = os.getenv("NDD_USER")
PASSWORD = os.getenv("NDD_PASSWORD")


def abrir_portal():

    # Validar credenciales
    if not USUARIO or not PASSWORD:
        print("ERROR: Faltan las credenciales en el archivo .env")
        return

    with sync_playwright() as p:

        navegador = p.chromium.launch(
            channel="chrome",
            headless=False
        )

        pagina = navegador.new_page()

        try:
            print("\n====================================")
            print("     ASISTENTE AUTOMATICO NDD")
            print("====================================")

            # 1. Abrir portal
            print("\n[1/4] Abriendo NDD Portal 360...")

            pagina.goto(URL_NDD)
            pagina.wait_for_load_state("domcontentloaded")

            # 2. Completar credenciales
            print("\n[2/4] Completando credenciales...")

            pagina.locator(
                "#login-company-input-logon"
            ).fill(USUARIO)

            pagina.locator(
                "#login-company-input-password"
            ).fill(PASSWORD)

            # 3. Iniciar sesión
            print("\nIniciando sesión...")

            pagina.get_by_role(
                "button",
                name="Acceder"
            ).click()

            # Esperar a que el portal procese el acceso
            pagina.wait_for_timeout(5000)

            # Comprobar si el portal rechazó las credenciales
            mensaje_error = pagina.get_by_text(
                "Los datos presentados son incorrectos",
                exact=False
            )

            if mensaje_error.count() > 0 and mensaje_error.first.is_visible():
                raise Exception("NDD rechazó las credenciales.")

            # 4. Acceder a Usuarios
            print("\n[3/4] Ingresando al módulo USUARIOS...")

            pagina.goto(URL_USUARIOS)

            pagina.wait_for_load_state("domcontentloaded")

            buscador = pagina.locator(
                'input[placeholder="Buscar"]'
            )

            buscador.wait_for(
                state="visible",
                timeout=30000
            )

            print("\n[4/4] Portal preparado correctamente.")

            print("\n====================================")
            print("       NDD PORTAL 360")
            print("====================================")
            print("Estado: Módulo USUARIOS abierto")
            print("Buscador: Disponible")
            print("URL:", pagina.url)
            print("====================================")

            # Mantener el navegador abierto para revisar el resultado
            pagina.wait_for_timeout(30000)

        except PlaywrightTimeoutError as error:
            print("\nERROR: Tiempo de espera agotado.")
            print(error)

        except Exception as error:
            print("\nERROR DURANTE LA AUTOMATIZACION:")
            print(error)

        finally:
            navegador.close()
            print("\nNavegador cerrado.")


if __name__ == "__main__":
    abrir_portal()
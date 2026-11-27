"""Entrega de enlaces de recuperación por consola local o servidor SMTP."""
from email.message import EmailMessage
import smtplib

from flask import current_app


def enviar_enlace_recuperacion(destinatario, nombre, enlace):
    modo = current_app.config["CORREO_MODO"]
    if modo == "consola":
        print(
            "\n"
            "============================================================\n"
            f"Recuperacion de contrasena para {destinatario}\n"
            f"Enlace (valido por tiempo limitado): {enlace}\n"
            "============================================================\n"
        )
        return

    mensaje = EmailMessage()
    mensaje["Subject"] = "Restablece tu contraseña de JASSHINE"
    mensaje["From"] = current_app.config["CORREO_REMITENTE"]
    mensaje["To"] = destinatario
    mensaje.set_content(
        f"Hola {nombre},\n\n"
        "Usa el siguiente enlace para crear una nueva contraseña. "
        "El enlace vence en 15 minutos y solo puede utilizarse una vez:\n\n"
        f"{enlace}\n\n"
        "Si no solicitaste este cambio, puedes ignorar este correo."
    )

    with smtplib.SMTP(
        current_app.config["SMTP_SERVIDOR"],
        current_app.config["SMTP_PUERTO"],
        timeout=15,
    ) as servidor:
        servidor.starttls()
        servidor.login(
            current_app.config["SMTP_USUARIO"],
            current_app.config["SMTP_CLAVE"],
        )
        servidor.send_message(mensaje)

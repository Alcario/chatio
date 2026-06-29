import smtplib
from datetime import datetime
from email.message import EmailMessage


class AlertSendError(RuntimeError):
    pass


class AlertService:
    def __init__(self, settings, logger=None):
        self.settings = settings
        self.logger = logger

    def send_alert(self, device_id, original_message, reason):
        channel = self.settings.alert_channel
        if channel == "console":
            self._send_console_alert(device_id, original_message, reason)
            return True
        if channel == "email":
            self._send_email_alert(device_id, original_message, reason)
            return True
        if channel in {"whatsapp", "telegram"}:
            raise AlertSendError(
                f"ALERT_CHANNEL={channel} todav\u00eda no est\u00e1 implementado"
            )
        raise AlertSendError(f"ALERT_CHANNEL inv\u00e1lido: {channel}")

    def _send_console_alert(self, device_id, original_message, reason):
        timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
        lines = [
            "",
            "================ ALERTA DE EMERGENCIA ================",
            f"fecha/hora: {timestamp}",
            f"device_id: {device_id}",
            f"mensaje original: {original_message}",
            f"motivo: {reason}",
            f"contacto designado: {self.settings.contact_name}",
            f"telefono: {self.settings.contact_phone or 'no configurado'}",
            f"email: {self.settings.contact_email or 'no configurado'}",
            "======================================================",
            "",
        ]
        print("\n".join(lines), flush=True)

    def _send_email_alert(self, device_id, original_message, reason):
        missing = [
            name
            for name, value in {
                "SMTP_HOST": self.settings.smtp_host,
                "SMTP_USER": self.settings.smtp_user,
                "SMTP_PASSWORD": self.settings.smtp_password,
                "ALERT_FROM_EMAIL": self.settings.alert_from_email,
                "EMERGENCY_CONTACT_EMAIL": self.settings.contact_email,
            }.items()
            if not value
        ]
        if missing:
            raise AlertSendError(
                "faltan variables para email: " + ", ".join(missing)
            )

        timestamp = datetime.now().astimezone().isoformat(timespec="seconds")
        msg = EmailMessage()
        msg["Subject"] = f"ALERTA DE EMERGENCIA - {device_id}"
        msg["From"] = self.settings.alert_from_email
        msg["To"] = self.settings.contact_email
        msg.set_content(
            "\n".join(
                [
                    "ALERTA DE EMERGENCIA",
                    f"fecha/hora: {timestamp}",
                    f"device_id: {device_id}",
                    f"mensaje original: {original_message}",
                    f"motivo: {reason}",
                    f"contacto designado: {self.settings.contact_name}",
                    f"telefono: {self.settings.contact_phone or 'no configurado'}",
                ]
            )
        )

        try:
            if self.settings.smtp_port == 465:
                with smtplib.SMTP_SSL(
                    self.settings.smtp_host, self.settings.smtp_port, timeout=10
                ) as smtp:
                    smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                    smtp.send_message(msg)
            else:
                with smtplib.SMTP(
                    self.settings.smtp_host, self.settings.smtp_port, timeout=10
                ) as smtp:
                    if self.settings.smtp_use_tls:
                        smtp.starttls()
                    smtp.login(self.settings.smtp_user, self.settings.smtp_password)
                    smtp.send_message(msg)
        except Exception as exc:
            raise AlertSendError(f"error enviando email: {exc}") from exc

"""Envio opcional por e-mail (SMTP). Configurado só por variáveis de ambiente (segredos do GitHub)."""
from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage


def configurado() -> bool:
    return all(os.environ.get(k) for k in ("SMTP_USER", "SMTP_PASSWORD", "EMAIL_TO"))


def enviar(assunto: str, html_corpo: str, texto: str, log=print) -> bool:
    if not configurado():
        log("E-mail não configurado (faltam SMTP_USER / SMTP_PASSWORD / EMAIL_TO): pulando envio.")
        return False
    user = os.environ["SMTP_USER"]
    senha = os.environ["SMTP_PASSWORD"].replace(" ", "")  # senhas de app do Google vêm com espaços
    destinos = [d.strip() for d in os.environ["EMAIL_TO"].replace(";", ",").split(",") if d.strip()]
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    porta = int(os.environ.get("SMTP_PORT", "465"))

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = os.environ.get("EMAIL_FROM", user)
    msg["To"] = ", ".join(destinos)
    msg.set_content(texto)
    msg.add_alternative(html_corpo, subtype="html")
    try:
        if porta == 465:
            with smtplib.SMTP_SSL(host, porta, context=ssl.create_default_context(), timeout=30) as s:
                s.login(user, senha)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, porta, timeout=30) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(user, senha)
                s.send_message(msg)
    except Exception as e:  # noqa: BLE001 - falha de e-mail não pode derrubar o jornal
        log(f"Falha ao enviar e-mail: {type(e).__name__}: {e}")
        return False
    log(f"E-mail enviado para {len(destinos)} destinatário(s).")
    return True


def texto_simples(ed: dict, url: str | None) -> str:
    linhas = [f'{ed["titulo"]} — {ed["data"]}', ""]
    if url:
        linhas += [f"Edição completa: {url}", ""]
    for h in ed["manchetes"]:
        linhas.append(f'* {h.get("titulo_pt") or h["titulo"]} ({h["n_fontes"]} fonte(s)) {h["link"]}')
    return "\n".join(linhas)

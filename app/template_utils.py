"""Configuração centralizada do Jinja2 e helper padrão de renderização.

Centraliza em um único ponto a criação do ``Environment`` (com ``autoescape``
habilitado) e do helper ``render()``, eliminando a duplicação que existia em
``app/main.py``, ``app/routers/auth.py``, ``app/routers/perfil.py``,
``app/routers/kanban.py`` e ``app/services/pdf_service.py``.

O autoescape é habilitado de forma seletiva para arquivos HTML/XML via
``select_autoescape`` — mitigando o risco de XSS em dados de usuários e nas
respostas da IA renderizados com ``{{ }}``.
"""
import os
from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse
from jinja2 import Environment, FileSystemLoader, select_autoescape

# Diretório raiz dos templates (app/templates), sempre por caminho absoluto
# para evitar problemas de diretório no Docker.
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

# Ambiente único do Jinja2 com autoescape seletivo para HTML/XML.
jinja_env = Environment(
    loader=FileSystemLoader(TEMPLATES_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)


def render(
    template_name: str,
    request: Request,
    status_code: int = 200,
    **context: Any,
) -> HTMLResponse:
    """Renderiza um template Jinja2 e retorna uma ``HTMLResponse`` já escapada.

    O objeto ``request`` é injetado no contexto como ``request`` (a menos que já
    tenha sido fornecido via ``**context``), preservando o comportamento dos
    módulos refatorados.

    Args:
        template_name: Caminho do template dentro de ``app/templates``
            (ex.: ``index.html`` ou ``pdf/curriculo_pdf.html``).
        request: Instância de ``fastapi.Request`` da rota corrente.
        status_code: Código HTTP da resposta (padrão ``200``). Útil para rotas
            que precisam devolver códigos específicos, como ``400`` em erros
            de formulário.
        **context: Variáveis adicionais disponibilizadas ao template.

    Returns:
        HTMLResponse com o conteúdo renderizado e escapado contra XSS.
    """
    context.setdefault("request", request)
    template = jinja_env.get_template(template_name)
    content = template.render(**context)
    return HTMLResponse(content=content, status_code=status_code)

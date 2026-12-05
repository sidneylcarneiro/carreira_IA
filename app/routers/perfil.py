"""Rotas de gestão da conta: perfil, assinatura/saldo e segurança."""
import os

from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from jinja2 import Environment, FileSystemLoader
from sqlalchemy.orm import Session

from .. import models
from ..dependencies import get_current_user, get_db
from .auth import pwd_context

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")

env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))


def render(template_name: str, request: Request, **context) -> HTMLResponse:
    template = env.get_template(template_name)
    context.setdefault("request", request)
    return template.render(**context)


@router.get("/perfil", response_class=HTMLResponse)
async def perfil_page(request: Request, usuario=Depends(get_current_user)):
    """Página de edição do perfil (Nome, E-mail e Telefone)."""
    return render("perfil.html", request, usuario=usuario,
                  sucesso=request.query_params.get("sucesso"))


@router.post("/perfil", response_class=HTMLResponse)
async def perfil_salvar(
    request: Request,
    nome: str = Form(...),
    telefone: str = Form(None),
    db: Session = Depends(get_db),
    usuario=Depends(get_current_user),
):
    """Atualiza o nome e o telefone do usuário logado no PostgreSQL."""
    usuario.nome = (nome or "").strip()
    usuario.telefone = (telefone or "").strip() or None
    db.commit()
    return RedirectResponse(url="/perfil?sucesso=1", status_code=303)


@router.get("/assinatura", response_class=HTMLResponse)
async def assinatura_page(request: Request, usuario=Depends(get_current_user)):
    """Página de assinatura e saldo de créditos."""
    return render("assinatura.html", request, usuario=usuario)


@router.get("/seguranca", response_class=HTMLResponse)
async def seguranca_page(request: Request, usuario=Depends(get_current_user)):
    """Página de segurança / alteração de senha."""
    return render("seguranca.html", request, usuario=usuario)


@router.post("/seguranca", response_class=HTMLResponse)
async def seguranca_alterar_senha(
    request: Request,
    senha_atual: str = Form(...),
    nova_senha: str = Form(...),
    confirmar_senha: str = Form(...),
    db: Session = Depends(get_db),
    current_user: models.Usuario = Depends(get_current_user),
) -> HTMLResponse:
    """Altera a senha do usuário logado com validação completa.

    Valida que a conta possui senha local (não é Google OAuth), confere a senha
    atual via bcrypt, exige novo valor com mínimo de 6 caracteres, confirmação
    idêntica e diferente da atual — e então persiste o novo hash no banco.
    """
    # Contas criadas exclusivamente via Google OAuth não possuem senha local.
    if not current_user.senha_hash:
        return render(
            "seguranca.html",
            request,
            usuario=current_user,
            erro="Sua conta é vinculada ao Google. A alteração de senha deve ser feita na sua conta Google.",
        )

    if not pwd_context.verify(senha_atual, current_user.senha_hash):
        return render(
            "seguranca.html",
            request,
            usuario=current_user,
            erro="Senha atual incorreta. Verifique e tente novamente.",
        )

    if len(nova_senha) < 6:
        return render(
            "seguranca.html",
            request,
            usuario=current_user,
            erro="A nova senha deve ter pelo menos 6 caracteres.",
        )

    if nova_senha != confirmar_senha:
        return render(
            "seguranca.html",
            request,
            usuario=current_user,
            erro="A confirmação não confere com a nova senha. Digite as duas senhas exatamente iguais.",
        )

    if nova_senha == senha_atual:
        return render(
            "seguranca.html",
            request,
            usuario=current_user,
            erro="A nova senha deve ser diferente da senha atual.",
        )

    # Gera o hash bcrypt da nova senha e persiste no banco.
    current_user.senha_hash = pwd_context.hash(nova_senha)
    db.commit()
    db.refresh(current_user)

    return render(
        "seguranca.html",
        request,
        usuario=current_user,
        sucesso="Senha alterada com sucesso!",
    )

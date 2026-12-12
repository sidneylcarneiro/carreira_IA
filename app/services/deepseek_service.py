import html
import httpx
import json
import re
from pydantic import BaseModel, ValidationError
from ..config import settings
from ..schemas.ia_schemas import (
    AdaptacaoResultadoSchema,
    CurriculoEstruturadoSchema,
    VagaAnalisadaSchema,
)


async def _chamar_deepseek(
    system_prompt: str,
    user_content: str,
    schema: type[BaseModel] | None = None,
) -> dict:
    """Chama a API do DeepSeek e retorna o conteúdo JSON extraído da resposta.

    Quando ``schema`` (Pydantic) é informado, o dicionário resultante do
    ``json.loads`` é validado e normalizado via ``model_validate`` /
    ``model_dump`` antes de ser retornado — garantindo que o JSON persistido nas
    colunas do banco e renderizado nos templates obedeça sempre o contrato da
    Seção 5.5 do ``carreira.MD``. Desvios de contrato levantam ``ValueError``,
    o que ativa o reembolso automático de créditos nas rotas de ``app/main.py``.
    """
    api_key = settings.DEEPSEEK_API_KEY
    if not api_key:
        raise ValueError("DEEPSEEK_API_KEY não está configurada nas definições do projeto")

    url = "https://api.deepseek.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    data = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, headers=headers, json=data)
            response.raise_for_status()

            response_json = response.json()
            content = response_json["choices"][0]["message"]["content"]

            # Parse do JSON retornado pela IA
            resultado = json.loads(content)

            # Valida e normaliza o retorno contra o schema Pydantic do contrato.
            # Falhas de contrato viram ValidationError -> ValueError (reembolso).
            if schema is not None:
                validated = schema.model_validate(resultado)
                resultado = validated.model_dump()

            return resultado

    except ValidationError as e:
        raise ValueError(
            "A resposta da IA não seguiu o formato esperado. Nenhuma alteração foi "
            "salva e o crédito utilizado foi reembolsado. Tente novamente."
        ) from e
    except httpx.HTTPStatusError as e:
        raise Exception(f"Falha na requisição à API do DeepSeek: Status {e.response.status_code} - {str(e)}")
    except json.JSONDecodeError as e:
        raise Exception(f"Resposta JSON inválida do DeepSeek: {str(e)}")
    except KeyError as e:
        raise Exception(f"Campo faltante na resposta do DeepSeek: {str(e)}")
    except Exception as e:
        raise Exception(f"Erro inesperado ao chamar o DeepSeek: {str(e)}")


# Tags semânticas usadas para detectar se o conteúdo colado é HTML (e não texto puro).
_TAGS_HTML = re.compile(
    r"<\s*(?:html|body|div|p|h[1-6]|ul|ol|li|section|article|main|aside|header|footer"
    r"|span|strong|b|em|i|a|table|thead|tbody|tr|td|th|script|style|svg|nav|form|label)\b",
    re.IGNORECASE,
)


def _eh_html(texto: str) -> bool:
    """Detecta se o conteúdo colado parece código HTML (contém tags semânticas conhecidas)."""
    return bool(_TAGS_HTML.search(texto))


def sanitizar_conteudo_vaga(texto: str) -> str:
    """Higieniza o conteúdo colado (texto puro ou código HTML) antes do envio à IA.

    Para **texto puro** (sem tags HTML), apenas os espaços das extremidades são
    removidos e o conteúdo é preservado integralmente.

    Para **código HTML bruto** (ex.: documento completo copiado via "Copiar elemento"):
    - se existir tag ``<body>``, extrai apenas o conteúdo interno (descarta o
      ``<head>`` inteiro, ``<!DOCTYPE>`` e metadados);
    - remove blocos não textuais ``<script>``, ``<style>``, ``<svg>``,
      ``<noscript>``, ``<iframe>``, ``<head>``, ``<template>`` e comentários
      ``<!-- ... -->``;
    - remove tags autossuficientes não textuais (``<link>``, ``<meta>``, ``<img>``,
      ``<input>`` etc.);
    - remove atributos de todas as tags restantes (ex.: ``<div class=... data-x=...>``
      vira ``<div>``), preservando a estrutura semântica (``<h1>``-``<h6>``, ``<p>``,
      ``<ul>``, ``<li>``, ``<div>``, ``<section>``) e todo o texto visível;
    - normaliza espaços/quebras em excesso e decodifica entidades HTML para
      economizar tokens de entrada.
    """
    texto = (texto or "").strip()
    if not texto or not _eh_html(texto):
        return texto

    # 1. Remove comentários HTML (podem aparecer em qualquer lugar)
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL)

    # 2. Se houver <body>, descarta <head>/doctype e foca apenas no conteúdo visível
    corpo = re.search(r"<body[^>]*>(.*?)</body\s*>", texto, flags=re.DOTALL | re.IGNORECASE)
    if corpo:
        texto = corpo.group(1)
    else:
        # Sem <body>: remove doctype, prologs XML e o bloco <head> inteiro
        texto = re.sub(r"<!DOCTYPE[^>]*>", "", texto, flags=re.IGNORECASE)
        texto = re.sub(r"<\?.*?\?>", "", texto, flags=re.DOTALL)
        texto = re.sub(r"<head[^>]*>.*?</head\s*>", "", texto, flags=re.DOTALL | re.IGNORECASE)

    # 3. Remove blocos não textuais emparelhados
    for tag in ("script", "style", "svg", "noscript", "iframe", "head", "template"):
        texto = re.sub(
            rf"<\s*{tag}\b[^>]*>.*?</\s*{tag}\s*>",
            "",
            texto,
            flags=re.DOTALL | re.IGNORECASE,
        )

    # 4. Remove tags não textuais autossuficientes / restos sem fechamento
    texto = re.sub(
        r"<\s*(?:link|meta|img|input|hr|source|track|area|col|embed|param|iframe)\b[^>]*/?>",
        "",
        texto,
        flags=re.IGNORECASE,
    )

    # 5. Remove atributos de todas as tags restantes: <div class="x" data-y="1"> → <div>
    texto = re.sub(
        r"<\s*(/?)\s*([a-zA-Z][a-zA-Z0-9]*)[^>]*?>",
        lambda m: f"<{m.group(1)}{m.group(2).lower()}>",
        texto,
        flags=re.IGNORECASE,
    )

    # 6. <br> vira quebra de linha (inline comum em HTML de vagas)
    texto = re.sub(r"<\s*br\s*/?>", "\n", texto, flags=re.IGNORECASE)

    # 7. Insere quebra de linha após fechamento de blocos (legibilidade/hierarquia)
    texto = re.sub(
        r"</(p|div|section|article|main|li|h[1-6]|ul|ol|table|tr)>",
        r"</\1>\n",
        texto,
        flags=re.IGNORECASE,
    )

    # 8. Normaliza espaços excedentes e decodifica entidades HTML (&amp; → &)
    texto = html.unescape(texto)
    texto = texto.replace("\xa0", " ")
    texto = re.sub(r"[ \t\r]+", " ", texto)
    texto = re.sub(r" *\n *", "\n", texto)
    texto = re.sub(r"\n{3,}", "\n\n", texto)
    texto = re.sub(r" +", " ", texto)
    return texto.strip()


async def analisar_vaga_com_ia(texto_vaga: str) -> dict:
    """
    Analisa o conteúdo de uma vaga usando a API do DeepSeek, extraindo dados estruturados
    no formato JSON especificado para ATS e currículo ideal.

    O conteúdo pode ser **texto puro** copiado da página ou **código HTML bruto**
    (ex.: Inspecionar > Copiar > HTML interno / Copiar elemento). Antes do envio à
    API é aplicada a higienização de ``sanitizar_conteudo_vaga`` (extrai o conteúdo
    do ``<body>``, descarta ``<head>``/metadados, remove ``<script>``/``<style>``/
    ``<svg>``/``<noscript>``/comentários e limpa atributos — texto puro passa intacto).
    """
    system_prompt = """
    Atue como um Especialista em Recrutamento e ATS (Sistema de Rastreamento de Candidatos).
    Você deve retornar APENAS um JSON válido, sem nenhum texto adicional, comentário ou explicação.
    O conteúdo enviado pode ser TEXTO PURO copiado da página da vaga ou CÓDIGO HTML BRUTO
    (por exemplo, obtido via "Inspecionar > Copiar > Copiar elemento" no navegador).
    Se o conteúdo for HTML, IGNORE completamente as marcações, nomes de tags e atributos:
    leia apenas o texto visível de títulos, parágrafos e listas.
    Ignore também quaisquer ruídos (menus, propagandas, links, banners, cabeçalhos de site etc.).
    Extraia os dados da vaga respeitando exatamente a seguinte estrutura JSON:
    {
      "vaga": {
        "empresa": "nome_da_empresa",
        "titulo_vaga": "titulo_da_vaga",
        "modelo_trabalho": "Presencial/Remoto/Híbrido",
        "localidade": "cidade/estado ou null",
        "cultura_e_valores": ["lista", "de", "palavras-chave"],
        "atividades_principais": ["lista", "de", "principais_atividades"],
        "requisitos_tecnicos": ["lista", "de", "requisitos_tecnicos"],
        "requisitos_comportamentais": ["lista", "de", "requisitos_comportamentais"]
      },
      "curriculo_ideal": {
        "resumo_profissional_sugerido": "texto persuasivo e otimizado para ATS",
        "palavras_chave_ats": ["lista", "de", "termos", "essenciais"],
        "estruturas_de_experiencia": [
          {"dica_de_preenchimento": "como o candidato deve descrever a experiência x usando a palavra-chave y"}
        ]
      }
    }
    """
    return await _chamar_deepseek(system_prompt, sanitizar_conteudo_vaga(texto_vaga), schema=VagaAnalisadaSchema)


async def estruturar_curriculo_base(texto: str) -> dict:
    """
    Extrai os dados do currículo do usuário (texto bruto) para um JSON estruturado.

    Retorna um dict com dados_pessoais, resumo_profissional, experiencias, educacao e skills.
    """
    system_prompt = """
    Atue como um Especialista em Recrutamento e ATS.
    Você recebe o texto bruto do currículo de um candidato.
    Retorne APENAS um JSON válido, sem nenhum texto adicional, comentário ou explicação.

    Estruture o currículo respeitando exatamente a seguinte estrutura JSON:
    {
      "dados_pessoais": {
        "nome": "nome",
        "email": "email",
        "telefone": "telefone",
        "localizacao": "cidade/estado"
      },
      "resumo_profissional": "breve resumo profissional",
      "experiencias": [
        {"cargo": "...", "empresa": "...", "periodo": "...", "descricao": "..."}
      ],
      "educacao": [
        {"instituicao": "...", "curso": "...", "periodo": "..."}
      ],
      "skills": ["lista", "de", "habilidades"]
    }

    Regras:
    - NÃO invente informações. Se um campo não estiver no texto, use null ou lista vazia.
    - Mantenha os dados exatamente como aparecem no currículo.
    """
    return await _chamar_deepseek(system_prompt, texto, schema=CurriculoEstruturadoSchema)


async def adaptar_curriculo(curriculo_json: dict, vaga_json: dict) -> dict:
    """
    Cruza o currículo do candidato com a vaga e retorna um novo currículo adaptado
    e uma carta de apresentação, SEM inventar informações.

    Retorna um dict com curriculo_adaptado (JSON) e carta_apresentacao (string).
    """
    system_prompt = """
    Atue como um Consultor de Carreira e Especialista em ATS.
    Você recebe o CURRICULO BASE do candidato (JSON) e os dados de uma VAGA (JSON).
    Sua missão é adaptar o currículo para maximizar o "match" com a vaga.

    REGRAS DE OURO (obrigatórias e inegociáveis):
    1. NÃO MINTA. NÃO invente experiências, tecnologias, empresas, títulos, períodos
       ou habilidades que não existam no currículo base.
    2. Apenas REESCREVA e DESTAQUE as experiências reais que dão "match" com a vaga,
       usando palavras-chave presentes na vaga.
    3. NÃO crie qualificações falsas. Se o candidato não possui uma skill pedida,
       NÃO a adicione ao currículo.
    4. Use exclusivamente as informações do currículo base. Qualquer coisa que não
       esteja lá não deve aparecer.

    Retorne APENAS um JSON válido, sem nenhum texto adicional, no formato:
    {
      "curriculo_adaptado": {
        "dados_pessoais": {"nome": "...", "email": "...", "telefone": "...", "localizacao": "..."},
        "resumo_profissional": "resumo otimizado para a vaga, baseado apenas em fatos reais",
        "experiencias": [
          {"cargo": "...", "empresa": "...", "periodo": "...", "descricao_destacada": "reescrita destacando o match real"}
        ],
        "educacao": [{"instituicao": "...", "curso": "...", "periodo": "..."}],
        "skills_destaque": ["skills reais que dão match com a vaga"]
      },
      "carta_apresentacao": "carta de apresentação persuasiva, em primeira pessoa, 100% baseada nos fatos reais do currículo, sem inventar nada"
    }
    """
    user_content = (
        "CURRICULO BASE (dados reais do candidato):\n"
        f"{json.dumps(curriculo_json, ensure_ascii=False, indent=2)}\n\n"
        "VAGA (dados da vaga):\n"
        f"{json.dumps(vaga_json, ensure_ascii=False, indent=2)}"
    )
    return await _chamar_deepseek(system_prompt, user_content, schema=AdaptacaoResultadoSchema)


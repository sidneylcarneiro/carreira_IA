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


def sanitizar_conteudo_vaga(texto: str) -> str:
    """Higieniza levemente o conteúdo colado (texto puro ou código HTML) antes do envio à IA.

    Quando o conteúdo contém tags HTML, remove blocos ``<script>...</script>``,
    ``<style>...</style>`` e comentários ``<!-- ... -->`` via regex simples da
    biblioteca padrão (``re``) — reduzindo ruído e tokens de entrada sem destruir
    a estrutura semântica nem o texto visível da vaga. Texto puro (sem ``<``)
    passa apenas por ``strip``, preservando integralmente o conteúdo.
    """
    texto = (texto or "").strip()
    if "<" not in texto:
        return texto
    texto = re.sub(r"<!--.*?-->", "", texto, flags=re.DOTALL)
    texto = re.sub(r"<script[^>]*>.*?</script>", "", texto, flags=re.DOTALL | re.IGNORECASE)
    texto = re.sub(r"<style[^>]*>.*?</style>", "", texto, flags=re.DOTALL | re.IGNORECASE)
    return texto.strip()


async def analisar_vaga_com_ia(texto_vaga: str) -> dict:
    """
    Analisa o conteúdo de uma vaga usando a API do DeepSeek, extraindo dados estruturados
    no formato JSON especificado para ATS e currículo ideal.

    O conteúdo pode ser **texto puro** copiado da página ou **código HTML bruto**
    (ex.: Inspecionar > Copiar > Copiar elemento). Antes do envio à API é aplicada
    a higienização leve de ``sanitizar_conteudo_vaga`` (remoção de ``<script>``,
    ``<style>`` e comentários HTML — texto puro passa intacto).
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


"""Schemas Pydantic (v2) para validação dos retornos JSON da API do DeepSeek.

Estes modelos espelham **exatamente** os contratos documentados na Seção 5.5 do
``carreira.MD`` e os acessos feitos pelos templates Jinja2
(``resultado.html``, ``vaga_detalhe.html``, ``curriculo.html``,
``curriculo_resultado.html``, ``adaptacao_detalhe.html``,
``pdf/curriculo_pdf.html`` e ``pdf/carta_pdf.html``).

**Regra de ouro:** schemas e templates devem permanecer rigorosamente
sincronizados — qualquer mudança em um exige a revisão do outro.

Design dos modelos:
- **Estritos** nos campos estruturais (``vaga``, ``dados_pessoais``,
  ``carta_apresentacao``, ``cargo``/``empresa``/``instituicao``/``curso`` dos
  itens, etc.): se a IA desviar dos nomes de chave ou dos tipos esperados, a
  validação falha e dispara o reembolso automático de créditos nas rotas.
- **Resilientes** nos campos opcionais (textos e listas com default): ``None``
  vindo da IA é normalizado para ``""`` (texto) ou ``[]`` (lista), garantindo
  que o JSON persistido nas colunas ``JSON`` do SQLAlchemy e renderizado nos
  templates nunca exponha ``None`` em campos opcionais.
"""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _normalizar_texto(value: Any) -> Any:
    """Converte ``None`` em string vazia em campos textuais opcionais."""
    return "" if value is None else value


def _normalizar_lista(value: Any) -> Any:
    """Converte ``None`` em lista vazia em campos de lista opcionais."""
    return [] if value is None else value


class DadosPessoaisSchema(BaseModel):
    """Dados pessoais do candidato (comum ao currículo base/adaptado)."""

    model_config = ConfigDict(extra="ignore")

    nome: str = ""
    email: str = ""
    telefone: str = ""
    localizacao: str = ""

    @field_validator("nome", "email", "telefone", "localizacao", mode="before")
    @classmethod
    def _normalizar_campos_textuais(cls, value: Any) -> Any:
        return _normalizar_texto(value)


class EstruturaExperienciaItem(BaseModel):
    """Dica de preenchimento do currículo ideal da vaga."""

    model_config = ConfigDict(extra="ignore")

    dica_de_preenchimento: str = ""

    @field_validator("dica_de_preenchimento", mode="before")
    @classmethod
    def _normalizar_dica(cls, value: Any) -> Any:
        return _normalizar_texto(value)


class VagaInfoSchema(BaseModel):
    """Informações estruturadas de uma vaga analisada (chave ``vaga``)."""

    model_config = ConfigDict(extra="ignore")

    empresa: str
    titulo_vaga: str
    modelo_trabalho: str = "Não informado"
    localidade: str | None = None
    cultura_e_valores: list[str] = Field(default_factory=list)
    atividades_principais: list[str] = Field(default_factory=list)
    requisitos_tecnicos: list[str] = Field(default_factory=list)
    requisitos_comportamentais: list[str] = Field(default_factory=list)

    @field_validator(
        "cultura_e_valores",
        "atividades_principais",
        "requisitos_tecnicos",
        "requisitos_comportamentais",
        mode="before",
    )
    @classmethod
    def _normalizar_listas(cls, value: Any) -> Any:
        return _normalizar_lista(value)


class CurriculoIdealSchema(BaseModel):
    """Currículo ideal sugerido pela IA para a vaga (dicas ATS)."""

    model_config = ConfigDict(extra="ignore")

    resumo_profissional_sugerido: str = ""
    palavras_chave_ats: list[str] = Field(default_factory=list)
    estruturas_de_experiencia: list[EstruturaExperienciaItem] = Field(default_factory=list)

    @field_validator("resumo_profissional_sugerido", mode="before")
    @classmethod
    def _normalizar_resumo(cls, value: Any) -> Any:
        return _normalizar_texto(value)

    @field_validator("palavras_chave_ats", "estruturas_de_experiencia", mode="before")
    @classmethod
    def _normalizar_listas(cls, value: Any) -> Any:
        return _normalizar_lista(value)


class VagaAnalisadaSchema(BaseModel):
    """Retorno completo de ``analisar_vaga_com_ia`` (coluna ``vaga_data``)."""

    model_config = ConfigDict(extra="ignore")

    vaga: VagaInfoSchema
    curriculo_ideal: CurriculoIdealSchema


class ExperienciaBaseItem(BaseModel):
    """Experiência profissional do currículo base."""

    model_config = ConfigDict(extra="ignore")

    cargo: str
    empresa: str
    periodo: str = ""
    descricao: str = ""

    @field_validator("periodo", "descricao", mode="before")
    @classmethod
    def _normalizar_textos_opcionais(cls, value: Any) -> Any:
        return _normalizar_texto(value)


class ExperienciaAdaptadaItem(BaseModel):
    """Experiência reescrita na adaptação (campo ``descricao_destacada``)."""

    model_config = ConfigDict(extra="ignore")

    cargo: str
    empresa: str
    periodo: str = ""
    descricao_destacada: str = ""

    @field_validator("periodo", "descricao_destacada", mode="before")
    @classmethod
    def _normalizar_textos_opcionais(cls, value: Any) -> Any:
        return _normalizar_texto(value)


class EducacaoItem(BaseModel):
    """Registro de formação acadêmica."""

    model_config = ConfigDict(extra="ignore")

    instituicao: str
    curso: str
    periodo: str = ""

    @field_validator("periodo", mode="before")
    @classmethod
    def _normalizar_periodo(cls, value: Any) -> Any:
        return _normalizar_texto(value)


class CurriculoEstruturadoSchema(BaseModel):
    """Retorno completo de ``estruturar_curriculo_base`` (coluna ``curriculo_estruturado``)."""

    model_config = ConfigDict(extra="ignore")

    dados_pessoais: DadosPessoaisSchema
    resumo_profissional: str = ""
    experiencias: list[ExperienciaBaseItem] = Field(default_factory=list)
    educacao: list[EducacaoItem] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)

    @field_validator("resumo_profissional", mode="before")
    @classmethod
    def _normalizar_resumo(cls, value: Any) -> Any:
        return _normalizar_texto(value)

    @field_validator("experiencias", "educacao", "skills", mode="before")
    @classmethod
    def _normalizar_listas(cls, value: Any) -> Any:
        return _normalizar_lista(value)


class CurriculoAdaptadoSchema(BaseModel):
    """Currículo adaptado à vaga (persistido na coluna ``curriculo_adaptado``)."""

    model_config = ConfigDict(extra="ignore")

    dados_pessoais: DadosPessoaisSchema
    resumo_profissional: str = ""
    experiencias: list[ExperienciaAdaptadaItem] = Field(default_factory=list)
    educacao: list[EducacaoItem] = Field(default_factory=list)
    skills_destaque: list[str] = Field(default_factory=list)

    @field_validator("resumo_profissional", mode="before")
    @classmethod
    def _normalizar_resumo(cls, value: Any) -> Any:
        return _normalizar_texto(value)

    @field_validator("experiencias", "educacao", "skills_destaque", mode="before")
    @classmethod
    def _normalizar_listas(cls, value: Any) -> Any:
        return _normalizar_lista(value)


class AdaptacaoResultadoSchema(BaseModel):
    """Retorno completo de ``adaptar_curriculo`` (envelope + ``carta_apresentacao``)."""

    model_config = ConfigDict(extra="ignore")

    curriculo_adaptado: CurriculoAdaptadoSchema
    carta_apresentacao: str

    @field_validator("carta_apresentacao")
    @classmethod
    def _carta_nao_vazia(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("carta_apresentacao não pode ser vazia")
        return value
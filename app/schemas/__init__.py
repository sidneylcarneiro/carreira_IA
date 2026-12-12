"""Schemas Pydantic do domínio.

O submódulo ``ia_schemas`` concentra os contratos de validação dos JSONs
retornados pela API do DeepSeek (Seção 5.5 do ``carreira.MD``), garantindo que
o que é persistido nas colunas JSON e renderizado nos templates obedeça sempre
a estrutura esperada.
"""

from .ia_schemas import (
    AdaptacaoResultadoSchema,
    CurriculoAdaptadoSchema,
    CurriculoEstruturadoSchema,
    CurriculoIdealSchema,
    DadosPessoaisSchema,
    EducacaoItem,
    EstruturaExperienciaItem,
    ExperienciaAdaptadaItem,
    ExperienciaBaseItem,
    VagaAnalisadaSchema,
    VagaInfoSchema,
)

__all__ = [
    "AdaptacaoResultadoSchema",
    "CurriculoAdaptadoSchema",
    "CurriculoEstruturadoSchema",
    "CurriculoIdealSchema",
    "DadosPessoaisSchema",
    "EducacaoItem",
    "EstruturaExperienciaItem",
    "ExperienciaAdaptadaItem",
    "ExperienciaBaseItem",
    "VagaAnalisadaSchema",
    "VagaInfoSchema",
]
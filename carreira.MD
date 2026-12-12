# 🚀 Sistema de Gestão de Carreira e Otimização ATS — Relatório Técnico Completo

> **Finalidade deste documento:** servir como fonte de conhecimento única e atualizada sobre o sistema, para que uma IA (ou qualquer desenvolvedor novo) possa dar continuidade ao desenvolvimento sem precisar "ler o projeto do zero" a cada conversa.

---

## 1. Visão Geral

O **Sistema de Gestão de Carreira e Otimização ATS** é uma aplicação web que ajuda candidatos a:

1. **Analisar vagas** com Inteligência Artificial (DeepSeek), extraindo dados estruturados (empresa, título, modelo de trabalho, requisitos técnicos/comportamentais, cultura/valores) e gerando um "currículo ideal" com palavras-chave ATS.
2. **Estruturar o currículo base** do usuário a partir de um arquivo (PDF, DOCX, TXT) ou texto colado, convertendo-o em dados JSON organizados.
3. **Adaptar o currículo** para cada vaga específica — reescrevendo experiências reais com foco no "match", **sem inventar informações** — e gerar também uma **carta de apresentação**.
4. **Gerar PDFs profissionais** separados (currículo adaptado + carta de apresentação) prontos para download.
5. **Gerenciar o processo seletivo** de cada vaga em um **quadro Kanban** (Candidatado → Entrevista → Não Selecionado → Contratado), sincronizado com o Dashboard.

O projeto nasceu para **substituir um sistema legado** e ser deployado em **nuvem moderna**, com foco em alta confiabilidade, segurança e código sustentável.

---

## 2. Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| **Backend** | Python 3.11, FastAPI, SQLAlchemy (ORM), Pydantic / Pydantic-Settings |
| **Banco de Dados** | PostgreSQL 15 |
| **IA** | API do DeepSeek (`deepseek-chat`) via `httpx` |
| **Frontend** | HTML5, TailwindCSS (CDN), HTMX 1.9, Alpine.js 3, Jinja2 |
| **Extras frontend** | SortableJS (drag & drop do Kanban), JS vanilla |
| **Autenticação** | Sessão por cookie (Starlette SessionMiddleware), login local (bcrypt via passlib) + Google OAuth (Authlib) |
| **Leitura de arquivos** | PyPDF2, python-docx |
| **Geração de PDF** | WeasyPrint (renderiza templates Jinja2 em HTML → PDF) |
| **Infra / Deploy** | Docker, Docker Compose, GitHub Actions (previsto, ainda não implementado) |
| **Qualidade** | Ruff/Black e pytest (**previstos nas regras, ainda não implementados**) |

**Versão da aplicação:** `2.0.0` (definida em `app/main.py`)

---

## 3. Arquitetura do Sistema

Padrão **Monolítico modular** (FastAPI + templates server-side):

```
Navegador (HTMX/Tailwind/Alpine)
        │
        ▼
   FastAPI (app/main.py)
   ├── Routers: auth, perfil, kanban  (+ rotas principais no main.py)
   ├── Services: deepseek, file, pdf
   ├── Models (SQLAlchemy) → PostgreSQL
   └── Templates Jinja2 (HTML) → respostas parciais/substituições via HTMX
```

**Características-chave da arquitetura:**

- **Server-side rendering com HTMX:** as páginas são renderizadas no servidor (Jinja2) e as atualizações dinâmicas são feitas por requisições HTMX que devolvem **fragmentos HTML** (ex.: `resultado.html`, `curriculo_resultado.html`, `adaptacao_resultado.html`). O saldo de créditos é atualizado no header via `hx-swap-oob`.
- **Banco JSON para dados da IA:** os resultados estruturados da DeepSeek são persistidos em colunas `JSON` (`vaga_data`, `curriculo_estruturado`, `curriculo_adaptado`), sem schemas rígidos no banco.
- **Sessão em cookie assinado:** o login usa `SessionMiddleware` do Starlette com `secret_key`; o id do usuário logado fica em `request.session["user_id"]` (importante para o OAuth do Google, que grava o `state` na sessão).
- **Sem API REST pública:** toda a comunicação é via formulários HTML/HTMX, com respostas HTML renderizadas (exceto os endpoints de download de PDF, que retornam `application/pdf`).

---

## 4. Estrutura de Diretórios

```
carreira_IA/
├── carreira.MD                    ← Este documento
├── app/
│   ├── main.py                    ← App FastAPI, rotas principais, montagem de routers/templates/static
│   ├── template_utils.py          ← Config. centralizada do Jinja2 (jinja_env + render) com autoescape HTML/XML
│   ├── config.py                  ← Settings (pydantic-settings), lê variáveis do .env
│   ├── database.py                ← Engine SQLAlchemy + SessionLocal + Base
│   ├── models.py                  ← Entidades ORM: Usuario, VagaAnalisada, CurriculoBase, CurriculoAdaptado
│   ├── dependencies.py            ← get_db, get_current_user, NotAuthenticatedError
│   ├── schemas/
│   │   ├── __init__.py            ← Re-exporta os schemas do domínio
│   │   └── ia_schemas.py          ← Schemas Pydantic (v2) dos retornos JSON da IA (contratos da §5.5)
│   ├── routers/
│   │   ├── auth.py                ← Login/registro/logout + Google OAuth
│   │   ├── perfil.py              ← Perfil, Assinatura, Segurança (GETs)
│   │   └── kanban.py              ← Quadro Kanban (CRUD de status de vaga)
│   ├── services/
│   │   ├── deepseek_service.py    ← Chamadas à API do DeepSeek (JSON prompts; suporta texto puro ou HTML colado)
│   │   ├── file_service.py        ← Extração de texto de PDF/DOCX/TXT
│   │   └── pdf_service.py         ← Geração dos PDFs (WeasyPrint + templates pdf/)
│   ├── templates/                 ← Templates Jinja2 (páginas + fragmentos HTMX)
│   │   └── pdf/                   ← Templates HTML dos PDFs (curriculo_pdf.html, carta_pdf.html)
│   └── static/img/                ← Imagens (gif tutorial do modal)
├── .venv/                         ← Ambiente virtual local (não versionado)
├── .env                           ← Segredos/configuração (NÃO versionado)
├── .env.example                   ← Modelo de configuração
├── ..clinerules                   ← Regras de engenharia para o Cline (personas, boas práticas)
├── docker-compose.yml             ← Orquestração (db postgres:15 + web)
├── Dockerfile                     ← Imagem python:3.11-slim com deps do WeasyPrint
├── requirements.txt               ← Dependências Python
└── test_import.py                 ← Smoke test de importação da app
```

---

## 5. Modelo de Dados (PostgreSQL)

Definido em `app/models.py`. As tabelas são criadas automaticamente no startup (`Base.metadata.create_all(bind=engine)` — **não há migrations Alembic**).

### 5.1 `usuario`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | Integer PK | autoincrement |
| `nome` | String(120) | indexado |
| `email` | String(120) | **unique**, indexado |
| `senha_hash` | String(255) | nullable — `NULL` para login via Google |
| `telefone` | String | nullable |
| `creditos_vaga` | Integer | default **10** |
| `creditos_curriculo` | Integer | default **10** |
| `creditos_adaptacao` | Integer | default **10** |
| `data_criacao` | DateTime(tz) | `server_default=func.now()` |

### 5.2 `vaga_analisada`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | Integer PK | |
| `id_usuario` | Integer FK → `usuario.id` | indexado |
| `vaga_data` | JSON | Resultado estruturado da IA (schema abaixo) |
| `url_original` | String(500) | nullable — permanece no schema por compatibilidade histórica; as novas análises (texto/HTML colado) gravam `NULL` |
| `texto_original` | Text | nullable — texto bruto usado na análise |
| `status_kanban` | String | nullable. Valores: `candidatado`, `entrevista`, `nao_selecionado`, `contratado`. `NULL` = fora do quadro |
| `data_criacao` | DateTime(tz) | |

### 5.3 `curriculo_base`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | Integer PK | |
| `id_usuario` | Integer FK → `usuario.id` | indexado |
| `texto_bruto` | Text | Texto extraído do arquivo/cola |
| `curriculo_estruturado` | JSON | JSON estruturado pela IA |
| `data_criacao` | DateTime(tz) | |

> **Regra de negócio:** o sistema usa sempre o `CurriculoBase` **mais recente** do usuário (`ORDER BY id DESC LIMIT 1`). Enviar um novo currículo **substitui** (na prática) o base usado nas adaptações.

### 5.4 `curriculo_adaptado`

| Coluna | Tipo | Observação |
|---|---|---|
| `id` | Integer PK | |
| `id_usuario` | Integer FK → `usuario.id` | indexado |
| `id_vaga` | Integer FK → `vaga_analisada.id` | indexado |
| `curriculo_adaptado` | JSON | Currículo adaptado (gerado pela IA) |
| `carta_apresentacao` | Text | Carta de apresentação |
| `data_criacao` | DateTime(tz) | |

> **Relação de negócio:** para cada vaga há **0 ou 1** adaptação por usuário (a query filtra `id_vaga` + `id_usuario`). Não há índice de unicidade no banco — a garantia é lógica.

### 5.5 Schemas JSON utilizados pela IA

**`vaga_data` (resultado de `analisar_vaga_com_ia`):**
```json
{
  "vaga": {
    "empresa": "nome_da_empresa",
    "titulo_vaga": "...",
    "modelo_trabalho": "Presencial/Remoto/Híbrido",
    "localidade": "cidade/estado ou null",
    "cultura_e_valores": ["..."],
    "atividades_principais": ["..."],
    "requisitos_tecnicos": ["..."],
    "requisitos_comportamentais": ["..."]
  },
  "curriculo_ideal": {
    "resumo_profissional_sugerido": "...",
    "palavras_chave_ats": ["..."],
    "estruturas_de_experiencia": [{"dica_de_preenchimento": "..."}]
  }
}
```

**`curriculo_estruturado` (resultado de `estruturar_curriculo_base`):**
```json
{
  "dados_pessoais": {"nome": "...", "email": "...", "telefone": "...", "localizacao": "..."},
  "resumo_profissional": "...",
  "experiencias": [{"cargo": "...", "empresa": "...", "periodo": "...", "descricao": "..."}],
  "educacao": [{"instituicao": "...", "curso": "...", "periodo": "..."}],
  "skills": ["..."]
}
```

**`curriculo_adaptado` (resultado de `adaptar_curriculo`, dentro de `curriculo_adaptado` JSON + `carta_apresentacao`):**
```json
{
  "curriculo_adaptado": {
    "dados_pessoais": {"nome": "...", "email": "...", "telefone": "...", "localizacao": "..."},
    "resumo_profissional": "...",
    "experiencias": [{"cargo": "...", "empresa": "...", "periodo": "...", "descricao_destacada": "..."}],
    "educacao": [{"instituicao": "...", "curso": "...", "periodo": "..."}],
    "skills_destaque": ["..."]
  },
  "carta_apresentacao": "..."
}
```

> **✅ Validação por schema:** os retornos JSON do DeepSeek são validados e normalizados via **Pydantic v2** (`app/schemas/ia_schemas.py` → `model_validate` → `model_dump`) **antes** da persistência e renderização. Se o modelo desviar do contrato, a chamada falha com `ValueError` descritivo e o crédito é reembolsado automaticamente (fluxo das rotas em `app/main.py`).
>
> **⚠️ Sensibilidade a mudanças:** os templates (`resultado.html`, `vaga_detalhe.html`, `adaptacao_detalhe.html`, PDFs) acessam os campos JSON diretamente por nome. **Regra de ouro:** schemas e templates devem permanecer rigorosamente sincronizados — altere prompts + schemas + templates sempre em conjunto.

---

## 6. Autenticação

### 6.1 Sessão
- `SessionMiddleware` (Starlette) assina um cookie de sessão com `settings.SESSION_SECRET`.
- `get_current_user` lê `request.session["user_id"]`; se ausente ou usuário inexistente, levanta `NotAuthenticatedError`, capturado por um handler global → redireciona para `/login` (303).
- **ATENÇÃO:** se `SESSION_SECRET` mudar entre execuções, todos os cookies antigos ficam ilegíveis e o OAuth do Google falha com `MismatchingStateError`. Mantenha o **mesmo secret** em todas as execuções.

### 6.2 Login local
- Cadastro (`POST /registro`): nome, email (normalizado em minúsculas), senha (mínimo 6 chars no HTML). Senha com hash **bcrypt** (passlib `CryptContext(schemes=["bcrypt"])`). Cria usuário com **10 créditos de cada tipo** e já loga.
- Login (`POST /login`): valida email + senha com `pwd_context.verify`.
- Logout (`POST /logout`): limpa a sessão e redireciona para `/login`.

### 6.3 Google OAuth (Authlib)
- Registrado com `client_kwargs={"scope": "openid email profile"}` e metadata descoberta de `https://accounts.google.com/.well-known/openid-configuration`.
- `GET /login/google` inicia o fluxo. A `redirect_uri` é derivada do host do navegador (`request.url_for("auth_google")`) **a menos que** `OAUTH_REDIRECT_BASE_URL` esteja preenchido (caso de proxy reverso/URL pública diferente).
- `GET /auth/google` é o callback: valida `state` (gravado na sessão), obtém `userinfo`, cria o usuário se o email não existir (`senha_hash=None`) e loga.
- Tratamento de erros: `MismatchingStateError`, `OAuthError` (`access_denied`), email indisponível. Com `OAUTH_DEBUG=true`, erros são exibidos em JSON (útil em dev).
- **Requisito de configuração:** no Google Cloud Console, as URIs de redirecionamento autorizadas devem incluir **exatamente** `http://localhost:8000/auth/google` e `http://127.0.0.1:8000/auth/google`.

---

## 7. Fluxos de Negócio

### 7.1 Análise de Vaga (`POST /analisar-vaga`)
1. Usuário **cola o conteúdo da vaga** na única caixa de texto do formulário da página `/` (HTMX) — aceita **texto puro** ou **código HTML bruto** (ex.: F12 > Inspecionar > Copiar > HTML interno / Copiar elemento). Se for HTML, uma **higienização leve** (`sanitizar_conteudo_vaga`, stdlib `re` + `html`) extrai apenas o conteúdo do `<body>` (descartando `<head>`, `<script>`, `<style>`, `<svg>`, `<noscript>`, comentários e atributos HTML), reduzindo ruído/tokens sem perder estrutura; o conteúdo limpo é então enviado à DeepSeek, que extrai os dados da vaga tanto de texto corrido quanto de HTML bruto.
2. Verifica e debita **1 crédito de vaga** (`usuario.creditos_vaga`).
3. Chama `analisar_vaga_com_ia(texto)` → retorna o JSON estruturado (`vaga_data`).
4. Salva em `VagaAnalisada` (id_usuario, vaga_data, url_original, texto_original).
5. Retorna o fragmento `resultado.html` via HTMX (sucesso ou erro).
6. **Reembolso automático:** se a IA falhar, o crédito é devolvido.

### 7.2 Estruturação do Currículo (`POST /upload-curriculo`)
1. Usuário envia **arquivo PDF/DOCX/TXT** ou **cola o texto** na página `/curriculo`.
2. Extrai o texto (`extrair_texto_de_arquivo` ou texto cru).
3. Verifica e debita **1 crédito de currículo**.
4. Chama `estruturar_curriculo_base(texto)` → JSON estruturado.
5. Salva em `CurriculoBase` (id_usuario, texto_bruto, curriculo_estruturado).
6. Retorna `curriculo_resultado.html` via HTMX.
7. Reembolso automático em caso de falha.

### 7.3 Adaptação de Currículo (`POST /gerar-adaptacao/{vaga_id}`)
1. Busca a vaga (validando ownership) e o `CurriculoBase` mais recente do usuário.
2. Verifica e debita **1 crédito de adaptação**.
3. Chama `adaptar_curriculo(curriculo_base, vaga_data)` → `curriculo_adaptado` + `carta_apresentacao`.
4. Salva em `CurriculoAdaptado` (id_usuario, id_vaga, curriculo_adaptado, carta_apresentacao).
5. O fragmento `adaptacao_resultado.html` substitui a célula de ações do dashboard (`#acao-<id>`) via HTMX, exibindo os botões de visualização/download.
6. Reembolso automático em caso de falha.
- **Regra de ouro da IA:** reescrever/destacar apenas dados REAIS existentes no currículo base; nunca inventar skills, empresas ou títulos.

### 7.4 Geração de PDFs (WeasyPrint)
- `GET /baixar-curriculo/{id}` → PDF do currículo adaptado (`curriculo_pdf.html`). Nome: `curriculo_<empresa>.pdf`.
- `GET /baixar-carta/{id}` → PDF da carta de apresentação (`carta_pdf.html`). Nome: `carta_apresentacao_<empresa>.pdf`.
- `GET /baixar-adaptacao/{id}` → redireciona (307) para `/baixar-curriculo/{id}` (rota legada).
- Ambos validam que a adaptação pertence ao usuário logado (`_carregar_adaptacao_com_vaga`).

### 7.5 Dashboard (`GET /dashboard`)
- Lista as vagas analisadas do usuário (mais recentes primeiro).
- Para cada vaga mostra: título, empresa, data de análise, link da vaga original (**renderizado apenas quando `url_original` existe** — análises antigas via URL; as novas análises gravam `NULL`), badge/etapa do Kanban e ações (Ver Análise, Gerar CV / Ver CV, CV PDF, Carta PDF, botão `+ Kanban`).

### 7.6 Quadro Kanban (`GET /kanban` e POSTs)
- 4 etapas: `candidatado`, `entrevista`, `nao_selecionado`, `contratado` (com cores Tailwind e rótulos).
- **Regra de design:** o quadro começa **vazio**; a vaga entra apenas quando o usuário clica em "+ Kanban" (`POST /kanban/adicionar/{id}` → status `candidatado`).
- Movimentação via **drag & drop (SortableJS)** ou **select** nos cards (`POST /kanban/mover/{id}` com `status` via FormData).
- Remoção (`POST /kanban/remover/{id}`) apenas limpa `status_kanban = NULL`; a vaga permanece no dashboard.

### 7.7 Perfil / Assinatura / Segurança
- **Perfil** (`GET|POST /perfil`): edita nome e telefone; email é somente leitura (usado para login).
- **Assinatura** (`GET /assinatura`): mostra os 3 saldos de crédito e um botão "Comprar +10 Créditos por R$ 10,00" — **⚠️ botão sem backend implementado** (apenas visual).
- **Segurança** (`GET /seguranca`): exibe o formulário de troca de senha (apenas para contas com `senha_hash` local). **`POST /seguranca`** (implementado e funcional): valida a senha atual via bcrypt (`pwd_context.verify`), exige nova senha com mínimo de 6 caracteres, confirmação idêntica e nova senha diferente da atual; gera o novo hash, persiste no banco (`db.commit`/`db.refresh`) e renderiza a página com mensagem de sucesso. Em qualquer erro de validação, a página é re-renderizada com a mensagem descritiva. Contas Google (`senha_hash` nulo) recebem aviso de que a alteração deve ser feita na própria conta Google.

---

## 8. Sistema de Créditos

| Tipo | Campo no `usuario` | Consumido por | Valor | Reembolso em falha |
|---|---|---|---|---|
| Crédito de vaga | `creditos_vaga` | `POST /analisar-vaga` | 1 | ✅ sim |
| Crédito de currículo | `creditos_curriculo` | `POST /upload-curriculo` | 1 | ✅ sim |
| Crédito de adaptação | `creditos_adaptacao` | `POST /gerar-adaptacao/{id}` | 1 | ✅ sim |

- Novo usuário (cadastro local ou Google) recebe **10 de cada**.
- O saldo é atualizado via **`hx-swap-oob="outerHTML"`** nos fragmentos de resultado, mantendo o header sempre em sincronia.
- **Não há** compra/recarga funcional, plano, assinatura recorrente, historico de transações nem painel administrativo.

---

## 9. Integrações Externas

| Integração | Uso | Observações |
|---|---|---|
| **DeepSeek API** (`https://api.deepseek.com/v1/chat/completions`) | Análise de vaga, estruturação de currículo, adaptação de currículo | Modelo `deepseek-chat`; chave em `DEEPSEEK_API_KEY`; timeout 60s; parse de JSON estrito com **validação/normalização Pydantic** (`app/schemas/ia_schemas.py`) — falhas de parse ou de contrato viram exception e reembolsam o crédito |
| **Google OAuth** (Authlib) | Login social | Requer `GOOGLE_CLIENT_ID`/`GOOGLE_CLIENT_SECRET` cadastrados no Google Cloud Console |
| **CDNs frontend** | HTMX, Tailwind, Alpine, SortableJS | Servidos via CDN (unpkg/jspm/cdn.jsdelivr/cdn.tailwindcss.com) — **requer internet no browser** |

---

## 10. Endpoints (Tabela de Referência)

### Router principal (`app/main.py`)

| Método | Rota | Descrição | Requer login | Crédito |
|---|---|---|---|---|
| GET | `/` | Página inicial — Analisar Vaga | ✅ (dependência default) | — |
| GET | `/curriculo` | Página Meu Currículo (envio + base salvo) | ✅ | — |
| GET | `/dashboard` | Dashboard de vagas | ✅ | — |
| GET | `/vagas/{vaga_id}` | Detalhe da análise da vaga | ✅ (ownership) | — |
| POST | `/analisar-vaga` | Analisa vaga (texto puro ou HTML colado) via HTMX | ✅ | 1 vaga |
| POST | `/upload-curriculo` | Estrutura currículo (arquivo ou texto) | ✅ | 1 currículo |
| POST | `/gerar-adaptacao/{vaga_id}` | Gera currículo adaptado + carta | ✅ | 1 adaptação |
| GET | `/baixar-curriculo/{id}` | Download PDF do currículo | ✅ (ownership) | — |
| GET | `/baixar-carta/{id}` | Download PDF da carta | ✅ (ownership) | — |
| GET | `/baixar-adaptacao/{id}` | Redireciona para `/baixar-curriculo` | ✅ | — |
| GET | `/adaptacao/{id}` | Detalhe da adaptação (CV + carta) | ✅ (ownership) | — |
| GET | `/static/*` | Arquivos estáticos (montado) | — | — |

### Router autenticação (`app/routers/auth.py`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/login` | Tela de login (suporta `?erro=...`) |
| GET | `/registro` | Tela de cadastro |
| POST | `/registro` | Cria conta + login |
| POST | `/login` | Login com email/senha |
| POST | `/logout` | Encerra sessão |
| GET | `/login/google` | Inicia OAuth Google |
| GET | `/auth/google` | Callback OAuth Google |

### Router perfil (`app/routers/perfil.py`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/perfil` | Página de perfil |
| POST | `/perfil` | Salva nome/telefone |
| GET | `/assinatura` | Assinatura e saldo |
| GET | `/seguranca` | Página de segurança/troca de senha |
| POST | `/seguranca` | Altera a senha (valida senha atual via bcrypt, min. 6 chars e confirmação) |

### Router Kanban (`app/routers/kanban.py`)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/kanban` | Quadro Kanban |
| POST | `/kanban/adicionar/{vaga_id}` | Adiciona vaga ao quadro (badge via HTMX) |
| POST | `/kanban/mover/{vaga_id}` | Move de etapa (`status` via FormData) |
| POST | `/kanban/remover/{vaga_id}` | Remove do quadro (mantém no dashboard) |

> **Proteção por ownership:** todas as rotas que acessam registros filtram por `id_usuario` (o usuário só enxerga os próprios dados). O padrão é implementado com queries `WHERE id = ? AND id_usuario = ?`.

---

## 11. Camada de Serviços

### `deepseek_service.py`
- `_chamar_deepseek(system_prompt, user_content, schema=None)`: POST para `/v1/chat/completions`, extrai `choices[0].message.content`, faz `json.loads` e, quando `schema` (Pydantic) é informado, valida/normaliza o dict com `model_validate` → `model_dump`. Levanta exceptions descritivas para erro HTTP, JSON inválido, campo faltante ou **contrato inválido** (`ValidationError` → `ValueError`).
- `sanitizar_conteudo_vaga(texto)`: sanitização com stdlib (`re` + `html`) — se o conteúdo for HTML, extrai apenas o conteúdo do `<body>` (descarta `<head>`/`<!DOCTYPE>`), remove blocos `<script>`, `<style>`, `<svg>`, `<noscript>`, `<iframe>`, `<template>`, comentários e tags não textuais (`<link>`, `<meta>`, `<img>`, `<input>`, ...), limpa atributos (`<div class=... data-x=...>` → `<div>`) preservando a hierarquia (`<h1>`-`<h6>`, `<p>`, `<ul>`, `<li>`, `<div>`, `<section>`) e normaliza espaços/entidades HTML para economizar tokens; texto puro passa intacto.
- `analisar_vaga_com_ia(texto)`: aceita **texto puro ou código HTML bruto colado** (aplica `sanitizar_conteudo_vaga` internamente antes do envio); prompt ATS instrui a ignorar marcações HTML/atributos → JSON `vaga_data` **validado por `VagaAnalisadaSchema`**.
- `estruturar_curriculo_base(texto)`: prompt estruturador → JSON currículo base **validado por `CurriculoEstruturadoSchema`**.
- `adaptar_curriculo(curriculo_json, vaga_json)`: prompt com **regras de não-invenção** → `{curriculo_adaptado, carta_apresentacao}` **validado por `AdaptacaoResultadoSchema`** (carta não pode ser vazia).

> **✅ Validação Pydantic integrada:** os retornos JSON da IA são validados e normalizados via `app/schemas/ia_schemas.py` **antes** de serem persistidos nas colunas JSON e renderizados nos templates. O `model_dump()` retorna dicionários puros (compatíveis com SQLAlchemy JSON e com o chamador em `app/main.py`). Campos opcionais recebem defaults seguros (`None` → `""` ou `[]`); desvios estruturais de chaves/tipos levantam `ValueError` descritivo, acionando o **reembolso automático de créditos** nas rotas. A exceção de contrato é lançada como `ValueError` (não como `ValidationError`) propositalmente, para manter o contrato público do serviço simples.

### `file_service.py`
- `extrair_texto_de_arquivo(nome_arquivo, data)`: roteia por extensão (`pdf` → PyPDF2, `docx` → python-docx, `txt` → decodificação utf-8). Formato não suportado → `ValueError`.

### `pdf_service.py`
- `gerar_pdf_curriculo(curriculo_json, usuario, vaga_data)`: renderiza `curriculo_pdf.html` e converte com WeasyPrint.
- `gerar_pdf_carta(carta_texto, usuario, vaga_data)`: renderiza `carta_pdf.html` (que divide o texto em parágrafos e inclui cabeçalho/destinatário/data/assinatura).
- `_slugify`, `_vaga_da_empresa`, `_paragrafos`: utilitários de nomes de arquivo e formatação.

---

## 12. Frontend (Templates)

**Base:** `base.html` — nav bar com avatar/dropdown (Alpine.js), saldo de créditos (3 badges com `id` para `hx-swap-oob`), links para Analisar Vaga, Meu Currículo, Dashboard e Kanban. Também define o **CSS compartilhado de proteção contra clique duplo**: enquanto um `<form>` HTMX está com `.htmx-request`, o botão de submit é desativado visualmente e o rótulo original é trocado pelo rótulo de carregamento (`.btn-lbl-carregando`).

| Template | Página | Características |
|---|---|---|
| `index.html` | Analisar Vaga | Campo único de texto/HTML colado (sem abas URL/Texto), **botão protegido contra clique duplo** (`hx-disabled-elt` + spinner `Analisando vaga com IA...` durante a requisição HTMX), modal de ajuda com GIF tutorial (`tutorial-copiar-html.gif`) e passos atualizados (Ctrl+A/Ctrl+C ou F12 > Copiar), form HTMX → `#resultado` |
| `resultado.html` | Fragmento HTMX | Sucesso (dados da vaga + currículo ideal) ou erro; atualiza `#creditos_vaga` OOB |
| `curriculo.html` | Meu Currículo | Envio de arquivo ou texto (HTMX com proteção contra clique duplo via `hx-disabled-elt` + loading) + exibição do currículo base atual |
| `curriculo_resultado.html` | Fragmento HTMX | Resumo do currículo estruturado; atualiza `#creditos_curriculo` OOB |
| `dashboard.html` | Dashboard | Responsivo (grid desktop / card mobile); ações por vaga; botão Kanban (HTMX) |
| `vaga_detalhe.html` | Detalhe da Análise | Cultura, atividades, requisitos, dicas ATS |
| `adaptacao_resultado.html` | Fragmento HTMX | Substitui `#acao-<id>` com botões Ver CV / PDFs; atualiza `#creditos_adaptacao` OOB |
| `adaptacao_detalhe.html` | Detalhe da Adaptação | CV adaptado + carta; botões de download PDF |
| `kanban.html` | Quadro Kanban | SortableJS (drag & drop), select por card, contadores, empty state |
| `login.html` / `registro.html` | Auth | Login Google + email/senha |
| `perfil.html` | Perfil | Form nome/telefone (email readonly) |
| `assinatura.html` | Assinatura | 3 cartões de saldo + botão comprar (estático) |
| `seguranca.html` | Segurança | Form de troca de senha (POST `/seguranca` implementado; alertas de erro/sucesso) |
| `pdf/curriculo_pdf.html` | PDF CV | A4, numeração de páginas, blocos estilizados |
| `pdf/carta_pdf.html` | PDF Carta | Cabeçalho com nome/contato, destinatário, data, parágrafos, assinatura |

**Bibliotecas CDN:** HTMX 1.9.10, Alpine.js 3.x, TailwindCSS CDN, SortableJS 1.15.2. **Sem build step** (sem npm, sem bundler).

---

## 13. Configuração e Ambiente

### 13.1 Variáveis de ambiente (`.env` / `pydantic-settings`)
Lidas por `app/config.py` (classe `Settings`) a partir do arquivo `.env`. Lista completa:

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `DATABASE_URL` | ✅ | — | URL do PostgreSQL (ex.: `postgresql://user:pass@host/db`) |
| `DEEPSEEK_API_KEY` | ✅ | — | Chave da API do DeepSeek |
| `SESSION_SECRET` | ⚠️ | `dev-secret-key-change-me` | Chave de assinatura do cookie de sessão (trocar em produção; manter estável entre execuções) |
| `GOOGLE_CLIENT_ID` | — | `""` | OAuth Google (vazio = botão desativado com aviso) |
| `GOOGLE_CLIENT_SECRET` | — | `""` | OAuth Google |
| `BASE_URL` | — | `http://localhost:8000` | URL pública do app |
| `OAUTH_REDIRECT_BASE_URL` | — | `""` | Base para redirect OAuth (só preencher atrás de proxy reverse) |
| `OAUTH_DEBUG` | — | `false` | Expor erros reais do OAuth em JSON (dev) |

### 13.2 Banco de dados
- Sem migrations (Alembic ausente). Tabelas criadas no startup.
- Ambiente local testável com Docker (`postgres:15`), mas o `.env` local aponta direto para um PostgreSQL (local ou outro host).

### 13.3 Dependências Python (`requirements.txt`)
`fastapi`, `uvicorn[standard]`, `sqlalchemy`, `psycopg2-binary`, `psycopg[binary]`, `pydantic-settings`, `httpx`, `jinja2`, `python-multipart`, `authlib`, `itsdangerous`, `passlib[bcrypt]`, **`bcrypt==4.0.1`** (pin necessário para compatibilidade com passlib), `PyPDF2`, `python-docx`, `weasyprint`.

> **⚠️ Observação importante (validação local):** o ambiente virtual local (`.venv`) **não está com `weasyprint` instalado** — `import` falha com `ModuleNotFoundError: No module named 'weasyprint'` (verificado em execução). O pacote precisa das bibliotecas de sistema (`pango/cairo/gdk-pixbuf`, `libffi-dev`, `shared-mime-info`), que o Dockerfile instala, mas o venv local não. Para rodar local, instale com `pip install weasyprint` e as libs de sistema do SO.

---

## 14. Docker e Deploy

### `Dockerfile`
- Base `python:3.11-slim` + apt libs do WeasyPrint (pango, cairo, gdk-pixbuf, libffi-dev, shared-mime-info, fonts-dejavu-core).
- Instala requirements, copia código, roda `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`.

### `docker-compose.yml`
- **`db`**: PostgreSQL 15, porta 5432, volume `pgdata`, credenciais padrão `postgres/postgres`, DB `carreira_db`.
- **`web`**: build do Dockerfile, porta 8000, volume `.:/app` (reload de código), `depends_on: db`, variáveis injetadas a partir do `.env` do host.
- Rodar com `docker compose up --build`.

### CI/CD
- **GitHub Actions está previsto nas regras do projeto (`..clinerules`), mas ainda não existe** nenhum workflow (não há `.github/` versionado). O repo remoto é `https://github.com/sidneylcarneiro/carreira_IA` (branch `main`).

---

## 15. Segurança e Boas Práticas

O arquivo `..clinerules` define regras estritas de engenharia. Status atual:

| Regra | Status |
|---|---|
| Segredos fora do código; `.env` via pydantic-settings e no `.gitignore` | ✅ Implementado (`.env` não versionado) |
| ORM SQLAlchemy (sem SQL bruto) | ✅ Implementado (todos os acessos usam ORM) |
| Autoescape do Jinja2 contra XSS | ✅ **Implementado** — `app/template_utils.py` cria um único `Environment` com `autoescape=select_autoescape(["html", "xml"])` (Jinja2), escapando HTML/XML por padrão em todos os templates (páginas, fragmentos HTMX e PDFs). Dados de usuário/IA renderizados com `{{ }}` saem escapados |
| Rate limiting nas rotas que disparam o DeepSeek | ⛔ **Ainda não implementado** — risco de custo excessivo |
| Type hints no código Python | 🟡 Parcial (presente nas assinaturas de rotas, ausente em vários pontos) |
| Ruff/Black | ⛔ Não configurado (sem `pyproject.toml`/`ruff.toml`) |
| Conventional Commits | ✅ Histórico usa `feat:`, `fix:`, `style:`, `chore:` |
| Testes pytest | ⛔ Não existem (só `test_import.py` como smoke test) |
| Testes de integração com Postgres efêmero (Docker) | ⛔ Não existem |

**Observações adicionais de segurança:**
- `https_only=False` no middleware de sessão (intencional para dev; usar `True` em produção atrás de HTTPS).
- `OAUTH_DEBUG` deve ficar `false` em produção (expõe detalhes de erro em JSON).
- **XSS:** o Jinja2 é configurado **uma única vez** em `app/template_utils.py` (`jinja_env` + helper `render()`) com `autoescape=select_autoescape(["html", "xml"])`; `main.py`, `auth.py`, `perfil.py`, `kanban.py` e `pdf_service.py` consomem o mesmo ambiente. Todo dado de usuário/IA renderizado com `{{ }}` é escapado automaticamente (HTML/XML).
- Não há proteção CSRF explícita (padrão de formulários server-side + `SameSite=Lax`); é um ponto a considerar em produção.
- Não há paginação nas listagens (dashboard/kanban) — a query cresce conforme o acúmulo de vagas.

---

## 16. Histórico de Versão (Git)

Branch `main` (única branch, local e remoto `origin`). Últimos commits (mais recente primeiro):

| Data | Commit | Descrição |
|---|---|---|
| 2026-12-12 | `2c56752` | fix: bloqueia botao durante analise htmx e aprimora sanitizacao de html |
| 2026-12-12 | `0030b02` | refactor: remove extracao por url e unifica analise por texto ou html |
| 2026-12-12 | `44a893c` | feat: adiciona validação pydantic para retornos json da ia |
| 2026-12-12 | `05c7b80` | chore: remove arquivo residual vazio (`sistema_gestao_carreira.txt`) |
| 2026-12-05 | `3714847` | refactor: centraliza templates jinja2 e habilita autoescape contra xss |
| 2026-11-21 | `d7b7469` | docs: atualiza referencia de commit no carreira.MD |
| 2026-11-21 | `3ad2922` | feat: implementa rota post de seguranca para troca de senha |
| 2026-11-21 | `4d87c53` | feat: gera currículo adaptado e carta de apresentação em PDFs separados |
| 2026-11-21 | `5a12cf3` | style: melhora responsividade do dashboard e remove quebra de linha nos botões |
| 2026-11-21 | `eec2f4c` | feat: adiciona quadro kanban sincronizado com o dashboard |
| 2026-11-21 | `3089068` | fix: padroniza botões do dashboard após gerar adaptação via HTMX |
| 2026-11-21 | `e9c4e0d` / `27d0834` | fix: modal de ajuda com JS nativo e correção do GIF |
| 2026-11-21 | `ca31f0c` | feat: colar URL como opção padrão na análise de vaga |
| 2026-11-21 | `c6a3941` | feat: modal de ajuda com GIF tutorial |
| 2026-11-21 | `ec25c0a` | feat: visualização de vagas, currículo base, adaptações e edição de perfil |
| 2026-11-15 | `8a884cf` | feat: dropdown moderno de usuário e telas de perfil/assinatura/segurança |
| 2026-11-15 | `5dec05c` / `18ceaab` | chore/feat: OAuth Google real via authlib e debug |
| 2026-11-15 | `4a00951` | feat: sistema de 3 créditos, leitura de PDF/DOCX e dashboard de match |
| 2026-11-15 | `e0fd1fe` | feat: extração de URL via Jina Reader e toggle no frontend |
| 2026-11-14 | `f4738fa` | feat: frontend HTMX, rotas FastAPI e serviço DeepSeek |
| 2026-11-14 | `0990a8b` | chore: setup inicial do docker, requirements e gitignore |

---

## 17. Estado Atual — Bugs Conhecidos e Pontos de Atenção

1. ~~**🔴 Formulário de troca de senha quebrado:** `seguranca.html` fazia `POST /seguranca`, mas só existia `GET /seguranca` em `app/routers/perfil.py` → **405 Method Not Allowed**.~~ → ✅ **Resolvido:** `POST /seguranca` implementado em `app/routers/perfil.py` (valida senha atual via `pwd_context.verify`, min. 6 caracteres, confirmação idêntica e senha diferente da atual; persiste o novo hash bcrypt e exibe feedback de sucesso/erro na própria página).
2. **🔴 WeasyPrint ausente no `.venv` local:** `from weasyprint import HTML` falha no ambiente virtual local (funciona no container Docker, que instala libs de sistema). Para rodar local é preciso instalar a dependência e as libs nativas (pango/cairo/gdk-pixbuf).
3. **🟠 Botão "Comprar +10 Créditos" sem backend:** `assinatura.html` tem apenas visual; não há rota de compra/recarga. O saldo de créditos só pode ser *consumido* — não há como aumentar além dos 10 iniciais.
4. ~~**🟠 Sem validação de schema da IA:** respostas do DeepSeek são salvas como JSON sem validação Pydantic. Variações de formato do modelo podem quebrar templates e PDFs.~~ → ✅ **Resolvido:** schemas Pydantic v2 criados em `app/schemas/ia_schemas.py` e integrados em `_chamar_deepseek` (`VagaAnalisadaSchema`, `CurriculoEstruturadoSchema`, `AdaptacaoResultadoSchema`). O JSON é validado/normalizado (`model_validate` → `model_dump`) antes da persistência; desvios de contrato levantam `ValueError` e acionam o reembolso automático de crédito nas rotas.
5. **🟠 Rate limiting inexistente:** sem proteção contra abuso/custo nas rotas que chamam a DeepSeek.
6. ~~**🟡 Duplicação do helper `render` e de `env` Jinja2:** `main.py`, `auth.py`, `perfil.py` e `kanban.py` criam seu próprio `Environment`/`render()`. Fatorar em módulo comum simplificaria a manutenção.~~ → ✅ **Resolvido:** centralizado em `app/template_utils.py` (módulo único `jinja_env` + helper `render()` com `status_code`), consumido por `main.py`, `auth.py`, `perfil.py`, `kanban.py` e `pdf_service.py` (que usa `jinja_env.get_template("pdf/...")`).
7. **🟡 Sem migrations:** `create_all` não evolui schemas existentes; mudanças em tabelas exigem drop/recriação ou introdução de Alembic.
8. ~~**🟡 Arquivo `sistema_gestao_carreira.txt` vazio** no raiz (placeholder/resquício).~~ → ✅ **Resolvido:** arquivo removido do repositório (`chore: remove arquivo residual vazio`).
9. **🟡 Sem paginação** em dashboard/kanban.
10. **🟡 Frontend depende de CDN:** Tailwind/HTMX/Alpine/SortableJS via CDN — sem build step, mas requer internet no browser do usuário final.
11. ~~**🟠 Autoescape XSS desabilitado:** nenhum `Environment` Jinja2 do projeto é criado com `autoescape=True`; dados oriundos da IA e dos formulários são renderizados diretamente com `{{ }}`.~~ → ✅ **Resolvido:** `autoescape=select_autoescape(["html", "xml"])` habilitado no `Environment` centralizado em `app/template_utils.py` (válido para páginas, fragmentos HTMX e templates de PDF).

---

## 18. Lacunas em Relação ao Roadmap (regras `..clinerules`)

- **Personas de engenharia definidas, mas não exploradas:** `@TechLead`, `@Frontend`, `@AI_Engineer`, `@DevOps`, `@QA_SecOps`.
- **CI/CD ausente:** sem `.github/workflows` versionados.
- **Testes ausentes:** sem `pytest`, sem testes de integração.
- **Qualidade de código parcial:** sem Ruff/Black, type hints incompletos.
- **Segurança incompleta:** autoescape do Jinja2 **habilitado** (✅ — centralizado em `app/template_utils.py` com `select_autoescape(["html", "xml"])`); ainda pendentes: rate limiting, CSRF e hardening de produção.
- **Monetização pendente:** assinatura/compra de créditos (botão estático).
- **Admin/backoffice inexistente:** não há painel administrativo, gestão de usuários ou controle de créditos.

---

## 19. Recomendações e Roadmap Sugerido

**Curto prazo (correções críticas):**
1. ~~Implementar `POST /seguranca` (troca de senha) ou esconder o formulário~~ → ✅ **Concluído:** rota `POST /seguranca` implementada e funcional em `app/routers/perfil.py`.
2. Documentar/viabilizar o ambiente local com WeasyPrint (instalar libs e dependência; ou rodar exclusivamente via Docker).
3. ~~Introduzir validação Pydantic para os JSONs da IA (com fallback/retry se o modelo desviar do schema).~~ → ✅ **Concluído:** schemas em `app/schemas/ia_schemas.py` validam e normalizam os retornos do DeepSeek (campos opcionais com defaults seguros); desvios estruturais levantam `ValueError` e acionam o reembolso automático de crédito nas rotas.

**Médio prazo (robustez e escala):**
4. Criar suite `pytest` (unitário: services/JSON; integração: endpoints com Postgres efêmero via Docker).
5. Implementar **rate limiting** nas rotas da DeepSeek.
6. Adicionar **Alembic** para migrations versionadas.
7. Configurar **Ruff/Black** + pre-commit e completar type hints.
8. Criar **GitHub Actions** (lint, testes, build da imagem Docker e deploy).

**Médio/longo prazo (produto):**
9. Monetização real: planos, pagamentos (Pix/cartão) e recarga de créditos.
10. Edição manual do currículo estruturado (hoje é apenas leitura).
11. Histórico de versões do currículo base (hoje o novo substitui silenciosamente o anterior).
12. Painel admin/backoffice.
13. Melhorias de arquitetura: ~~centralizar templates/env Jinja2~~ ✅ **concluído** (ver `app/template_utils.py`); revisar `https_only`, CSRF e preparar deploy em nuvem (proxy reverso/HTTPS/S3 para estáticos).

---

*Documento gerado em 12/12/2026 a partir da análise do repositório `carreira_IA` (branch `main`, commit `2c56752` — `fix: bloqueia botao durante analise htmx e aprimora sanitizacao de html`). Atualize este arquivo sempre que o sistema evoluir.*


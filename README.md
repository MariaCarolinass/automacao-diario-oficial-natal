# Automação Diário Oficial de Natal

Automação para registrar publicações do Diário Oficial de Natal (RN), extrair texto por página e consultar metadados pela API. A evolução para busca e avaliação está no [backlog](docs/implementation-status.md).

## Estrutura do Projeto

```
.
├── api/
│   ├── __init__.py
│   ├── main.py          # FastAPI app
│   ├── models.py        # Modelos SQLAlchemy
│   ├── database.py      # Conexão com PostgreSQL
│   └── crud.py          # Funções CRUD (inserção, consulta, deleção)
├── scripts/
│   ├── run.py           # Coleta e download
│   └── process.py       # Extração e segmentação de PDFs armazenados
├── automation/
│   ├── __init__.py
│   ├── dom_scraper.py        # Carregar site e selecionar informações de PDFs
│   ├── driver_manager.py     # Configuração Selenium/Firefox
│   ├── pdf_handler.py        # Utilitário legado de download de PDFs
│   └── utils.py              # Utilitários
├── config/
│   └── settings.py      # Configurações do projeto
├── processing/          # Extração por página e geração de segmentos
├── migrations/          # Migrações do banco
├── downloads/           # Armazenamento local dos PDFs
├── screenshot/          # Imagens de captura de tela
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env
```

## Funcionalidades

1. **Automação DOM**
   - Seleciona mês e ano do DOM de Natal e percorre as páginas de resultados.
   - Registra título, URL oficial, mês e ano em PostgreSQL e baixa PDFs para armazenamento local persistente. A coluna legada `uploaded_at` indica a data de registro para essas linhas.

2. **Processamento local**
   - Extrai texto de PDFs já armazenados, mantém a numeração original das páginas e grava segmentos rastreáveis em PostgreSQL.
   - Marca páginas sem texto como `needs_ocr` e registra falhas de leitura separadamente.

3. **API FastAPI**
   - Rota principal `/` lista os registros disponíveis.
   - Rota `/files/` permite:
     - Listar todos os arquivos.
     - Filtrar por **mês** e **ano**.
   - Rota `DELETE /files/` para remover registros do banco por mês/ano.

4. **Banco de Dados PostgreSQL**
   - Armazena registros de ingestão, páginas e segmentos dos PDFs coletados.
   - Configurável via `.env`.

## Configuração

### 1. Dependências

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Variáveis de Ambiente (.env)

```env
POSTGRES_USER=admin
POSTGRES_PASSWORD=123
POSTGRES_DB=bd
POSTGRES_HOST=db
POSTGRES_PORT=5432

DATABASE_URL=postgresql+psycopg2://admin:123@db:5432/bd
DOWNLOAD_DIR=./downloads
```

## Executando Localmente

### 1. Rodando a API

Com o PostgreSQL disponível, aplique a migração antes de iniciar a API ou a coleta. Para atualizar um banco existente, faça backup e ensaie em uma cópia. A migração preserva os registros legados, inclusive URLs de uploads antigos.

```bash
python -m alembic upgrade head
uvicorn api.main:app --reload
```
Acesse no navegador: `http://localhost:8000/`

### 2. Rodando a automação

Configure `DATABASE_URL` com o host acessível de onde o comando roda e `DOWNLOAD_DIR` como um diretório persistente e gravável. Use o mesmo diretório entre execuções.

```bash
python -m scripts.run --month 7 --year 2025
```

Informe os dois parâmetros juntos ou execute `python -m scripts.run` para usar o mês anterior no fuso de Natal. A CLI registra o resultado de cada execução e retorna código 1 em falha de coleta, persistência ou download e código 2 para argumentos inválidos. Uma página explicitamente vazia encerra com zero registros.

A ingestão reutiliza o registro da URL oficial e pula arquivos íntegros já armazenados. Use `--refresh` para revalidar arquivos conhecidos, com requisição condicional quando o portal fornece validadores. Volte a executar o mesmo período para retomar downloads falhos ou ausentes.

Os seletores e a paginação foram exercitados em uma fixture local. A validação no portal oficial segue pendente após HTTP 403 durante a sondagem da DOM-01. Consulte as condições de acesso antes de rodar a coleta.

### 3. Processando os PDFs armazenados

```bash
python -m scripts.process --month 7 --year 2025
```

Use o mesmo banco e `DOWNLOAD_DIR` da coleta, com a migração aplicada. O comando lê apenas os arquivos locais e pode ser repetido sem recriar segmentos já atualizados. Páginas sem texto ficam registradas para OCR futuro, inclusive em documentos que também têm páginas com texto. O código de saída 1 indica falha. Em Docker, execute o mesmo comando com `docker-compose exec api`.

### Testes locais

Com as dependências, Firefox e Geckodriver instalados, execute `python -m unittest discover -s tests -v`. A suíte usa uma página sintética e respostas HTTP simuladas. Para incluir testes de migração e concorrência, configure `DOM_TEST_DATABASE_URL` com um PostgreSQL descartável que permita criar schemas.

## Docker

### 1. Build e Up
```bash
docker-compose --env-file .env build
docker-compose --env-file .env up -d db
# Confirme que o banco está pronto antes de aplicar a migração.
docker-compose exec db pg_isready
docker-compose run --rm api python -m alembic upgrade head
docker-compose --env-file .env up -d
```

### 2. Executando o script de automação dentro do container
```bash
docker-compose exec -e PYTHONPATH=/app api python -m scripts.run --month 7 --year 2025
```

### 3. Acessando a API via container
- URL: `http://localhost:8000/`
- Listar arquivos: `http://localhost:8000/files/`
- Filtrar arquivos por mês/ano: `http://localhost:8000/files/?month=7&year=2025`

## Tecnologias Utilizadas

- **Python 3.11** – Linguagem principal do projeto.
- **FastAPI** – Framework para construir a API REST.
- **SQLAlchemy** – ORM para integração com PostgreSQL.
- **PostgreSQL** – Banco de dados relacional para armazenar registros de PDFs.
- **Selenium + Firefox (Geckodriver)** – Automação do navegador para coletar metadados do Diário Oficial de Natal.
- **Requests** – Download HTTP validado dos PDFs oficiais.
- **Alembic** – Migrações PostgreSQL para instalações novas e bancos legados.
- **pypdf** – Extração de texto por página.
- **Docker** – Containerização da aplicação para facilitar deploy.
- **Docker Compose** – Orquestração do serviço API e banco de dados em ambiente local.
- **python-dotenv** – Gerenciamento de variáveis de ambiente.
- **Xvfb** – Execução headless do Selenium em containers Linux.

## Boas práticas aplicadas

- Separação de responsabilidades (automation, scripts, api)
- Configuração via `.env`
- Docker + Docker Compose
- SQLAlchemy ORM
- API com rotas de listagem e exclusão de registros

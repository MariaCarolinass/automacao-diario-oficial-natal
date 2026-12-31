# Automação Diário Oficial de Natal

Automação para registrar publicações do Diário Oficial de Natal (RN) e consultar seus metadados pela API. A evolução para extração de texto, busca e avaliação está no [backlog](docs/implementation-status.md).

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
│   └── run.py           # Script de automação e coleta de PDFs
├── automation/
│   ├── __init__.py
│   ├── dom_scraper.py        # Carregar site e selecionar informações de PDFs
│   ├── driver_manager.py     # Configuração Selenium/Firefox
│   ├── pdf_handler.py        # Utilitário legado de download de PDFs
│   └── utils.py              # Utilitários
├── config/
│   └── settings.py      # Configurações do projeto
├── downloads/           # Diretório para downloads temporários
├── screenshot/          # Imagens de captura de tela
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env
```

## Funcionalidades

1. **Automação DOM**
   - Seleciona mês e ano do DOM de Natal e percorre as páginas de resultados.
   - Registra título, URL oficial, mês e ano em PostgreSQL, sem transferir os PDFs. A coluna legada `uploaded_at` indica a data de registro para essas linhas.

2. **API FastAPI**
   - Rota principal `/` lista os registros disponíveis.
   - Rota `/files/` permite:
     - Listar todos os arquivos.
     - Filtrar por **mês** e **ano**.
   - Rota `DELETE /files/` para remover registros do banco por mês/ano.

3. **Banco de Dados PostgreSQL**
   - Armazena registros dos PDFs coletados.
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
```bash
uvicorn api.main:app --reload
```
Acesse no navegador: `http://localhost:8000/`

### 2. Rodando a automação

Inicie a API pelo menos uma vez com o PostgreSQL disponível para criar a tabela usada pela coleta. Use um banco local e configure `DATABASE_URL` com o host acessível de onde o comando roda.

```bash
python -m scripts.run --month 7 --year 2025
```

Informe os dois parâmetros juntos ou execute `python -m scripts.run` para usar o mês anterior no fuso de Natal. A execução retorna código 1 em falha de coleta ou persistência e código 2 para argumentos inválidos. Uma página explicitamente vazia encerra com zero registros. A CLI elimina links repetidos dentro de uma execução. Reexecuções ainda podem inserir duplicatas no banco.

Os seletores e a paginação foram exercitados em uma fixture local. A validação no portal oficial segue pendente após HTTP 403 durante a sondagem da DOM-01. Consulte as condições de acesso antes de rodar a coleta.

### Testes locais

Com as dependências, Firefox e Geckodriver instalados, execute `python -m unittest discover -s tests -v`. A suíte usa uma página sintética e pode rodar sem acesso ao portal.

## Docker

### 1. Build e Up
```bash
docker-compose --env-file .env build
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
- **Requests** – Dependência do utilitário legado de download.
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

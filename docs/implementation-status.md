# Status de implementação

Diagnóstico de 31 de dezembro de 2026 sobre a branch `main`, commit `d3a0517`, com alteração prévia em `.gitignore` preservada. Backlog baseado no [plano local](../plan/PLANO_DE_EXECUCAO.md). Veja [arquitetura, riscos e propostas para DOM-02 e DOM-03](architecture.md).

## Backlog e critérios de aceite

| ID | Prioridade | Depende de | Aceite verificável | Status real |
|---|---|---|---|---|
| DOM-01 | P0 | — | Código e configuração inventariados, tentativa de inicialização e testes registrada, riscos e decisão inicial documentados, aceite das tarefas seguintes definido. | Concluída para o escopo de diagnóstico. Cobertura do portal segue pendente. |
| DOM-02 | P0 | 01 | CLI aceita período válido, confirma seleção e percorre páginas. Persiste URL oficial, sem etapa de upload. Fixtures distinguem resultado, vazio e falha, com saída e fechamento de recursos verificados. | Implementada e validada localmente. Seletores e paginação do portal real aguardam validação. |
| DOM-03 | P0 | 01 | Migrações preservam dados legados. Mesma edição permanece única sob reexecução e concorrência. PDF válido é promovido ao volume e erro de download é registrado e recuperável. | Implementada e validada localmente. Transferências do portal real aguardam validação. |
| DOM-04 | P0 | 02, 03 | PDF inválido gera falha identificável. Páginas extraídas ficam rastreáveis, documentos sem texto ficam em `needs_ocr` e segmentos possuem IDs determinísticos. | Implementada e validada com PDFs sintéticos e PostgreSQL descartável. Validação em corpus oficial pendente. |
| DOM-05 | P0 | 04 | Elasticsearch e cliente com versões registradas. Mapping com analisador testado e indexação/reindexação comprovadas, incluindo alias, falhas parciais e remoção de segmentos obsoletos. | Pendente. |
| DOM-06 | P0 | 05 | Baseline explícito e BM25 recuperam e ranqueiam documentos rastreáveis, com página, fonte e exemplos reproduzíveis. | Pendente. |
| DOM-07 | P0 | 06 | API versionada com schemas, filtros, paginação, limites e erros testados. Swagger atualizado e ausência de exclusão anônima verificada. | Pendente. A API legada lista e exclui registros. |
| DOM-08 | P0 | 05 | Manifesto do corpus com IDs e hashes, splits documentados e qrels validados por pessoas com evidência. Cobertura e itens não julgados identificados. | Pendente. |
| DOM-09 | P0 | 06, 08 | Métricas testadas e benchmark lexical executável no snapshot, com resultados por consulta e agregados, versões e condições de latência registradas. | Pendente. |
| DOM-10 | P1 | 05 | Busca vetorial funcional, com modelo, licença, dimensão, normalização, parâmetros e tempo de embedding documentados. | Pendente. |
| DOM-11 | P1 | 09, 10 | RRF e agrupamento por documento testados com filtros consistentes. Comparação reproduzível com as estratégias individuais. | Pendente. |
| DOM-12 | P1 | 11 | Relatório traz métricas medidas no teste congelado, latência, análise de erros por consulta e limitações. | Pendente. |
| DOM-13 | P1 | 07, 12 | Explorer e Search Lab navegáveis, responsivos, com fonte e página, estados de interface e comparação baseada em dados reais. | Pendente. |
| DOM-14 | P1 | Transversal | Fixtures controladas, lint e testes relevantes em CI, instruções verificadas e release preparado para revisão. | Pendente. Há uma suíte local da DOM-02. O workflow de CI ainda não existe. |
| DOM-15 | P2 | 03, 07 | Data Explorer exibe contagens, falhas, período coberto e última atualização a partir de dados reais. | Pendente. |
| DOM-16 | P2 | 04, 05 | Worker usa fila durável, confirma após persistência/indexação e trata reentrega sem duplicar efeitos. Reconciliação de pendências demonstrada. | Pendente. |
| DOM-17 | P2 | 16, 07 | Retries limitados, DLQ e logs/métricas permitem diagnosticar recuperação. Carga executada em ambiente próprio com cenário e resultados medidos. | Pendente. |
| DOM-18 | P1/P2 | 12–14, com 15–17 opcionais | Demo local reproduzível ou deploy seguro documentado, screenshots de execução e artigo técnico com resultados e limites reais. | Pendente. A captura legada mostra o fluxo anterior. |

Os gates A (MVP técnico), B (portfólio) e C (maturidade) permanecem pendentes. A DOM-01 fornece evidência parcial do Gate A sobre inicialização local. O roteiro de 21 dias cita fixtures no primeiro dia. A primeira fixture do scraper fica na DOM-02, junto do contrato parametrizado que ela deve reproduzir.

## Verificações da DOM-01

- A leitura de `README.md`, do plano e das implementações revelou divergências em `GET /` e no uso de `DOWNLOAD_DIR`. Python do host em 3.12.3, sem Python 3.11 nativo encontrado. Docker cliente e servidor em 29.5.2 e Compose em 5.1.4. O wrapper `psql` informou ausência de cliente PostgreSQL instalado.
- `rtk proxy docker compose config --quiet` falhou por ausência de `.env` e avisou que `version` está obsoleto. `rtk proxy docker build -t dom01-diagnostic:local .` concluiu, incluindo a instalação de `requirements.txt`. `rtk proxy docker pull postgres:15` concluiu.
- Inventário com `rtk proxy rg --files --hidden --no-ignore` e padrões de testes e configuração sem achados. `rtk proxy python3 -B -m unittest discover -v` encontrou 0 testes e saiu com código 5. A análise sintática com `ast.parse` leu 12 arquivos Python. Nenhuma suíte automatizada ou lint executado.
- Duas sondagens com `rtk proxy curl` na página inicial do portal, com timeout e tamanho máximo. A URL configurada retornou HTTP 301 e, seguindo o redirecionamento para `https://natal.rn.gov.br/dom`, recebeu-se HTTP 403. A resposta foi apenas HTML. Seletores, filtros, paginação, URLs dos PDFs e condições de reutilização seguem sem validação. Nenhum download de PDF ou upload foi realizado.
- A API iniciou com Uvicorn no contêiner, Python 3.11.18 e PostgreSQL 15.20 descartável em `tmpfs`. As rotas `GET /`, `GET /files/` e `GET /files/?month=7&year=2025` responderam 200 com `[]`. `GET /openapi.json` respondeu 200 e anunciou `DELETE /files/`, que não foi chamado. O teste com banco vazio verifica conexão e resposta HTTP. Filtros com dados, migração legada e concorrência ficam sem validação.
- Dentro da imagem, `python -m pip check` informou dependências consistentes. O `DriverManager` abriu e fechou uma página `data:` em Firefox headless 153.9.0esr com Geckodriver 0.34.0. Houve aviso de sandbox do Firefox e falhas nas tentativas de consulta de versões e telemetria do Selenium Manager no ambiente sem saída externa. O carregamento local passou.

### Como foi feita a verificação em contêineres

1. A imagem da API veio do Dockerfile original. O comando `rtk proxy docker run --rm -d --name "$db" --network none -e POSTGRES_USER=dom01 -e POSTGRES_PASSWORD=dom01-local-only -e POSTGRES_DB=dom01 --tmpfs /var/lib/postgresql/data postgres:15` iniciou o banco. A prontidão foi conferida com `rtk proxy docker exec "$db" pg_isready -h 127.0.0.1 -U dom01 -d dom01` antes de iniciar a API. As variáveis `db` e `api` continham nomes exclusivos para esta execução.
2. A API foi iniciada com `rtk proxy docker run --rm -d --name "$api" --network "container:$db" -e DATABASE_URL=postgresql+psycopg2://dom01:dom01-local-only@127.0.0.1:5432/dom01 dom01-diagnostic:local`, usando o comando padrão da imagem e sem publicar portas.
3. As verificações HTTP e do navegador foram executadas via `rtk proxy docker exec -i "$api" python -B -`, com scripts fornecidos por entrada padrão. A primeira usou `urllib.request` para conferir status e JSON. A segunda criou um `DriverManager` com diretório temporário e conferiu o título de uma página HTML inline. As versões foram consultadas com `postgres --version`, `python --version`, `firefox --version` e `geckodriver --version` via `docker exec`.
4. Os contêineres descartáveis foram encerrados com `rtk proxy docker stop "$api" "$db"`. A imagem de diagnóstico fica disponível localmente. A inicialização pelo Compose original e pelo Python nativo do host fica sem validação.

## Próximos passos

Confirmar as condições de acesso antes de validar seleção, paginação, download e extração com uma amostra do portal. Na DOM-05, criar mapping e índice versionado no Elasticsearch e validar a indexação dos segmentos persistidos, inclusive substituição de segmentos obsoletos.

## Verificações da DOM-02

- A suíte `python -B -m unittest discover -s tests -v` passou com 11 testes em um contêiner da imagem de diagnóstico, com o checkout montado somente para leitura e `--network none`. A fixture Selenium cobre seleção, paginação, links oficiais, duplicatas no lote, resultado vazio, busca travada, período divergente e página repetida. Os testes da CLI cobrem validação de argumentos, virada de ano, fechamento do navegador e códigos de saída.
- Em PostgreSQL 15 descartável, a CLI com descoberta substituída por metadados sintéticos inseriu título, período e URL oficial. A tentativa de inserir um lote com título nulo apresentou erro e preservou a contagem inicial, confirmando o rollback.
- O portal oficial não foi consultado nesta etapa. O contrato dos seletores para vazio e paginação foi verificado apenas na fixture. A garantia de unicidade entre execuções continua na DOM-03.

## Verificações da DOM-03

- A imagem `dom03-diagnostic:local` foi construída com `rtk proxy docker build -t dom03-diagnostic:local .`.
- A suíte `python -B -m unittest discover -s tests -v` passou com 21 testes em Docker, com Firefox, respostas HTTP simuladas e PostgreSQL 15 em `tmpfs`, sem saída para o portal. Exercitou migração de legado, unicidade sob concorrência, persistência do histórico, PDFs inválidos, limites, reexecução, refresh condicional e bloqueio de origem externa. `python -m pip check` confirmou a consistência das dependências instaladas.
- `python -B -m alembic upgrade head` aplicou a migração a um banco vazio. `python -B -m alembic check` confirmou a correspondência entre esquema e modelos.
- O ensaio usou registros legados sintéticos. Nenhum banco persistente foi migrado, nenhum PDF real foi baixado e nenhum upload foi feito.

## Verificações da DOM-04

- `rtk proxy docker build -t dom04-diagnostic:local .` concluiu com a versão fixada do pypdf em Python 3.11.
- `python -B -m unittest discover -s tests -v` passou com 29 testes, usando PDFs sintéticos, Firefox e PostgreSQL 15 em Docker sem acesso ao portal. A suíte verificou preservação de texto em português e da numeração das páginas, sobreposição das janelas, falhas de leitura e integridade, classificação para OCR, IDs de segmentos estáveis e invalidação ao mudar o PDF.
- `python -B -m alembic upgrade head` aplicou as migrações em banco vazio e `python -B -m alembic check` confirmou a correspondência entre esquema e modelos. Um teste também aplicou a segunda migração a um banco na revisão da DOM-03 e processou o registro existente pela CLI.
- O processamento foi validado apenas com amostras sintéticas. OCR e indexação permanecem fora da DOM-04.

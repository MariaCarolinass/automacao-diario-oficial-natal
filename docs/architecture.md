# Arquitetura do DOM Explorer

## Estado após DOM-04

A extração pode ser executada sem consultar o portal com `python -m scripts.process --month 7 --year 2025`. Ela reutiliza o volume e o cadastro da ingestão. O extrator confere tamanho e SHA-256 do arquivo registrado, lê as páginas com pypdf e preserva a numeração de origem a partir de 1. A escolha do [pypdf 7.4.2](https://pypi.org/project/pypdf/7.4.2/) mantém a extração em Python, com suporte declarado a Python 3.11 e licença BSD-3-Clause.

`document_pages` guarda texto Unicode normalizado por página e estado `extracted` ou `needs_ocr`. `document_chunks` guarda segmentos dentro de uma única página. Páginas longas usam janelas de até 350 unidades separadas por espaço, com sobreposição de 40. O ID combina documento, hash do PDF, versão de processamento, página e posição do segmento. A fonte oficial pode ser recuperada pelo ID do documento.

O estado de extração é independente do estado de download. PDF inválido, armazenamento indisponível, divergência de checksum e documento criptografado são falhas registradas em `extraction_error`. Um PDF sem páginas de texto fica em `needs_ocr`. Em um PDF misto, as páginas com texto ficam disponíveis para busca futura e as páginas vazias preservam sua marcação. A implementação limita o arquivo a 50 MiB e rejeita documentos acima de 1.000 páginas, 200 mil caracteres extraídos por página ou 5 milhões por documento. A extração roda como CLI local e a cobertura do corpus real permanece desconhecida.

Páginas e segmentos são gravados em uma transação por documento. Uma nova versão do PDF invalida os derivados antigos na transação que atualiza o registro. Reexecutar o processamento preserva a identidade dos segmentos e pula resultados da versão atual. A indexação desses segmentos fica na DOM-05.

## Estado após DOM-03

O PostgreSQL adota a tabela `dom_files` existente via Alembic. A URL oficial confirmada é a identidade de negócio desta fase, com restrição única em `source_url`. A descoberta registra metadados primeiro e reutiliza a linha em novos lotes. Se o legado já contém uma URL oficial repetida, a migração escolhe a linha de menor ID para representá-la e preserva todas as demais linhas e suas URLs. Links de uploads externos continuam legados. Nenhum identificador de edição confirmado está disponível no scraper.

A ingestão usa uma transação com bloqueio por documento durante o download para impedir que dois processos baixem a mesma edição na primeira coleta. O volume de `DOWNLOAD_DIR` recebe arquivos identificados por ID e SHA-256. O download limita tamanho e tempo, valida origem a cada salto e confere tipo, assinatura, tamanho e marcador final de PDF. Depois de escrever e sincronizar um temporário no mesmo diretório, promove o arquivo atomicamente e grava a chave, hash, tamanho e data de coleta no banco. A validação estrutural e a extração de páginas ficam na DOM-04.

Os estados de documento desta fase são `legacy`, `discovered`, `downloaded` e `failed`. Uma nova execução verifica o tamanho e o hash dos arquivos existentes, recupera ausentes e tenta novamente falhas. Com `--refresh`, envia validadores HTTP quando disponíveis. A execução registra contadores, status e erro resumido em `ingestion_runs`. A checagem do portal real continua pendente. O cliente espaça requisições e interrompe o lote quando recebe 403, 429 ou 503.

Uma interrupção abrupta pode deixar uma execução histórica com status `running` e um temporário ou arquivo promovido sem referência. Uma nova execução retoma pelo estado do documento e reaproveita a mesma chave quando o conteúdo coincide. Histórico antigo de arquivos e sobras permanecem no volume até uma política explícita de retenção.

## Estado após DOM-02

`python -m scripts.run` → Selenium/Firefox → resultados paginados → URL oficial e metadados → PostgreSQL → FastAPI.

A CLI aceita mês e ano, usa por padrão o mês anterior em Natal, confirma a seleção após mudança dos resultados e persiste um lote em uma transação. A coleta aceita links HTTPS de PDF dos dois endereços do portal e deduplica URLs dentro do lote. O período vem dos controles do portal. A etapa de upload foi removida e a CLI não baixa PDFs. O campo legado `uploaded_at` continua com o mesmo nome e marca a data de registro. O esquema, a API e o tratamento de registros legados continuam no backlog. Os seletores e o contrato de atualização/paginação foram testados contra HTML sintético, com validação no portal pendente.

## Estado no diagnóstico DOM-01

`python -m scripts.run` → Selenium/Firefox → portal municipal → PDFs em `./downloads` → hospedagem temporária → PostgreSQL → FastAPI.

| Camada | Comportamento observado no código |
|---|---|
| Execução e configuração | [`scripts/run.py`](../scripts/run.py) usa o mês anterior pelo relógio local. [`config/settings.py`](../config/settings.py) carrega `.env` e fornece `DATABASE_URL`. O `DriverManager` recebe o próprio diretório padrão, de modo que `DOWNLOAD_DIR` do ambiente é ignorado pelo fluxo. |
| Descoberta | [`dom_scraper.py`](../automation/dom_scraper.py) procura seletores específicos do portal, solicita 100 linhas, lê links PDF visíveis e elimina URLs repetidas em memória. [`utils.py`](../automation/utils.py) aceita título vazio ou qualquer ocorrência do número do mês ou ano. O nome do mês é comparado sem normalizar sua caixa. |
| Transferência | [`pdf_handler.py`](../automation/pdf_handler.py) clica no elemento Selenium e procura novos arquivos no diretório. Requests só baixa quando o item vem sem elemento, e o scraper atual sempre fornece um. Depois, o handler tenta `tmpfiles.org`, `0x0.st` e `file.io`. |
| Persistência | SQLAlchemy e psycopg2 usam PostgreSQL. [`models.py`](../api/models.py) define `dom_files` com ID, título, URL do upload, mês, ano e data de upload. [`crud.py`](../api/crud.py) faz commit por registro. A API chama `create_all` na importação. A CLI pressupõe que a tabela já existe. |
| API | [`main.py`](../api/main.py) atende `GET /` e `GET /files/` com listagens completas, ordenadas pela data de upload. `GET /files/` e `DELETE /files/` aceitam mês e ano opcionais. FastAPI fornece OpenAPI e Swagger. A descrição da rota raiz no README diverge do retorno observado no código. |
| Distribuição | [`requirements.txt`](../requirements.txt) fixa FastAPI 0.116.1, SQLAlchemy 2.0.43, psycopg2-binary 2.9.10, Selenium 4.35.0, Requests 2.32.5, python-dotenv 1.1.1 e Uvicorn 0.35.0. O Dockerfile usa Python 3.11, Firefox ESR e Geckodriver 0.34.0. O Compose usa PostgreSQL 15 e volume para o banco. |

## Riscos e encaminhamento

| Risco | Evidência e efeito | Encaminhamento |
|---|---|---|
| Duplicação e proveniência | A deduplicação vive só na descoberta corrente. Cada reexecução pode gerar nova URL de upload e inserir outra linha. O banco guarda apenas a URL temporária, que pode expirar ou devolver uma página intermediária. | DOM-02 preserva a URL oficial. DOM-03 impõe identidade estável no banco e preserva registros legados. |
| Seleção incorreta ou incompleta | Falhas de seleção são apenas registradas, e a coleta pode continuar com a página anterior. Esperar qualquer item não prova que o filtro foi aplicado. Há risco de omitir páginas ou aceitar títulos de outro período. O relógio do host também pode divergir da data local de Natal na virada do mês. | DOM-02 valida período e estado da página, distingue vazio de erro e cobre paginação, inclusive fim de dezembro/janeiro. |
| Arquivo incorreto ou parcial | A busca inicial usa `dom_*.pdf`, mas os nomes gerados começam com `DOM_`. Um PDF antigo pode ser registrado como novo. A presença de qualquer `.part` interfere na espera. O fallback HTTP não valida assinatura nem limita tamanho. | DOM-03 isola downloads por execução e valida resposta, conteúdo e tamanho antes de promover o arquivo. |
| Falha silenciosa e estado parcial | O runner ignora o retorno do acesso ao portal, captura a exceção externa sem propagá-la e fecha sessão e driver só no caminho normal. Um upload pode ocorrer sem commit, e um lote parcialmente processado pode terminar com mensagem de sucesso. | DOM-02 dá saída coerente e fecha recursos. DOM-03 registra estados, falhas e recuperação após interrupção. |
| Operação destrutiva exposta | O DELETE não exige autenticação. Filtros omitidos ou ambos iguais a zero podem resultar em exclusão de toda a tabela. A listagem sem paginação cresce junto com o corpus. | DOM-07 retira a exclusão da superfície pública e define validação e limites. Até lá, execute a API apenas em ambiente isolado. |
| Configuração e exposição | Há credenciais padrão no código/README e portas do Compose publicadas sem bind a loopback. O build usa `COPY . .` sem `.dockerignore`, podendo incluir `.env`, metadados Git e dados locais. A CLI faz upload a terceiros por padrão e registra URLs. | Use credenciais descartáveis e isolamento para diagnóstico. Corrija distribuição e configuração nas entregas correspondentes e retire uploads em DOM-02. |
| Compatibilidade e inicialização | O Compose requer `.env` e `depends_on` sem healthcheck não garante que o banco esteja pronto quando a API importa os modelos. A imagem fixa Geckodriver Linux x86_64 e instala Firefox ESR sem versão exata. O Firefox já roda headless, embora a imagem instale Xvfb e declare `DISPLAY`. | Confirme a matriz Python, navegador, driver e plataforma nos ambientes alvo. Evite depender da criação de esquema no startup ao introduzir migrações. |
| Conteúdo e privacidade | Os PDFs podem conter dados pessoais, texto ausente ou conteúdo inadequado para exposição. Faltam limites de disco e política de retenção para as cópias locais. | Antes de ampliar o corpus ou publicar a busca, documente acesso, finalidade, retenção e cobertura. Use amostras seguras e marque documentos sem texto para tratamento posterior. |

## Arquitetura proposta no plano

```mermaid
flowchart LR
    Portal[Portal de Natal] --> CLI[CLI de ingestão]
    CLI --> DB[(PostgreSQL)]
    CLI --> PDF[(Volume de PDFs)]
    DB --> Proc[Extração e segmentação]
    PDF --> Proc
    Proc --> ES[(Elasticsearch)]
    DB --> API[FastAPI]
    ES --> API
    API --> UI[Explorer e Search Lab]
    API --> Eval[Avaliação reproduzível]
    Fila[RabbitMQ e workers · P2] -.-> Proc
```

### Decisão inicial do projeto

Manter um monólito modular, com ingestão síncrona via CLI e PostgreSQL como fonte de verdade para identidade, metadados, estados e histórico. Guardar PDFs em volume local e preservar o link oficial para consulta pública. Manter Elasticsearch como índice derivado, reconstruível a partir dos documentos e do processamento persistido. Isso permite reexecutar coleta, processamento e indexação por etapas. A implementação continua vinculada às tarefas do [backlog](implementation-status.md).

Usar IDs determinísticos nos segmentos, registrar páginas e versões e promover aliases de índice após validação. Começar por baseline e BM25, avaliar em snapshot fixo com julgamentos humanos e depois comparar embeddings multilíngues e fusão RRF. Verificar versões e licenças antes de escolher extrator, modelo ou APIs nativas do Elasticsearch. Interface e mensageria entram conforme as prioridades do plano.

## Mudanças mínimas propostas

### DOM-02 — Descoberta e URL oficial (proposta inicial)

1. Parametrizar `scripts/run.py` com `--year` e `--month` validados em conjunto e manter o mês anterior como padrão, pelo fuso de Natal. Adiar intervalos e modo incremental até a base de identidade e estados estar disponível.
2. Reaproveitar `DomScraper` para validar atualização do período, distinguir vazio de falha, avançar páginas e retornar título, período e link oficial absoluto de origem validada. Usar Selenium para o adaptador atual e decidir sobre acesso direto somente com uma amostra autorizada ou evidência de acesso permitido.
3. Parar no registro de metadados e da URL oficial pela coluna `url` atual enquanto o contrato legado estiver em uso. Retirar a chamada de upload e de download da CLI nesta etapa. Encerrar recursos em caso de falha e emitir resumo com código de saída coerente. Cobrir com fixture local contendo período, vazio, erro e múltiplas páginas. A garantia de unicidade concorrente pertence à DOM-03.

### DOM-03 — Identidade, estados e armazenamento (proposta inicial)

1. Introduzir migrações aditivas para `dom_files` e o histórico de execuções. Preservar IDs, registros e contratos de leitura legados. Manter URLs antigas no campo legado e preencher a origem apenas quando confirmada. Antes de impor unicidade, diagnosticar colisões de URLs oficiais já conhecidas e resolver com evidência e sem apagar linhas.
2. Aplicar upsert transacional com restrição única sobre identidade confirmada, preferindo ID estável da edição quando disponível e URL oficial normalizada nos demais casos. Definir como reconciliar a descoberta posterior de um ID para uma URL já conhecida. Preservar parâmetros oficiais que carregam identidade. Guardar SHA-256, tamanho, chave de armazenamento e estado; o hash detecta alteração de conteúdo sem fundir edições diferentes.
3. Usar `DOWNLOAD_DIR` configurado, em volume local. Baixar somente itens novos ou preparados para atualização, com limites, validação de origem e redirecionamento, status, tipo, assinatura e tamanho. Usar temporário no mesmo volume e rename atômico. Registrar falhas e reconciliar arquivo e estado após interrupção. Validar migração, reexecução concorrente, PDF inválido e retry com fixtures e banco descartável. Deixar extração e chunking para DOM-04.

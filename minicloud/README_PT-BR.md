# MiniCloud – Demonstração prática do MinIO

Uma pequena aplicação de armazenamento em nuvem, com interface em inglês, para uma apresentação sobre backends, bancos de dados e armazenamento de objetos (Object Storage). Não é necessário realizar comparações de desempenho nem criar contas em serviços externos de nuvem.

[English version](README.md)

## 1. Como começar (Windows, macOS ou Linux)

**Requisitos:** Docker Desktop com o mecanismo do Docker em execução, ou Docker Engine com Compose v2. É necessário ter acesso à internet para a primeira compilação. Depois disso, a demonstração pode funcionar offline com as imagens já construídas. A compilação do MinIO exige consideravelmente mais recursos do que o backend em Python. Recomenda-se ter pelo menos 8 GB de memória RAM no computador e aproximadamente 10 GB de espaço livre em disco.

1. Extraia o arquivo ZIP e abra a pasta `minicloud`.
2. Abra um terminal nessa pasta (onde está o arquivo `compose.yaml`).
3. Execute:

```sh
docker compose up --build -d
```

4. Execute `docker compose ps` para verificar se os três serviços estão com o status `healthy`. Em seguida, abra `http://localhost:8080` no navegador.

Na primeira execução, o MinIO é compilado a partir de uma versão específica do código-fonte oficial da Community Edition. As antigas imagens oficiais de contêiner da edição comunitária não são mais disponibilizadas regularmente, por isso a compilação inicial pode demorar mais. Não é necessário instalar Python, PostgreSQL ou Go diretamente no computador.

### Endereços para acessar pelo navegador

| Serviço | Endereço | Acesso |
|---|---|---|
| MiniCloud | http://localhost:8080 | Sem login (demonstração local) |
| Visão técnica (Technical View) | http://localhost:8080/technical | Sem login |
| Navegador de objetos do MinIO | http://localhost:9001 | Usuário `demo-admin`, senha `demo-minio-password` |
| API S3 do MinIO | http://localhost:9000 | Utilizada pela aplicação |
| Status dos serviços | http://localhost:8080/health | Verificação de funcionamento em JSON |

O PostgreSQL só pode ser acessado dentro da rede do Docker. As três portas publicadas estão vinculadas ao endereço 127.0.0.1. A demonstração foi desenvolvida para uso no próprio computador, não para hospedagem pública.

## 2. Demonstração ao vivo (aproximadamente 5 minutos)

**Preparação:** Compile, inicie e teste o projeto antes da apresentação. Há arquivos de exemplo na pasta `examples`. Você também pode usar qualquer PDF ou imagem. No dia da apresentação, se possível, inicie os contêineres usando as imagens existentes, sem recompilar:

```sh
docker compose up -d --no-build
```

1. **Abra a MiniCloud:** Mostre a página “My files” (Meus arquivos) e o armazenamento inicialmente vazio. Explique que o navegador se comunica com um backend em Python conectado a dois sistemas de armazenamento.
2. **Envie um arquivo:** Selecione `examples/sample.txt` e clique em “Upload” (Enviar). O arquivo aparecerá na tabela.
3. **Abra a visão técnica:** Mostre o registro no PostgreSQL e o objeto no MinIO. Ambos possuem a mesma chave de objeto (object key). O banco SQL contém apenas os metadados; o conteúdo do arquivo está armazenado no bucket do MinIO.
4. **Mostre o MinIO separadamente:** Abra o console do MinIO e faça login. No bucket `cloud-files`, localize o objeto com o prefixo UUID. Esse é o arquivo propriamente dito. Não o exclua diretamente pelo console, pois o backend ficaria com um registro apontando para um objeto inexistente.
5. **Teste o download:** Volte à página “My files” e clique em “Download” (Baixar). O arquivo original deverá ser baixado sem alterações.
6. **Opcional – Compartilhe:** Clique em “Share” (Compartilhar) para gerar uma URL assinada pelo MinIO. Clique imediatamente em “Test download” (Testar download). Após 60 segundos, abra novamente o mesmo link: o MinIO deverá recusar a nova solicitação de download. O bucket permanece privado. O link só funciona no seu computador local.
7. **Exclua o arquivo:** Clique em “Delete” (Excluir) na MiniCloud e volte à visão técnica. Tanto o registro SQL quanto o objeto deverão ter sido removidos.

**Mensagem principal:** O PostgreSQL armazena as informações sobre quais arquivos existem e onde estão localizados. O MinIO armazena os arquivos propriamente ditos.

## 3. Arquitetura

```text
               Navegador (HTML/CSS/JavaScript)
                           |
                          HTTP
                           |
                     Python / Flask
                   /            \
              SQL /              \ API S3 (SDK do MinIO)
                 /                \
          PostgreSQL              MinIO
          tabela files            bucket cloud-files
          - ID / nome             - Conteúdo do arquivo
          - Tamanho / data        - Chave do objeto
          - Chave do objeto       - Metadados do objeto
```

**Upload (envio):** O backend gera um UUID e o utiliza para criar uma chave de objeto exclusiva, como `uuid/sample.txt`. Envia os bytes do arquivo ao MinIO por meio da API S3 e, em seguida, insere um registro de metadados no PostgreSQL.

**Download:** O UUID presente na solicitação HTTP identifica um registro SQL. O backend lê sua chave de objeto, recupera o arquivo usando `get_object()` e o retorna ao navegador para download.

**Compartilhamento:** O backend utiliza o SDK S3 para assinar uma URL de download de um objeto específico. A URL contém um prazo de validade e uma assinatura. O navegador pode recuperar o arquivo diretamente do MinIO, sem precisar entrar em contato novamente com o backend.

**Exclusão:** O backend primeiro exclui o objeto e depois remove os metadados. Uma transação SQL protege a operação no banco de dados, mas os dois sistemas de armazenamento não compartilham a mesma transação. Falhas podem causar inconsistências, que a visão técnica detecta comparando as chaves dos objetos.

## 4. Entendendo o código

```text
minicloud/
├── compose.yaml              # Inicia os três serviços, volumes e portas
├── minio/Dockerfile          # Compila o MinIO a partir de uma versão específica
├── backend/
│   ├── Dockerfile            # Contêiner Python
│   ├── requirements.txt      # Bibliotecas Python
│   ├── app.py                # Rotas, operações SQL e SDK do MinIO
│   ├── schema.sql            # Tabela do banco de dados
│   ├── templates/            # Interface web (Jinja/HTML)
│   └── static/               # CSS e JavaScript
├── examples/                 # Arquivos de exemplo para upload
├── tests/smoke_test.py        # Teste opcional de ponta a ponta
├── README.md                 # Guia em inglês
└── README_PT-BR.md           # Este guia em português
```

Para a apresentação, concentre-se nas funções `upload()`, `download()`, `delete()` e `technique()` do arquivo `backend/app.py`. As chamadas mais importantes são `storage.put_object()`, `storage.get_object()`, `storage.remove_object()` e os comandos SQL. O esquema do banco de dados em `schema.sql` foi intencionalmente criado sem uma coluna para o conteúdo binário dos arquivos.

### Consultar o PostgreSQL separadamente (opcional)

```sh
docker compose exec postgres psql -U cloud -d minicloud -c "SELECT original_name, object_key, size_bytes FROM files;"
```

### Rotas HTTP

| Método | Caminho | Finalidade |
|---|---|---|
| GET | `/` | Interface da nuvem e lista de arquivos |
| POST | `/upload` | Armazenar um arquivo |
| GET | `/download/<uuid>` | Recuperar um arquivo |
| GET | `/share/<uuid>` | Gerar um link assinado |
| POST | `/delete/<uuid>` | Excluir o objeto e o registro SQL |
| GET | `/technical` | Inspecionar os dois sistemas de armazenamento |
| GET | `/health` | Verificar se os dois serviços estão disponíveis |

A rota original `/technik` continua disponível por motivos de compatibilidade.

## 5. Como testar e encerrar a aplicação

Opcional: se o Python 3 estiver instalado no computador, execute o teste incluído após iniciar os serviços. Ele verifica o funcionamento dos serviços, o upload, o download com comparação byte a byte, a visão técnica, o download por link assinado e a exclusão. O teste cria seu próprio arquivo e o remove ao final.

```sh
python tests/smoke_test.py
```

No Windows, pode ser necessário utilizar `py tests/smoke_test.py`; no macOS/Linux, utilize `python3 tests/smoke_test.py`, se necessário.

**Encerrar (os dados armazenados são preservados):**

```sh
docker compose down
```

**Reiniciar do zero (ATENÇÃO: exclui todos os arquivos armazenados e seus metadados):**

```sh
docker compose down -v
docker compose up -d --no-build
```

### Solução de problemas

- **O Docker não está disponível:** inicie o Docker Desktop e execute `docker info`.
- **A aplicação não abre:** execute `docker compose ps` e `docker compose logs --tail=100 backend minio postgres`.
- **Uma porta já está em uso:** encerre a outra aplicação que está usando a porta 8080, 9000 ou 9001. Se alterar a porta S3, atualize também `MINIO_PUBLIC_ENDPOINT`. No caso do console, atualize `MINIO_BROWSER_REDIRECT_URL` e os links HTML.
- **A compilação do MinIO falha:** verifique a conexão com a internet, o espaço livre em disco, a memória disponível para o Docker e as mensagens da compilação. A compilação baixa o código-fonte oficial em Go e suas dependências. Se você já tiver uma imagem compatível do MinIO, poderá substituir `build: ./minio` por `image: <sua-imagem>` no Compose, usando o nome real da imagem. Ela deve suportar o comando de servidor configurado; sua verificação de funcionamento (health check) também poderá precisar de ajustes.
- **O link assinado é inválido:** gere um novo link, abra-o dentro de 60 segundos, não altere `localhost:9000` na URL e verifique o relógio do sistema.

## 6. Limitações intencionais

Esta é uma demonstração educacional para um único usuário, sem contas de usuário, gerenciamento de permissões, TLS, servidor web de produção, backups ou alta disponibilidade. Ela utiliza credenciais fixas de demonstração e permite no máximo 25 MiB por upload. Para simplificar, os arquivos são processados em memória. Não utilize a aplicação para dados sensíveis nem como um sistema de nuvem em produção. A Community Edition do MinIO foi arquivada e não recebe mais manutenção regular; use esta configuração apenas localmente para fins de aprendizado. O PostgreSQL e o MinIO utilizam volumes persistentes separados do Docker. Uma falha entre as operações SQL e S3 pode causar inconsistências. A visão técnica informa chaves de objetos ausentes ou extras, mas não as corrige automaticamente.

### Fontes e licenças

- MinIO Community Edition (AGPLv3): https://github.com/minio/minio – a compilação no Docker utiliza a versão oficial específica `RELEASE.2025-10-15T17-29-55Z`, e não uma versão modificada do MinIO. O código-fonte e a licença estão disponíveis nesse repositório.
- SDK do MinIO para Python: https://github.com/minio/minio-py
- PostgreSQL: https://www.postgresql.org/docs/
- Flask: https://flask.palletsprojects.com/

O ZIP contém todo o código-fonte da aplicação e a configuração de compilação, mas não inclui imagens de contêiner pré-compiladas nem binários de terceiros.

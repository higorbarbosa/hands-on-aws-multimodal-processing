# Hands-on | Processamento multimodal com Amazon Transcribe, Amazon Textract e Amazon Bedrock

[English](README.md) · **MediaPilot** · AIP-C01 · Skill 1.3.2

Uma ligação registra o que o cliente contou. Uma foto mostra o que a câmera conseguiu captar. Quando um assistente de IA reúne as duas informações em um parágrafo, como saber de onde veio cada afirmação?

Vamos acompanhar quatro arquivos pelo console da AWS e conferir as evidências antes de ler o resumo. No caminho, você vai ver como uma resposta pode citar as duas fontes corretamente e ainda assim chegar à conclusão errada.

## Conhecendo o MediaPilot

O MediaPilot é um fluxo de apoio a quem analisa sinistros de automóveis. Um motorista ligou para a seguradora porque o para-choque amassou. Depois enviou uma foto e um orçamento. A equipe já tem os dados da apólice em uma planilha. Será que o analista precisa pedir outra foto antes de conferir o orçamento?

[Abra a foto](samples/vehicle-damage.png) e [ouça a primeira ligação](samples/customer-call.mp3). O cliente menciona a traseira. Na [segunda gravação](samples/conflict.mp3), ele fala da dianteira. Vamos manter a mesma foto. Todos os dados são fictícios, inclusive as duas vozes sintetizadas em português brasileiro. A decisão sobre cobertura e pagamento continua com a equipe.

## Arquitetura e fluxo de evidências

![Cada execução reúne as evidências de um caso e salva um relatório para revisão humana.](architecture/1-pt.png)

*Cada execução reúne as evidências de um caso e salva um relatório para revisão humana.*

1. O S3 guarda os arquivos de origem em `incoming/`.
2. Você inicia uma execução Standard manualmente. O upload sozinho não dispara o fluxo.
3. O Step Functions chama a mesma função Lambda com uma ação diferente para cada fonte.
4. Quando os ramos terminam, a função recebe os resultados juntos. Na segunda versão, ela compara os locais do dano.
5. A função usa a API Converse do Bedrock para pedir ao Amazon Nova Lite uma nota para o analista.
6. A Lambda grava o JSON em `curated/`. O identificador do trabalho de transcrição dá um nome diferente a cada relatório.

<details>
<summary>Mermaid · MediaPilot</summary>

```mermaid
flowchart LR
  A[Analyst] --> F[Step Functions Standard]
  F --> P{Parallel}
  P --> T[Lambda + Transcribe]
  P --> X[Lambda + Textract]
  P --> N[Lambda + Nova Lite]
  P --> C[Lambda + CSV]
  S[S3 incoming] --> T & X & N & C
  T --> W[Wait / Poll]
  W --> R[Review]
  X & N & C --> R
  R --> L[Lambda + Nova Lite] --> O[S3 curated]
```
</details>

## Pré-requisitos

- [ ] Entre no [console AWS](https://console.aws.amazon.com/) com um usuário de laboratório. Selecione **US East (N. Virginia)**. Reserve de 45 a 75 minutos e use apenas os arquivos fornecidos.
- [ ] Confira o acesso ao CloudShell, as permissões abaixo e o perfil `us.amazon.nova-lite-v1:0` no Bedrock. Esse perfil pode processar solicitações em outras regiões dos EUA. Só prossiga se isso for permitido pela sua organização.
- [ ] Use uma conta de testes em que os nomes abaixo estejam disponíveis. O terminal do navegador já inclui Git, AWS CLI e Python. A comparação opcional instala o Pillow dentro da cópia do projeto.

**Custo estimado.** De US$ 0,20 a US$ 1 em us-east-1 para seis execuções curtas em 30/12/2026, sem considerar impostos ou créditos. São seis áudios de cerca de 24 segundos, cinco leituras de PDF de uma página incluindo a página em branco, dois testes adicionais de PDF, 12 chamadas ao modelo no fluxo e três testes de imagem. Confira os preços de [Transcribe](https://aws.amazon.com/transcribe/pricing/), [Textract](https://aws.amazon.com/textract/pricing/), [Bedrock](https://aws.amazon.com/bedrock/pricing/) e [Step Functions](https://aws.amazon.com/step-functions/pricing/). O armazenamento no S3 e nos logs pode continuar gerando cobrança.

## Conhecendo a estrutura do projeto

📂 `hands-on-aws-multimodal-processing/`

- 📄 [samples/policy.csv](samples/policy.csv) · em `samples/` ficam os quatro originais, outra ligação e um PDF em branco.
- 📄 [code/create.sh](code/create.sh) · empacota a [primeira função](code/baseline/lambda_function.py) e implanta o [fluxo](code/workflow.json).
- 📄 [code/update.sh](code/update.sh) · instala a [função revisada](code/lambda_function.py).
- 📄 [code/results.py](code/results.py) · lê os relatórios da segunda versão no S3.

☁️ Comece pelos papéis IAM e pelo bucket privado. O clone só baixa os arquivos. Os testes iniciam o processamento cobrado.

## O que você vai criar?

| Tipo | Nome | Para que serve |
|---|---|---|
| Papel IAM | MediaPilotWorker | A Lambda lê o S3, chama os serviços de IA e salva os resultados. |
| Papel IAM | MediaPilotFlow | Autoriza o Step Functions a chamar essa Lambda. |
| Grupo e política IAM | MediaPilotOperators e MediaPilotConsole | Acesso do aluno ao lab. |
| Amazon S3 | mediapilot-… | Entradas privadas, transcrições e relatórios. |
| AWS Lambda | MediaPilot | Uma função Python 3.13 para todas as ações. |
| CloudWatch Logs | /aws/lambda/MediaPilot | Logs da função com retenção de um dia. |
| Step Functions | MediaPilot | Máquina Standard com limite de seis minutos. |
| Amazon Transcribe | mediapilot-… | Um trabalho por execução. Textract e Bedrock são chamados sob demanda. |

## Passo a passo

### 1. Prepare o acesso e o bucket privado

Escolha um nome exclusivo para o bucket. Comece por `mediapilot-` e acrescente pelo menos seis letras minúsculas ou números. Use o mesmo nome em todas as etapas. Se os papéis já existirem, peça ao administrador que confira o bucket autorizado antes de reutilizá-los.

**Somente para o administrador, uma vez por ambiente.** Revise [iam_setup.py](code/iam_setup.py) e as [notas de acesso](code/README.md). No CloudShell, substitua os dois exemplos abaixo. O script cria os dois papéis e adiciona o usuário IAM existente ao novo grupo. Ele não concede administração geral do IAM. Para acesso federado, peça ao administrador que adapte a política ao seu conjunto de permissões.

```bash
curl -fsSLo mp-roles.py https://raw.githubusercontent.com/higorbarbosa/hands-on-aws-multimodal-processing/main/code/iam_setup.py
cat mp-roles.py
python3 mp-roles.py mediapilot-your-suffix YOUR_LAB_USER
```

Como aluno, abra o **CloudShell** na barra superior. Confira a região e os dois papéis. Um papel é a identidade que um serviço assume para executar uma tarefa em seu nome.

```bash
export AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_PAGER=""
export B=mediapilot-your-suffix
for r in Worker Flow; do aws iam get-role --role-name MediaPilot$r --query Role.RoleName; done
aws transcribe list-transcription-jobs --query 'length(TranscriptionJobSummaries)'
```

![Os dois nomes devem aparecer. O último número conta trabalhos de transcrição anteriores.](images/infra-console-01.png)

*Os dois nomes devem aparecer. O último número conta trabalhos de transcrição anteriores.*

Abra **S3 → General purpose buckets → Create bucket**. Escolha **General purpose → Global namespace**. Digite o nome que você escolheu. Mantenha as ACLs desativadas para controlar o acesso por políticas.

![O namespace global permite usar o nome exato previsto nos papéis.](images/infra-create-02.png)

*O namespace global permite usar o nome exato previsto nos papéis.*

Mantenha **Block all public access** marcado. Deixe o versionamento desativado neste bucket descartável. Cada relatório terá uma chave nova e o script de limpeza pressupõe que não existam versões antigas.

![O acesso público permanece bloqueado para as gravações e os documentos.](images/infra-create-03.png)

*O acesso público permanece bloqueado para as gravações e os documentos.*

Selecione **SSE-S3** e clique em **Create bucket**. No nosso teste, o bucket foi criado, mas o console avisou que não conseguiu reaplicar a criptografia padrão. Vamos conferir a configuração efetiva antes do envio.

![Com SSE-S3, o próprio S3 gerencia as chaves de criptografia.](images/infra-console-04.png)

*Com SSE-S3, o próprio S3 gerencia as chaves de criptografia.*

### 2. Confira os arquivos antes do envio

Volte ao CloudShell na mesma região. Se abriu outra sessão, exporte B e a região novamente. Procure **AES256** e quatro valores **true**. Se forem diferentes, pare e confira o bucket.

```bash
echo "$B"
aws s3api get-bucket-encryption --bucket "$B"
aws s3api get-public-access-block --bucket "$B"
```

Baixe o projeto na sua pasta pessoal. A partir daqui, rode os comandos na raiz do repositório.

```bash
cd ~
git clone --depth 1 https://github.com/higorbarbosa/hands-on-aws-multimodal-processing.git
cd hands-on-aws-multimodal-processing
ls -lh samples
ls code
```

![Confira dois MP3, dois PDFs, um PNG e um CSV. O repositório final também inclui os scripts revisados.](images/infra-create-05.png)

*Confira dois MP3, dois PDFs, um PNG e um CSV. O repositório final também inclui os scripts revisados.*

Abra o [orçamento](samples/repair-estimate.pdf). O para-choque custa R$ 3.200 e a pintura, R$ 1.600. Os R$ 1.500 da franquia vêm de outro arquivo. Envie somente as amostras.

```bash
aws s3 cp samples/ "s3://$B/incoming/" --recursive
aws s3 ls "s3://$B/incoming/"
cat samples/policy.csv
```

![Confira as configurações do bucket, os tamanhos e o valor da franquia.](images/infra-create-06.png)

*Confira as configurações do bucket, os tamanhos e o valor da franquia.*

Em **S3 → seu bucket → Objects → incoming/**, confira a grafia. A função procura essas chaves exatas.

![O teste de documento ausente vai procurar de propósito um sétimo arquivo que não existe.](images/infra-create-07.png)

*O teste de documento ausente vai procurar de propósito um sétimo arquivo que não existe.*

### 3. Crie e inspecione a função Lambda

Leia [create.sh](code/create.sh). Vamos usar o CloudShell para empacotar e implantar o código e a definição do fluxo da mesma forma que no guia. Não há stack do CloudFormation. O primeiro comando cria o grupo de logs, empacota a versão inicial e atribui MediaPilotWorker. Execute uma única vez.

```bash
bash code/create.sh function
```

Aguarde **MediaPilot active**. Abra **Lambda → Functions** e procure MediaPilot.

![Uma única função Python atende às quatro entradas.](images/infra-create-08.png)

*Uma única função Python atende às quatro entradas.*

Abra **Configuration → General configuration**. Cada chamada dispõe de 512 MB e até 90 segundos. A transcrição roda separadamente, então a função pode devolver o controle antes de o áudio ficar pronto.

![O limite da função é independente do prazo do fluxo.](images/infra-create-09.png)

*O limite da função é independente do prazo do fluxo.*

Em **Environment variables**, compare BUCKET com o nome que você digitou. Não inclua `s3://`.

![A mesma variável localiza as entradas e os resultados.](images/infra-create-10.png)

*A mesma variável localiza as entradas e os resultados.*

### 4. Teste cada fonte separadamente

No CloudShell, execute o primeiro teste. O leitor do CSV converte a franquia em número. O [AnalyzeDocument](https://docs.aws.amazon.com/textract/latest/dg/API_AnalyzeDocument.html) do Textract usa TABLES em uma página. Contamos os blocos TABLE e reunimos o texto dos blocos LINE. Não reconstruímos todas as células.

```bash
python3 code/demo.py test policy pdf
```

![Compare 4800,00 com o PDF. Encontrar uma tabela não garante que cada valor esteja correto.](images/infra-console-11.png)

*Compare 4800,00 com o PDF. Encontrar uma tabela não garante que cada valor esteja correto.*

Agora inclua a foto. O comando chama os serviços novamente. Na Lambda, procure `ask` e `converse`. O Nova Lite recebe os bytes da foto e uma instrução curta em português. Não precisamos criar um endpoint dedicado.

```bash
python3 code/demo.py test policy pdf image
```

![A descrição menciona dano na traseira. Essa primeira instrução consumiu 1.701 tokens de entrada.](images/infra-console-12.png)

*A descrição menciona dano na traseira. Essa primeira instrução consumiu 1.701 tokens de entrada.*

**Experimento opcional.** O [compare.py](code/compare.py) usa outra instrução, idêntica para os dois tamanhos. O redimensionamento em memória preserva a proporção. Compare somente essas duas chamadas.

```bash
python3 -m pip install --target .media-lib Pillow
export BUCKET="$B" PYTHONPATH=.media-lib
python3 code/compare.py
```

![Tanto 1448 × 1086 quanto 640 × 480 consumiram 1.688 tokens de entrada.](images/infra-console-13.png)

*Tanto 1448 × 1086 quanto 640 × 480 consumiram 1.688 tokens de entrada.*

O PNG codificado passou de 2.398.602 para 504.642 bytes. As duas descrições identificaram a traseira. Conseguimos reduzir o volume enviado. Não dá para concluir que outras fotos terão a mesma precisão ou que o custo em tokens será menor.

### 5. Acompanhe um caso pelo Step Functions

Abra [workflow.json](code/workflow.json). O script substitui `FUNCTION_ARN` pelo identificador da sua função e cria um fluxo Standard com o papel MediaPilotFlow. Ele ainda não inicia um caso.

```bash
bash code/create.sh flow
```

![Todos os ramos usam a mesma função. O ramo do áudio também tem um temporizador.](architecture/2-pt.png)

*Todos os ramos usam a mesma função. O ramo do áudio também tem um temporizador.*

1. **Collect** inicia quatro ramos em paralelo.
2. **Transcribe** inicia um trabalho em pt-BR. Wait aguarda 15 segundos. Poll consulta o resultado. Ready volta à espera se ainda não terminou.
3. **Textract** verifica se o orçamento existe e extrai o texto.
4. **Nova** descreve a foto sem receber o relato.
5. **Policy** lê a apólice no CSV.
6. **Review** recebe os resultados na ordem definida no fluxo, mesmo que a planilha termine primeiro. A função salva o resultado.

Abra **Step Functions → State machines**. Selecione MediaPilot quando aparecer Active.

![Selecione o fluxo Standard.](images/infra-console-14.png)

*Selecione o fluxo Standard.*

Confira **Executions**. Uma máquina recém-criada ainda não tem histórico.

![Inicie o primeiro caso pela lista de execuções.](images/infra-console-15.png)

*Inicie o primeiro caso pela lista de execuções.*

Clique em **Start execution**, dê o nome `mediapilot-match` e substitua todo o campo Input pelo JSON abaixo. O nome identifica a execução. Quem escolhe os arquivos é o JSON.

```json
{"case":"match"}
```

![Use um nome de execução novo a cada tentativa.](images/infra-console-16.png)

*Use um nome de execução novo a cada tentativa.*

Clique em **Start execution**. Em **Graph view**, localize os quatro ramos.

![O fluxo começa a ler as fontes sem esperar que a anterior termine.](images/infra-console-17.png)

*O fluxo começa a ler as fontes sem esperar que a anterior termine.*

Atualize até aparecer **Succeeded**. Se falhar, abra Events e procure a primeira tarefa com erro. O fluxo permite uma nova tentativa para certos erros transitórios da Lambda. O Catch de Collect encaminha falhas dos ramos para CheckInputs.

![O caminho verde confirma que o processamento terminou. Falta conferir o conteúdo.](images/infra-verify-18.png)

*O caminho verde confirma que o processamento terminou. Falta conferir o conteúdo.*

Abra **Execution input and output**. Localize a chave do relatório e a transcrição. Compare “traseira” com a descrição da foto. No nosso teste, “seguradora” virou “Sradora”. Vale ouvir o original antes de confiar em um termo importante.

![A primeira versão considerou as fontes compatíveis na primeira ligação.](images/infra-verify-19.png)

*A primeira versão considerou as fontes compatíveis na primeira ligação.*

### 6. Troque apenas a gravação

Volte a **MediaPilot → Start execution**. Use `mediapilot-conflict` e a entrada abaixo. Antes de executar, pense no que o relatório deveria indicar se a foto continuar a mesma.

```json
{"case":"conflict"}
```

![O segundo nome facilita encontrar as duas execuções.](images/infra-verify-20.png)

*O segundo nome facilita encontrar as duas execuções.*

Inicie o fluxo. O [código inicial](code/baseline/lambda_function.py) seleciona conflict.mp3. Ele não informa ao modelo qual conclusão deve produzir.

![O mesmo fluxo recebe outra gravação.](images/infra-verify-21.png)

*O mesmo fluxo recebe outra gravação.*

Abra a saída. Leia separadamente o local descrito pelo cliente, a descrição visual e a primeira linha do resumo.

![No nosso teste, o resumo disse COMPATÍVEL mesmo reconhecendo dianteira no áudio e traseira na foto.](images/infra-verify-22.png)

*No nosso teste, o resumo disse COMPATÍVEL mesmo reconhecendo dianteira no áudio e traseira na foto.*

O seu resultado pode variar. Se o modelo perceber a divergência, mantenha a resposta. A questão é como um programa poderia conferir essa decisão sem precisar interpretar um parágrafo.

Em **Amazon Transcribe → Transcription jobs**, procure o ID do relatório. A aplicação habilitou a [separação de falantes](https://docs.aws.amazon.com/transcribe/latest/dg/diarization.html) com até dois locutores.

![Os dois trabalhos correspondem às duas ligações.](images/infra-verify-23.png)

*Os dois trabalhos correspondem às duas ligações.*

De volta ao CloudShell, leia o JSON mesmo que a prévia não abra no console. Os números separam as vozes, mas não dizem quem é cliente ou atendente.

```bash
python3 code/show.py conflict
```

![Na nossa ligação, a segunda voz começa por volta de 6,76 segundos. Ouça esse trecho para conferir o local.](images/infra-verify-24.png)

*Na nossa ligação, a segunda voz começa por volta de 6,76 segundos. Ouça esse trecho para conferir o local.*

### 7. Separe a decisão do texto do resumo

Compare as duas versões de [lambda_function.py](code/lambda_function.py). A nova função `side` procura termos como “dianteira”, “frente” e “traseira”. Se encontrar os dois lados ou nenhum deles, devolve UNKNOWN. Quando as duas fontes indicam locais claros, o código compara os valores. O Nova agora redige uma nota apenas com o orçamento e a apólice.

```python
a, b = side(call["text"]), side(photo["text"])
decision = "UNKNOWN" if "UNKNOWN" in (a, b) else ("MATCH" if a == b else "CONFLICT")
```

A regra é intencionalmente simples. “Sem danos na dianteira” ainda contém “dianteira”. Negações, danos em vários locais e fotos ambíguas exigem outro tratamento. Mantenha a revisão humana.

Execute a atualização e aguarde **MediaPilot ready**. Depois use a janela Start execution quatro vezes, com nomes novos e uma entrada por vez, ou execute o laço abaixo uma vez. Os dois caminhos iniciam a mesma máquina.

```bash
bash code/update.sh
```

| Entrada | O que muda? |
|---|---|
| `{"case":"match"}` | Ligação e foto originais |
| `{"case":"conflict"}` | Segunda gravação |
| `{"case":"missing"}` | Chave de orçamento inexistente |
| `{"case":"unreadable"}` | PDF de uma página em branco |

```bash
for c in match conflict missing unreadable; do
  python3 code/demo.py run "$c"
done
```

![Os quatro horários indicam que os pedidos foram aceitos. Agora confira a conclusão.](images/infra-verify-25.png)

*Os quatro horários indicam que os pedidos foram aceitos. Agora confira a conclusão.*

Atualize **Executions**. O laço gera nomes automaticamente. Para reconhecer cada cenário, abra a entrada da execução.

![Duas execuções iniciais e quatro revisadas terminaram com sucesso.](images/infra-verify-26.png)

*Duas execuções iniciais e quatro revisadas terminaram com sucesso.*

### 8. Inspecione um ramo de cada vez

Abra a nova execução match e troque **Graph view** por **Table view**. Compare a duração das tarefas Lambda com Wait.

![A tabela ajuda a identificar quais estados executaram durante a transcrição.](images/infra-verify-27.png)

*A tabela ajuda a identificar quais estados executaram durante a transcrição.*

No painel de eventos, selecione **State view**. Expanda uma linha pela seta ao lado do nome.

![A visão por estado agrupa os eventos técnicos de cada etapa.](images/infra-verify-28.png)

*A visão por estado agrupa os eventos técnicos de cada etapa.*

Comece por **Textract → State output**. Confira o total separadamente dos dois itens cobrados.

![As linhas extraídas incluem para-choque, pintura e total.](images/infra-verify-29.png)

*As linhas extraídas incluem para-choque, pintura e total.*

Abra **Nova**. Esse resultado foi produzido sem ler o orçamento nem a transcrição. Localize a parte danificada e os campos de consumo.

![A observação visual fica disponível antes da síntese.](images/infra-verify-30.png)

*A observação visual fica disponível antes da síntese.*

Expanda **Policy**. Repare no tipo de `deductible_brl`. Se o número estivesse entre aspas, seria texto.

![A Lambda lê a franquia diretamente do CSV.](images/infra-verify-31.png)

*A Lambda lê a franquia diretamente do CSV.*

Abra o primeiro **Poll**. No nosso caso match, a primeira consulta veio cedo demais. O seu trabalho pode terminar já na primeira tentativa.

![WAIT indica ao estado Ready que é preciso voltar ao temporizador.](images/infra-verify-32.png)

*WAIT indica ao estado Ready que é preciso voltar ao temporizador.*

Abra o último Poll. Confira se a transcrição corresponde ao trabalho atual.

![Na nossa execução apareceram DONE e dois falantes.](images/infra-verify-33.png)

*Na nossa execução apareceram DONE e dois falantes.*

### 9. Compare os quatro relatórios

Em cada execução nova, abra **Execution input and output**. Confira `reported`, `observed`, `location_check` e `document_status` antes de ler a nota.

![match → REAR e REAR. As duas fontes concordam sobre o local.](images/infra-verify-34.png)

*match → REAR e REAR. As duas fontes concordam sobre o local.*

Passe para conflict. A nova versão registra a divergência independentemente de como o Nova redige a nota.

![conflict → FRONT e REAR produzem CONFLICT. Vale pedir esclarecimentos.](images/infra-verify-35.png)

*conflict → FRONT e REAR produzem CONFLICT. Vale pedir esclarecimentos.*

Em missing, o código procura `absent.pdf`. Como não encontra o objeto, pula a chamada ao Textract.

![MISSING indica que o analista precisa solicitar o orçamento.](images/infra-verify-36.png)

*MISSING indica que o analista precisa solicitar o orçamento.*

Em unreadable, o [blank.pdf](samples/blank.pdf) existe, mas o Textract não devolveu blocos LINE. O teste simula uma página vazia. Ele não detecta todo tipo de digitalização ruim.

![NO_TEXT indica que o documento chegou sem linhas legíveis.](images/infra-verify-37.png)

*NO_TEXT indica que o documento chegou sem linhas legíveis.*

Execute os comandos no CloudShell. O primeiro seleciona apenas os relatórios revisados.

```bash
python3 code/results.py
python3 code/show.py unreadable
python3 code/show.py missing
```

![Leia cada linha. O local do dano e a disponibilidade do documento são verificações independentes.](images/infra-verify-38.png)

*Leia cada linha. O local do dano e a disponibilidade do documento são verificações independentes.*

As duas últimas linhas mostram MATCH. Nenhuma traz o total do reparo. No nosso teste, a nota gerada chegou a omitir uma cobertura presente no CSV. Sempre que a nota divergir, confira os campos originais.

![Os tempos ainda permitem revisar os áudios mesmo sem orçamento legível.](images/infra-verify-39.png)

*Os tempos ainda permitem revisar os áudios mesmo sem orçamento legível.*

Volte a **S3 → Objects**. Cada prefixo cumpre um papel.

![incoming/ guarda os originais, transcripts/ reúne as transcrições completas e curated/ contém os relatórios.](images/infra-verify-40.png)

*incoming/ guarda os originais, transcripts/ reúne as transcrições completas e curated/ contém os relatórios.*

Abra **curated/**. Separar por cenário facilita a consulta durante o exercício.

![Um prefixo por cenário.](images/infra-verify-41.png)

*Um prefixo por cenário.*

Entre em **conflict/** e compare os nomes com os IDs dos trabalhos.

![A segunda execução criou outro objeto e preservou o primeiro resultado.](images/infra-verify-42.png)

*A segunda execução criou outro objeto e preservou o primeiro resultado.*

### 10. Limpe o ambiente e confira o resultado

Leia [cleanup.py](code/cleanup.py). Use apenas no ambiente isolado do exercício. Confira o bucket e os nomes. O script pressupõe um único lab desses na conta e região. Sem argumentos, ele apenas consulta os recursos.

```bash
echo "$B"
python3 code/cleanup.py
aws s3 ls "s3://$B/curated/" --recursive
```

![Encontramos um bucket, uma máquina de estados, uma função, um grupo de logs e seis trabalhos.](images/infra-verify-43.png)

*Encontramos um bucket, uma máquina de estados, uma função, um grupo de logs e seis trabalhos.*

Confira a lista completa. Pare se houver arquivos de outro projeto. O Transcribe pode deixar um objeto vazio em `transcripts/.write_access_check_file.temp`. O script reconhece essa chave específica.

```bash
aws s3 ls "s3://$B/" --recursive
```

![Seis entradas, seis transcrições, seis relatórios e o marcador de escrita de zero bytes.](images/infra-cleanup-44.png)

*Seis entradas, seis transcrições, seis relatórios e o marcador de escrita de zero bytes.*

Aguarde o término de todas as execuções. Substitua o exemplo pelo nome real do bucket como segunda confirmação.

```bash
python3 code/cleanup.py delete mediapilot-your-suffix
python3 code/cleanup.py
```

![Os 19 objetos foram removidos. A primeira consulta ainda encontrou a máquina em exclusão.](images/infra-cleanup-45.png)

*Os 19 objetos foram removidos. A primeira consulta ainda encontrou a máquina em exclusão.*

Aguarde alguns minutos e repita a consulta. Espere os contadores zerarem antes de usar os mesmos nomes em outro teste.

```bash
python3 code/cleanup.py
for r in Worker Flow; do aws iam get-role --role-name MediaPilot$r --query Role.RoleName; done
```

![Os cinco contadores zeraram. Os dois papéis continuam disponíveis.](images/infra-cleanup-46.png)

*Os cinco contadores zeraram. Os dois papéis continuam disponíveis.*

O grupo e a política do operador também permanecem. Se trocar o bucket, ajuste o acesso ao S3 no papel da função e na política do operador. Combine a remoção de acessos sem uso com o administrador. No CloudShell, remova a cópia descartável apenas se já salvou suas alterações em outro local.

```bash
cd ~
rm -ri -- hands-on-aws-multimodal-processing
```

## O que mudaria em produção?

![Arquitetura opcional. Não executamos essas etapas adicionais no laboratório.](architecture/3-pt.png)

*Arquitetura opcional. Não executamos essas etapas adicionais no laboratório.*

1. Grave um manifesto no S3 depois que os arquivos esperados chegarem.
2. Filtre no EventBridge apenas a criação de manifestos para evitar processar as próprias saídas.
3. No Step Functions, verifique se aquela versão do caso já foi processada antes de começar.
4. Encaminhe o pré-processamento pesado ao SageMaker Processing quando ultrapassar os limites da Lambda.
5. Use a detecção de dados pessoais do Comprehend apenas para idiomas e entidades compatíveis. Para pt-BR, valide uma solução de mascaramento adequada. Revise também fotos e áudios.
6. Disponibilize para recuperação apenas o material revisado e autorizado. O prefixo curated do lab ainda contém a transcrição sem mascaramento.

## Solução de problemas

- **AccessDenied** · Confira região, bucket, usuário e papel. Executar um trabalho e listar suas tags no console são permissões distintas. Leia o primeiro evento com erro antes de tentar novamente.
- **Sem saída** · Confira a chave de entrada, o estado do trabalho de áudio e os logs da Lambda. O limite de seis minutos não necessariamente interrompe um trabalho já enviado ao Transcribe.
- **Rótulo inesperado** · Compare as palavras transcritas, a descrição da foto e a regra. Um erro na extração ainda pode chegar à comparação.

## Dicas para o exame AIP-C01

- Os rótulos de locutor separam falas. Os tempos ajudam a encontrar o trecho original. Nenhum deles autentica a pessoa.
- Considere Textract para estrutura documental, um modelo multimodal para interpretação visual e um leitor de CSV para colunas conhecidas.
- [Parallel](https://docs.aws.amazon.com/step-functions/latest/dg/state-parallel.html) reúne ramos independentes. Wait controla a espera e Choice decide se é preciso consultar novamente.

## Resumo e conclusão

As duas gravações mudaram um detalhe. A primeira versão percebeu a divergência e ainda assim disse que as fontes eram compatíveis. Separar o local relatado do observado deu ao analista um motivo concreto para pedir outra foto.

Os dois últimos testes pedem providências diferentes. Em um caso, falta o arquivo. No outro, é preciso solicitar uma cópia legível. Com as fontes e os campos de verificação ao lado da nota, o analista sabe o que pedir ao cliente.

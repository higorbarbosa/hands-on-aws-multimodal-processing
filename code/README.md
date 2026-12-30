# MediaPilot · CloudShell

[English](../README.md) · [Português](../README.pt-BR.md)

Use the repo root and a fresh sandbox in us-east-1. Use a private, unversioned, general purpose bucket. B is its name, without a URI prefix. The working directory contains generated archives and machine.json with your account ARN. Keep these local.

Use a raiz do projeto em um ambiente de testes isolado em us-east-1. Use um bucket privado de uso geral sem versionamento. B recebe o nome, sem o prefixo da URI. Os pacotes e o arquivo machine.json com o ARN da conta devem ficar na pasta local.

## Access / Acesso

An administrator runs [iam_setup.py](iam_setup.py) once, before the bucket is created. It requires IAM permissions to get the user, create the two roles, add their inline policies, create a policy and a group, attach the policy and add that IAM user. Stop if those names exist. Check partially created resources before retrying. The learner already needs CloudShell access. The supplemental policy allows listing service resources for navigation, passing only the two roles to the appropriate services, reading and writing lab data, invoking Nova Lite and calling Textract. Review the exact scope in the script. Use synthetic files only. A fresh account may need additional console read permissions for tags, optional panels or Bedrock onboarding.

O administrador executa [iam_setup.py](iam_setup.py) uma vez, antes de criar o bucket. Precisa consultar o usuário, criar os papéis e suas políticas inline, criar um grupo e uma política, associá-los e incluir o usuário IAM. Pare se os nomes já existirem. Confira criações parciais antes de repetir. O aluno já precisa ter acesso ao CloudShell. A política complementar permite listar recursos para navegar, passar apenas os dois papéis aos serviços correspondentes, manipular dados do lab, invocar o Nova Lite e chamar o Textract. Confira o escopo no script. Use apenas arquivos sintéticos. Uma conta nova pode precisar de permissões de leitura adicionais para tags, painéis opcionais ou ativação do Bedrock.

- [Lambda](https://docs.aws.amazon.com/lambda/latest/dg/lambda-intro-execution-role.html) · MediaPilotWorker
- [Step Functions](https://docs.aws.amazon.com/step-functions/latest/dg/procedure-create-iam-role.html) · MediaPilotFlow
- [Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles.html) · us.amazon.nova-lite-v1:0

If retiring the sandbox, remove the user from MediaPilotOperators, detach MediaPilotConsole, delete the dedicated group and policy, and delete the two service roles with their MediaPilot inline policies after checking for other uses. The cleanup command leaves IAM untouched.

Se encerrar o ambiente, remova o usuário de MediaPilotOperators, desanexe MediaPilotConsole, apague o grupo e a política exclusivos e remova os papéis com suas políticas inline MediaPilot após verificar se alguém ainda os utiliza. A limpeza automática preserva o IAM.

## Command map / Mapa de comandos

Use the main guide for prerequisites, timing, test inputs and cleanup. Run each creation step once. Use Python 3, Boto3, AWS CLI v2, Bash, zip and Git in CloudShell. Pillow is optional.

Consulte o guia principal para pré-requisitos, sequência, entradas e limpeza. Execute cada criação uma vez. Use Python 3, Boto3, AWS CLI v2, Bash, zip e Git no CloudShell. Pillow é opcional.

| Command | English | Português |
|---|---|---|
| `bash code/create.sh function` | Deploy baseline | Implanta a primeira versão |
| `python3 code/demo.py test policy pdf image` | Three standalone invocations | Três chamadas individuais |
| `python3 code/compare.py` | Requires Pillow and BUCKET | Exige Pillow e BUCKET |
| `bash code/create.sh flow` | Render and deploy ASL | Prepara e implanta a definição ASL |
| `python3 code/demo.py run match` | Alternative to Start execution | Alternativa ao botão Start execution |
| `python3 code/demo.py list` | Latest ten executions | Últimas dez execuções |
| `python3 code/show.py conflict` | Read all versions of conflict | Lê todas as versões de conflict |
| `bash code/update.sh` | Replace code, keep the function | Atualiza o código da mesma função |
| `python3 code/results.py` | Read revised reports | Lê os relatórios revisados |
| `python3 code/cleanup.py` | Read-only inventory | Inventário de leitura |

The Git tag lab-baseline records the first deployment. The final clone packages the same source from baseline/ so no branch switch is necessary. The reference photo is AI-generated. Both audio tracks use synthetic voices. Do not send real customer data.

A tag lab-baseline registra a primeira implantação. A cópia final empacota o mesmo código de baseline/ sem exigir troca de branch. A foto foi gerada por IA e as duas ligações usam vozes sintetizadas. Não envie dados reais.

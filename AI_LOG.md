# Registro de uso de IA da equipe

O código inicial fornecido pelo docente é identificado pelo primeiro commit.
Registre abaixo o uso de IA nas alterações da equipe; se não houve, registre isso.

| Data e ferramenta | Pedido | Aceito | Rejeitado | Justificativa técnica e validação |
|---|---|---|---|---|


| 11/11/2026 — ChatGPT | Orientação para preparar o ambiente, executar a planta e compreender os arquivos JSON. | Explicações dos comandos, contrato JSON e funcionamento da planta. | Nenhuma sugestão rejeitada nesta etapa. | Validação com `make test ETAPA=00` (12 testes aprovados), execução da planta, inspeção do JSON e confirmação do comando ID 1. Nenhum código autoral implementado. |

| 13/11/2026 — ChatGPT | Auxílio no planejamento da arquitetura, políticas de controle, alarmes, classes e diagrama UML. | Sugestões de organização das classes, Strategy, Command, parâmetros e documentação. | Limites de temperatura propostos inicialmente e terminologia inadequada para a grandeza nível. | Decisões revisadas com base no CONTRATO.md e registradas no ARQUITETURA.md. A arquitetura ainda será verificada na implementação e nos testes autorais. |

### Registro de uso de IA — Etapa 01

Durante o desenvolvimento da Etapa 01, foi utilizado o ChatGPT como ferramenta de apoio para:

- Planejamento e separação das responsabilidades das classes.
- Desenvolvimento e compreensão do código C++.
- Implementação da leitura e validação de arquivos JSON.
- Tratamento de sessões, ciclos e validade temporal.
- Persistência do estado e publicação da telemetria.
- Desenvolvimento dos testes autorais.
- Identificação e correção de erros de compilação e execução.
- Atualização da documentação e dos diagramas UML.

As sugestões e os códigos gerados foram incorporados progressivamente ao projeto, acompanhados de explicações, compilações, testes automatizados e verificações manuais.

A validação resultou na aprovação dos testes oficiais e dos sete executáveis autorais C++, além da geração dos relatórios de cobertura.

A IA foi utilizada como ferramenta de apoio ao desenvolvimento e aprendizado, não substituindo a necessidade de compreender e validar a implementação.

### Registro de uso de IA — Etapa 02

O Codex apoiou a revisão do contrato e a implementação em blocos aprovados
pelo estudante. O trabalho incluiu `Atuacao`, Strategy com duas políticas,
Command, persistência e reconciliação, integração e alarmes. Ao final de cada
bloco, o Codex explicou o código e os testes para revisão do estudante.

Foram aprovados os limites de controle e alarme, o uso da atuação observada
para histerese e a persistência da reserva antes da publicação. A proposta de
alterar diretamente os arquivos de persistência por substituições de texto
foi revista a pedido do estudante. As alterações foram verificadas com
`git apply --check` e aplicadas por patch no WSL.

Em 26/11/2026, a revisão local aprovou as suítes oficiais 00, 01 e 02 e os
13 executáveis autorais C++. Foram gerados relatórios de cobertura C++ e
Python e executados cenários de integração com as duas políticas, reinícios,
falhas e alarmes. O estudante solicitou revisão do relatório antes da mudança
de `ETAPA_ATUAL`.

### Registro de uso de IA — Etapa 03

O estudante aprovou o plano e autorizou os blocos de forma separada. O Codex
conferiu o ambiente, implementou o leitor, o Repository SQLite, a interface,
os gráficos e o CSV, e apresentou os respectivos testes. O estudante
aprovou os resultados dos blocos 0 a 4 e pediu nova validação do Bloco 4
antes da documentação final.

Foram aceitas a classificação de obsolescência acima de 180 s, a identidade
`(sessao, ciclo)`, a preservação de valores nulos e a separação de
responsabilidades. Na revisão dos gráficos, o seletor do AppTest foi
ajustado para o elemento que a versão instalada expõe. A captura vazia
inicial foi descartada como evidência visual. O estudante relatou a
mensagem do WSL ao tentar abrir o navegador automaticamente.

Em 03/12/2026, o Codex executou as suítes cumulativas e a cobertura da
Etapa 03, verificou integração e falhas em diretórios temporários e
inspecionou a tela renderizada no Chrome com os três processos ativos.
Houve ocorrências intermitentes de rejeição por timestamp futuro nas
verificações do controlador. Um diagnóstico isolado reproduziu uma
diferença entre as fontes de relógio do WSL. A reexecução da suíte 03
e a medição posterior passaram.

O estudante questionou se a diferença inicial poderia ser apenas a virada
de segundo. A investigação com relógios amostrados antes e depois da
chamada reproduziu a rejeição entre planta e controlador no mesmo segundo
de `CLOCK_REALTIME`. Após revisar o diagnóstico e o patch, o estudante
autorizou a troca pontual da fonte de hora. O Codex aplicou o patch e
executou o mesmo teste de relógio defasado no binário anterior, em que
falhou, e no corrigido, em que passou. Também verificou os limites de
idade, o futuro e a preservação das saídas quando a consulta falha.
As suítes 00 a 03 e a cobertura da Etapa 03 passaram após o ajuste.

### Auditoria da especificação — 03/12/2026

O estudante analisou a especificação de 21/10/2026 e solicitou a exibição
explícita da confirmação na tela. O Codex conferiu o PDF local, acrescentou
a exibição do ID aceito com indicação de obsolescência e testou a diferença
entre confirmação e potência aplicada. Um teste autoral adicional executou
o fluxo da planta até o controlador, Streamlit e SQLite, incluindo a
expiração após cinco ciclos sem novo comando. As suítes 00 a 03 passaram
com 13 executáveis autorais C++ e 42 casos autorais Python por suíte.
A cobertura da Etapa 03 foi gerada novamente.

A auditoria também atualizou o README, a matriz por requisito e o UML.
O histórico Git e as discussões dos PRs #1 a #3 foram consultados.
Foi localizada uma aprovação no PR #1. A divisão do trabalho e os
registros de revisão cruzada dos dois integrantes aguardam confirmação.
O documento docente usado na auditoria é de distribuição restrita e ficou
fora do repositório.

### Registro de uso de IA — Etapa 04

Em 07/12/2026, o Codex conferiu a integração da Etapa 03 e auditou
os requisitos e as evidências de entrega. A pedido de `vnrochag`,
atualizou o README para registrar os forks, o desenvolvimento
presencial conjunto relatado pela dupla e as revisões documentadas.
A proposta inicial de procurar uma contribuição de autoria exclusiva
foi substituída, por orientação de `vnrochag`, pela revisão de um
artefato desenvolvido em conjunto, preservando a autoria do Git.

O Codex analisou o teste de confirmação e expiração de comandos e o
executou isoladamente, com resultado aprovado. `vnrochag` informou ter
conferido pessoalmente o teste, o contrato e a análise, sem identificar
problemas técnicos que exigissem alteração. Após sua aprovação, o Codex
publicou o texto autorizado na conta `vnrochag` e vinculou a
[revisão no PR #4](https://github.com/vnrochag/poo-planta-controle/pull/4#issuecomment-7493317597)
ao README. A aceitação da revisão de trabalho conjunto como revisão
cruzada independente permanece pendente de confirmação do professor.

Na validação técnica final, o Codex executou a suíte e a cobertura da
Etapa 03. Passaram 19 testes oficiais, 13 executáveis autorais C++ e
42 casos autorais Python. A cobertura foi de 92,7% de linhas, 100,0%
de funções e 51,3% de ramificações no C++, e de 97,6% de instruções e
95,0% de ramificações no Python. O roteiro de apresentação foi proposto
e o ensaio foi adiado por decisão do estudante.

### Melhoria local do painel e cenários de falha

Em 07/12/2026, a pedido de `vnrochag`, o Codex implementou o tanque
animado, a atualização a cada dois segundos e as janelas e escalas dos
gráficos. Um erro de importação foi relatado pelo estudante. A importação
funcionou em um processo novo e foi acrescentada uma regressão para
verificá-la de forma isolada.

O estudante solicitou seis cenários programáveis de falha. O Codex
implementou os perfis e confirmou a prioridade do estado seguro para
preservar a atuação zerada em caso de comando ausente, inválido ou
expirado. A opção de falha altera a potência aplicada às equações
originais e é identificada pelo campo opcional `falha_simulada`.
Os alarmes permanecem sob responsabilidade do avaliador em C++.

A suíte cumulativa confirmou a operação padrão e os seis cenários nas
duas políticas. A verificação do painel usou AppTest com telemetria
produzida pelo controlador. O Codex conferiu a deduplicação do histórico,
a presença do botão CSV e os relatórios da nova cobertura. Esta validação
dos cenários não incluiu inspeção visual em navegador. Os resultados
deste incremento estão em [docs/TESTES.md](docs/TESTES.md#regressão-dos-cenários-de-falha-e-do-painel).

### Revisão final antes da apresentação — 07/12/2026

A pedido de `vnrochag`, o Codex confrontou o PDF oficial de 21/10/2026
com a implementação, os diagramas e os testes da `main` em `f0287d4`
(PR #6). A suíte cumulativa e sua repetição instrumentada passaram com
19 testes oficiais, 13 executáveis autorais C++ e 53 casos autorais Python.
Os resultados de cobertura foram lidos dos relatórios gerados. Em um
diretório temporário, uma execução com três processos independentes
confirmou a subida do Streamlit e a aceitação do comando 1 no ciclo 2
com a política Faixas. O AppTest verificou os dois gráficos e a criação
do banco SQLite com os snapshots dessa execução.

Nesta revisão, o Codex atualizou o README, a arquitetura, o contrato,
a documentação de testes e este registro. A validação anterior da
entrega inicial permaneceu identificada como histórica. Foi esclarecida
a distinção entre pedido, ID aceito e atuação e foram registrados o menu,
a seleção de sessões e as lacunas de validação. A implementação foi
preservada. O estudante relatou anteriormente que o histórico completo
funcionou no navegador. A revisão atual não repetiu essa inspeção visual.
A ressalva sobre revisão cruzada de artefato conjunto foi mantida.

### Relatório final para entrega — 07/12/2026

A pedido de `vnrochag`, o Codex sintetizou em Markdown e PDF de duas
páginas as decisões e os resultados do projeto. Foram usados o código,
a documentação revisada e os registros anteriores de uso do ChatGPT e
do Codex. O relatório identifica a dupla pelos usuários confirmados
no README e separa a validação automatizada das verificações visuais
já registradas.

A nova execução de `make test ETAPA=03 PYTHON=.venv/bin/python` e
`make cobertura ETAPA=03 PYTHON=.venv/bin/python` confirmou 19 testes
oficiais, 53 casos autorais Python e 13 executáveis autorais C++, com os
mesmos percentuais da revisão anterior. O Codex comparou o texto extraído
do PDF com o Markdown e verificou o link clicável do repositório.
O README passou a referenciar os dois formatos. As mudanças são locais
e a entrega pelo Classroom permanece com o estudante.

# Planta, controlador e supervisório — starter de POO

Repositório-base público: `rafaelrezo/poo-planta-controle`.
Faça fork para desenvolver seu projeto. A planta de tanque é fornecida pronta;
o controlador C++ implementa aquisição, controle e alarmes. O supervisório
Streamlit apresenta as medições e mantém um histórico SQLite. Execute os
comandos na raiz do projeto, onde estão este README e o `Makefile`.

```text
Planta pronta -> planta.json -> seu controlador C++ -> telemetria.json -> sua tela
     ^                                  |
     +---------- comando_planta.json ----+
```

## Relatório final

O relatório resume as decisões técnicas, os diferenciais da implementação
e os resultados verificados do projeto. Está disponível em
[Markdown](docs/RELATORIO_FINAL.md) e em [PDF de duas páginas](docs/RELATORIO_FINAL.pdf).

## 1. O que já funciona

| Parte | Estado no projeto | Responsabilidade |
|---|---|---|
| `planta/simulador.py` | pronta, testada, biblioteca padrão Python | gerar leituras e aplicar comandos |
| `controlador/main.cpp` | aquisição e controle automático implementados | validar snapshots, publicar comandos e gerar telemetria com alarmes |
| `supervisor/app.py` | supervisão e histórico implementados | consultar telemetria, mostrar alarmes e gráficos e exportar CSV |
| `tools/enviar_comando.py` | pronto | teste manual de atuação, sem política automática |
| `docs/CONTRATO.md` | fornecido | formato, autoria dos arquivos e regras de troca |

O cenário é um tanque didático com nível (`LT-01`, em `%`) e temperatura
(`TT-01`, em `C`). A bomba de enchimento e o aquecedor recebem potência de
0% a 100%. O objetivo é operar na vizinhança de 70% de nível e 30 °C.
O modelo inclui consumo, perdas térmicas e ruído. Os parâmetros, os
limites do modelo, as fronteiras das políticas e os alarmes estão na
[arquitetura](docs/ARQUITETURA.md#2-grandezas-e-atuadores). O formato e a
autoria dos arquivos são definidos no [contrato](docs/CONTRATO.md).

A auditoria usa a especificação oficial de 21/10/2026, de distribuição
restrita. O PDF é mantido fora do repositório.

## 2. Fork e requisitos

Use Python 3.12+, compilador C++17 e GNU Make (Linux, WSL ou ambiente equivalente).
O fork de entrega é [vnrochag/poo-planta-controle](https://github.com/vnrochag/poo-planta-controle).
Para reproduzir esta entrega, clone esse fork:

```bash
git clone https://github.com/vnrochag/poo-planta-controle.git
cd poo-planta-controle
git remote -v
git switch main
```

Mantenha somente `origin`, apontando para seu fork. Abra todas as PRs da branch
para a `main` do próprio fork. Não adicione `upstream` nem abra PR contra a base
do professor. Preserve os commits iniciais e acrescente o trabalho da equipe.

As dependências e o build estão na [seção de execução](#4-executar-os-três-processos).
`git remote -v` deve mostrar somente `origin`, apontando para o fork usado na
entrega.

## 3. Experimentar arquivos antes de implementar o controle

### 3.1. Gerar uma primeira aquisição

Na raiz do fork, execute este comando. Ele cria a pasta `dados` automaticamente,
simula três ciclos e encerra; você não precisa interrompê-lo:

```bash
python3 -m planta.simulador --dados dados --passos 3 --intervalo 0 --seed 7
```

| Parte do comando | O que você está pedindo |
|---|---|
| `--dados dados` | salvar os arquivos na pasta `dados` |
| `--passos 3` | executar três ciclos e encerrar |
| `--intervalo 0` | executar sem esperar entre os ciclos |
| `--seed 7` | repetir os sorteios ao repetir as mesmas condições |

A última linha começa com `ciclo=3`. Agora leia os dados gerados:

```bash
python3 tools/inspecionar.py --dados dados
```

Em uma execução inicial com esses parâmetros e sem comandos de atuação, a saída é:

```text
Ciclo: 3
LT-01: 47.004 %
TT-01: 24.25 C
Comando confirmado: 0
```

`LT-01` identifica o nível e `TT-01`, a temperatura. O zero indica que nenhum
comando foi aceito nesta sessão. A semente fixa reproduz as medições; o instante
e a identificação da sessão mudam. Para ver a estrutura completa do arquivo:

```bash
python3 -m json.tool dados/planta.json
```

| Campo que você verá | Como usá-lo |
|---|---|
| `sessao` e `ciclo` | saber se é uma aquisição nova ou um arquivo já processado |
| `timestamp` | mostrar quando a aquisição ocorreu e identificar dados antigos |
| `leituras` | obter tag, valor, unidade e estado de cada medição |
| `atuadores` | saber a atuação que a planta realmente aplicou |
| `ultimo_comando` | conferir qual solicitação já foi aceita |

O arquivo é um **snapshot**, uma fotografia do estado mais recente. Cada ciclo
substitui o conteúdo anterior; três ciclos não significam três documentos no
arquivo. O histórico será uma responsabilidade do projeto, em outro armazenamento.

**Confira antes de continuar:** você consegue localizar o valor do nível e sua
unidade no JSON, e explicar por que o arquivo termina no ciclo 3?

### 3.2. Entender como seu código utilizará esses dados

O controlador C++ valida `dados/planta.json`, publica a telemetria e calcula
a atuação quando ambos os sensores estão operando. Para processar uma aquisição
recente e encerrar, após gerar um snapshot da planta:

```bash
make controlador
```

Esse alvo usa a política ON/OFF. Veja a seção da Etapa 02 para executar
o controle em laço contínuo ou selecionar a política por faixas.

### 3.3. Ver uma atuação mudar a planta

Para observar atuação, execute a planta continuamente em um terminal:

```bash
make planta
```

Em outro terminal, na mesma raiz, envie um comando manual e inspecione o arquivo
depois do próximo ciclo. Aguarde cerca de um segundo entre o envio e a inspeção:

```bash
python3 tools/enviar_comando.py --dados dados --bomba 100 --aquecedor 50
python3 tools/inspecionar.py --dados dados
```

Confirme `ultimo_comando` e as novas atuações. Sem comandos novos, a atuação
expira após 5 ciclos. Não execute o comissionador e o controlador automático
simultaneamente: o arquivo de comando deve ter um único escritor. A planta pode
ser encerrada com Ctrl+C. Cada reinício gera outra sessão e invalida comandos antigos.

**O que observar:** a ferramenta informa o id enviado. Depois, `Comando confirmado`
mostra esse id e o nível passa a subir enquanto a bomba está atuando. Se esperar
sem enviar um id novo, a planta zera os atuadores após cinco ciclos. Isso ajuda a
distinguir pedido escrito, pedido aceito e atuação expirada.

## 4. Executar os três processos

No Ubuntu ou WSL, prepare o ambiente e compile o controlador:

```bash
sudo apt install build-essential python3-venv nlohmann-json3-dev
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
make build
```

O SQLite é acessado pelo módulo `sqlite3` da biblioteca padrão do Python.
Com a preparação concluída, use terminais separados na raiz do projeto:

| Terminal | Comando |
|---|---|
| Planta Python | `make planta` e depois **Enter** ou **0** para operação normal |
| Controlador C++ | `./build/controlador --dados dados --politica on-off` |
| Supervisório | `make supervisor PYTHON=.venv/bin/python` |

ON/OFF liga e desliga cada equipamento com histerese. Faixas escolhe
potências discretas conforme o valor medido. Use `--politica faixas` para
selecionar essa estratégia e consulte os [limites das políticas](docs/ARQUITETURA.md#5-estratégias-de-controle).
Abra a URL exibida
pelo Streamlit, normalmente `http://localhost:8501`. No WSL, se o navegador
não abrir automaticamente, abra a URL no navegador do Windows.

O painel consulta a aquisição mais recente a cada dois segundos.
O botão **Atualizar leitura** antecipa a consulta.
A tela mostra a origem, o timestamp UTC, a idade, as leituras, a atuação
aplicada e os alarmes. A seção de confirmação mostra o último ID aceito
pela planta na sessão ou informa que ainda não houve confirmação.
Depois que um comando expira, o ID aceito pode continuar visível com os
atuadores em 0%. Aquisições com mais de 180 segundos são identificadas
como antigas e a confirmação passa a ser identificada como pertencente à
última aquisição observada. Um sensor em falha aparece como indisponível.

O controlador aguarda uma aquisição válida para retomar após falhas de
leitura. A reserva persistida permite recuperar o mesmo pedido após
reiniciar o controlador. A planta cria outra sessão ao reiniciar, aceita
comandos dessa sessão e usa zero após cinco ciclos sem novo comando
válido por padrão. Na CLI da planta, `--timeout-comando` ajusta esse
prazo em ciclos, `--seed` controla o ruído e `--intervalo` ajusta a espera
entre ciclos. No supervisório, **Atualizar leitura** relê o snapshot.

A variável `POO_DADOS` define o diretório de leitura de `telemetria.json` e
de gravação de `historico.sqlite3`. O padrão é `dados/`. Ao escolher outro
diretório, passe o mesmo caminho em `--dados` para planta e controlador.

Em **Histórico**, os gráficos de nível e temperatura ficam lado a lado. A
janela usa o ciclo e mostra as últimas 30, 60 (padrão) ou 120 aquisições
da sessão. **Histórico completo** usa o horário UTC e abre na sessão mais
recente. Use **Sessão do histórico** para ver outra sessão ou todas juntas.
A escala **Geral** vai
de 0 a 100 na unidade de cada sensor, e **Detalhada** acompanha os valores
visíveis. Use **Baixar
histórico CSV** para exportar os registros ordenados. O CSV inclui sessão,
ciclo, timestamp, medições e status, atuação aplicada e alarmes. Uma medição
ausente fica em branco. Pontos de sessões distintas ou separados por falhas
ou ciclos não observados ficam em trechos separados. O histórico registra
somente os snapshots observados pela tela e continua consultável quando
a telemetria atual está indisponível. Os gráficos e o CSV carregam os
registros consultados em memória.

### Cenários opcionais de falha de atuadores no WSL

Execute `make planta` em um terminal e escolha um número no menu.
**Enter** ou **0** inicia a operação normal com o intervalo original
de um segundo. As opções **1 a 6** iniciam a falha no ciclo **30**
e usam três segundos por ciclo para dar tempo ao controlador e ao
painel, que consulta a telemetria a cada dois segundos.

Fora de um terminal interativo, `make planta` inicia a operação normal
automaticamente. Você pode configurar o cenário por argumentos explícitos
com `python3 -m planta.simulador` ou pela variável `PLANTA_ARGS` do Make.
Informe juntos `--falha`, `--falha-inicio` e `--falha-duracao`. Esses
argumentos têm prioridade sobre o menu. A falha começa no ciclo indicado
e termina antes do ciclo início + duração.

Com um comando válido em vigor, a potência física dos equipamentos
selecionados pelo cenário é forçada a 0% ou 100%. A mesma potência alimenta as equações
da planta e o campo `atuadores` do JSON. O `ultimo_comando` continua
registrando o ID aceito, que pode solicitar outra potência. O C++ gera
os alarmes a partir das leituras calculadas pela planta. Comando ausente,
inválido ou expirado continua acionando a atuação segura em 0%.

Na raiz do projeto, compile com `make build` e crie um diretório de
demonstração novo com `mktemp -d /tmp/poo-falhas.XXXXXX`. Copie o caminho
exibido e defina `BASE` com esse caminho em cada terminal. O exemplo
abaixo usa `BASE=/tmp/poo-falhas.EXEMPLO` como referência.

| Menu | `--falha` | Duração em ciclos | Alarmes verificados com início no ciclo 30 e seed 7 |
|---:|---|---:|---|
| 1 | `bomba-travada-desligada` | 80 | `NIVEL_BAIXO`, seguido de `NIVEL_CRITICO` |
| 2 | `bomba-travada-ligada` | 30 | `NIVEL_ALTO` |
| 3 | `aquecedor-travado-desligado` | 65 | `TEMP_BAIXA` |
| 4 | `aquecedor-travado-ligado` | 35 | `TEMP_ALTA` |
| 5 | `ambos-travados-desligados` | 80 | `NIVEL_BAIXO`, depois `NIVEL_CRITICO`, com `TEMP_BAIXA` também ativo |
| 6 | `ambos-travados-ligados` | 35 | `NIVEL_ALTO` e `TEMP_ALTA` simultâneos |

Para comparar as duas estratégias, execute cada linha em um terminal
Ubuntu separado, após definir `BASE`. Escolha o mesmo número nos dois
menus da planta. Na opção **5**, os equipamentos ficam travados em 0%
do ciclo 30 ao 109 e voltam a obedecer ao comando válido no ciclo 110.
Na opção **6**, eles ficam travados em 100% do ciclo 30 ao 64 enquanto
houver comando válido. Se houver estado seguro, consulte o diagnóstico
no painel.

```bash
./build/controlador --dados "$BASE/on-off" --politica on-off
./build/controlador --dados "$BASE/faixas" --politica faixas
make planta DADOS="$BASE/on-off"
make planta DADOS="$BASE/faixas"
POO_DADOS="$BASE/on-off" .venv/bin/python -m streamlit run supervisor/app.py --server.port 8511
POO_DADOS="$BASE/faixas" .venv/bin/python -m streamlit run supervisor/app.py --server.port 8512
```

Abra [ON/OFF](http://localhost:8511) e [Faixas](http://localhost:8512).
A indicação **Falha simulada** aparece no painel durante a janela do
cenário. O nível crítico aparece em vermelho. Compare as políticas pelo
número do ciclo e acompanhe os gráficos após o fim da falha. A indicação
some na primeira aquisição fora da janela e os alarmes cessam conforme
cada grandeza volta para fora da faixa de alarme. Depois da falha, a planta
volta a responder ao comando válido em vigor.

- **Solicitado:** `comando_planta.json` contém sessão, ID e potências pedidas.
- **Aceito:** `ultimo_comando` registra o maior ID aceito na sessão.
- **Aplicado:** `atuadores` traz as potências que entraram nas equações do
  ciclo, incluindo falhas e estado seguro.

Para comparar um pedido com a execução, compare a sessão e o ID do pedido
com a confirmação na telemetria. O arquivo de comando pode já conter um
pedido mais recente. O estado seguro tem prioridade como simplificação
didática. A planta só dispõe de enchimento e aquecimento ativos. Nível e
temperatura caem pelo consumo e pela perda térmica, respectivamente.
O modelo tem ruído pseudoaleatório e não representa um tanque calibrado.
Veja os [limites do modelo](docs/ARQUITETURA.md#8-limitações-da-simulação).

Os testes em `tests/autorais_falhas_atuadores.py` executam os seis
cenários nas duas políticas, com uma aquisição processada por ciclo,
e verificam os cinco alarmes, a confirmação, a potência aplicada e a
recuperação. Os resultados e a reprodução estão em
[Docs de testes](docs/TESTES.md#regressão-dos-cenários-de-falha-e-do-painel).
Na execução ao vivo, o controlador e o Streamlit
consultam snapshots em seus próprios intervalos e podem perder ciclos.
Uma leitura isolada aparece como ponto no gráfico, sem criar uma linha
através dos ciclos não observados.

## 5. Incrementos e testes cumulativos

Integre cada PR antes de abrir a branch seguinte. Parta da main atualizada e
altere `ETAPA_ATUAL` no mesmo incremento, para que a CI da main mantenha as verificações.
Após integrar a Etapa 03, use `projeto/04-entrega` para consolidar revisão
cruzada, evidências de autoria e CI e a demonstração final. Nessa branch,
a validação continua sendo da Etapa 03.
`make test` sem `ETAPA` lê esse arquivo; especificar `ETAPA=01`, por exemplo,
permite testar a próxima etapa antes de integrá-la.

| Branch | `ETAPA_ATUAL` | Comando local e da CI | Comportamento verificado |
|---|---|---|---|
| `projeto/00-ambiente` | `00` | `make test ETAPA=00` | planta e build inicial |
| `projeto/01-aquisicao` | `01` | `make test ETAPA=01` | anteriores + aquisição, falhas e testes autorais C++ |
| `projeto/02-controle` | `02` | `make test ETAPA=02` | anteriores + comando e confirmação da planta |
| `projeto/03-supervisor` | `03` | `make test ETAPA=03` | anteriores + tela e testes autorais Python |
| `projeto/04-entrega` | `03` | `make test ETAPA=03` | regressão completa e casos autorais |

Na etapa 03, instale `requirements-dev.txt` e use
`make test ETAPA=03 PYTHON=.venv/bin/python`; o ambiente ativo da CI já tem as
dependências. `AppTest` verifica a tela sem iniciar servidor nem navegador.

O controlador aceita `--dados DIRETORIO --uma-vez`. Esse modo realiza uma
tentativa de aquisição e encerra. O modo contínuo tenta adquirir a cada segundo.

Fluxo de uma etapa, após integrar a anterior:

```bash
git switch main
git pull --ff-only origin main
git switch -c projeto/01-aquisicao
make test ETAPA=01
```

Depois de implementar, atualizar `ETAPA_ATUAL` e validar, faça commits pequenos,
push para `origin` e abra a PR. A PR inclui saída local, link da CI do commit,
explicação técnica, UML quando mudar e registro do uso de IA.

## 6. Testes que a equipe acrescenta

Cada objeto que você criar precisa de testes que mostrem seu comportamento.
Os contratos fornecidos não substituem os testes das suas classes e políticas.
Para cada responsabilidade, escolha um caso comum, uma fronteira e uma falha
quando aplicáveis. Verifique resultado e estado preservado; não apenas que o código executa.

| Código da equipe | Onde escrever os testes | Como serão executados |
|---|---|---|
| classes C++ em `controlador/` | `tests/cpp/autorais_*.cpp`, com um `main` por arquivo | o Makefile compila e o runner executa os binários |
| objetos Python do supervisor/persistência | `tests/autorais_*.py`, usando `unittest` | o runner descobre e executa os casos |

O Makefile encontra arquivos `.cpp` dentro de `controlador/` e liga os objetos
de implementação aos testes, sem incluir o `main.cpp` do aplicativo. Classes
definidas em `.hpp` também podem ser incluídas pelos testes. Separe a lógica de
domínio da função `main`, para testá-la sem iniciar o programa completo.

Desde a etapa 01, o comando exige ao menos um executável de teste autoral C++;
na etapa 03, exige também casos autorais Python. Essa checagem confirma registro
e execução, sem provar que todas as classes foram cobertas. A matriz de testes
e a revisão do código complementam a automação.

Comece pelo [guia de testes de objetos](docs/TESTES.md), com exemplos completos,
saídas esperadas e um exercício de provocar e corrigir uma falha. Depois rode:

```bash
make test ETAPA=03 PYTHON=.venv/bin/python
make cobertura ETAPA=03 PYTHON=.venv/bin/python
```

Na primeira linha, procure os nomes dos seus testes, além dos testes fornecidos.
A segunda recompila C++ com instrumentação, repete os mesmos testes e produz:

- `build/relatorios/cpp/index.html`: linhas e ramificações do controlador C++;
- `build/relatorios/python/index.html`: linhas e ramificações do Python;
- `build/relatorios/LEIA-ME.md`: etapa e resultado da execução medida.

Abra os HTMLs localmente no navegador. Localize suas classes e métodos e encontre
os caminhos não executados. No relatório Python, separe a planta pronta dos
objetos escritos pela equipe: o percentual total da planta não demonstra que
o seu código foi testado. Na base inicial, C++ pode aparecer com 0% e Streamlit
com 0%, pois esses comportamentos ainda não foram implementados nem exercitados.

Na demonstração, rode `make test`, mostre seus casos passando e explique uma
lacuna do relatório e como investigá-la. Uma condição pode executar e produzir
resultado errado; por isso cobertura alta precisa acompanhar verificações de
resultado. Não há percentual mínimo arbitrário nem promessa de qualidade por
uma métrica isolada. A CI também gera os relatórios, disponíveis como artefato
`cobertura` da execução correspondente ao commit.

Mantenha no README da sua entrega uma matriz com **objeto/método, comportamento,
teste, caso comum/fronteira/falha e lacuna conhecida**. Preserve as regressões
anteriores ao acrescentar os casos da nova etapa.

Os testes fornecidos verificam contratos observáveis e integração básica. Eles
não provam a correção do controle, a aplicação de padrões, a qualidade da UML,
a persistência nem o entendimento da equipe. Essas evidências dependem dos
testes autorais, da inspeção do diff e da defesa. Workflows e testes são visíveis
e editáveis no fork; CI verde não substitui a revisão técnica.

## 7. Padrões e organização

O controlador concentra as decisões de controle; serialização, arquivos e tela
ficam em fronteiras próprias. Justifique os padrões a partir do problema.

| Técnica/Padrão | Melhor uso | Esforço | Entregável | Limitação |
|---|---|---|---|---|
| Strategy | trocar a política mantendo a aquisição | médio | interface e políticas testadas | exige justificar as variações |
| Command | representar atuações e seus ids | médio | solicitação verificável | não garante aplicação pela planta |
| Repository | separar histórico e apresentação | médio | persistência testável | exige contrato de consulta |
| Observer | notificar mudanças e alarmes | médio | notificações desacopladas | pode duplicar eventos se mal usado |

Comece com Strategy quando variar a política; use Command se a solicitação de
atuação precisar de identidade e rastreio. Para histórico, considere Repository.
O esqueleto não determina sua hierarquia de classes.

## 8. Diagnóstico

- Arquivo ausente: execute a planta e confirme o diretório de trabalho.
- Comando rejeitado: confira sessão, id, chaves e percentuais no contrato.
- Atuadores voltam a zero: a validade é contada em ciclos; gere comandos novos
  somente após novas aquisições e respeite o intervalo da planta.
- Dados repetidos: sessão/ciclo identificam o snapshot; não duplique o histórico.
- Biblioteca JSON C++ ausente: documente sua escolha e instalação no README e CI.

Consulte [o contrato completo](docs/CONTRATO.md) antes de alterar a comunicação.

## Etapa 01 — Aquisição e telemetria

### Dependência adicional C++

O controlador utiliza a biblioteca nlohmann/json
para leitura, validação e escrita de arquivos JSON.

Instalação no Ubuntu/WSL:

```bash
sudo apt install nlohmann-json3-dev
```

A dependência também foi incluída no GitHub Actions.

### Matriz cumulativa de testes

A coluna **Requisito** usa a numeração da versão obrigatória da especificação
de 21/10/2026. Os resultados e limitações da execução estão nas seções de
validação. A evidência de autoria e revisão do requisito 10 está na
[seção de contribuição](#contribuição-e-revisão).

| Objeto/método | Requisito | Resultado esperado verificado | Arquivo de teste | Tipo de caso | Lacuna conhecida |
|---|---|---|---|---|---|
| Medicao | 2, 6 | Validação de valores, unidades e estados | autorais_medicao.cpp | Comum, fronteira e falha | Nem todas as combinações inválidas foram testadas |
| Aquisicao::lerArquivo | 2, 5 | Leitura de uma aquisição válida | autorais_aquisicao.cpp | Comum | Diferentes combinações de dados válidos |
| Aquisicao::lerArquivo | 5, 6 | Rejeição de entradas inválidas | autorais_aquisicao_falhas.cpp | Fronteira e falha | Nem todas as combinações de campos inválidos |
| EstadoAquisicao::avaliar e registrar | 6 | Sessões, ciclos e preservação do estado | autorais_estado_aquisicao.cpp | Comum, fronteira e falha | Alternância entre múltiplas sessões |
| EstadoAquisicao::carregar e salvar | 5, 6 | Persistência e recuperação do estado | autorais_estado_persistencia.cpp | Comum e falha | Falha durante a substituição do arquivo |
| ValidadeTemporal::avaliar | 6 | Validade, expiração e timestamp futuro | autorais_validade_temporal.cpp | Comum, fronteira e falha | Conversão de diferentes datas válidas |
| Telemetria::publicar | 5 | Publicação, preservação dos dados e substituição do JSON | autorais_telemetria.cpp | Comum e falha | Interrupção durante a gravação |
| Atuacao::Atuacao, bomba e aquecedor | 2, 5 | Percentuais finitos em [0, 100] e consulta | autorais_atuacao.cpp | Comum, fronteira e falha | Validação de tipos JSON pertence à aquisição |
| PoliticaControle::calcular e PoliticaOnOff::calcular | 3, 4 | Chamada pela interface, histerese e potência parcial observada | autorais_politica_onoff.cpp | Comum e fronteira | Evolução longa do tanque fora do teste unitário |
| PoliticaFaixas::calcular | 3, 4 | Quatro faixas, transições exatas e comparação polimórfica | autorais_politica_faixas.cpp | Comum e fronteira | Evolução longa do tanque fora do teste unitário |
| Comando::Comando e publicar | 4, 5 | Identidade, percentuais, JSON UTF-8, substituição e limpeza do temporário | autorais_comando.cpp | Comum, fronteira e falha | Falha em flush ou fechamento, como disco cheio |
| EstadoAquisicao::reservarComando, pendente, reconciliar e ultimoComandoConfirmado | 5, 6 | Recuperação com mesmo ID e potência, confirmação atrasada e troca de sessão | autorais_estado_comandos.cpp | Comum, fronteira e falha | Interrupção nos demais pontos de escrita |
| AvaliadorAlarmes::avaliar | 7 | Códigos, mensagens, severidades, simultaneidade e sensores em falha | autorais_avaliador_alarmes.cpp | Comum, fronteira e falha | Teste da avaliação isolada das operações de arquivo |
| Fluxo do controlador e seleção da política | 3, 5, 6 | Aplicação, confirmação, repetição, regressão de ciclo, troca de sessão e seleção da política | test_controlador.py e autorais_integracao_controlador.py | Comum e falha | Laço contínuo validado em integração local |
| Recuperação de comando pendente | 5, 6 | Restaura mesmo ID e potências com arquivo ausente, inválido ou divergente, preservando o arquivo já correto | autorais_integracao_controlador.py | Comum e falha | ID pendente superado observado apenas no teste de estado |
| Fluxo com falhas e alarmes | 6, 7 | Estado inválido, bloqueio de escrita, aquisição expirada ou futura, sensores em falha e alarmes publicados | autorais_integracao_controlador.py | Comum, fronteira e falha | Erros no fechamento de arquivos |
| Consulta de hora no controlador | 6 | Reproduz fonte defasada, valida futuro e fronteira de 180 s e preserva saídas se a consulta falhar | autorais_relogio_controlador.py | Fronteira e falha | O teste injeta a divergência no Linux/WSL; ajustes bruscos do relógio do sistema ficam fora do cenário |
| Planta e regras de comando | 1, 2, 5, 6 | Simulação, arquivos, expiração, sessões e comandos inválidos | test_planta.py | Comum, fronteira e falha | Encerramento interativo da CLI |
| LeitorTelemetria.ler e LeituraTelemetria.obsoleta | 6, 8 | Contrato v1, falhas de acesso, nulo, data futura e fronteira de 180 s | autorais_leitor_telemetria.py | Comum, fronteira e falha | `leituras` com tipo inválido é rejeitada, mas não tem caso isolado |
| RepositorioHistorico.registrar e listar | 4, 9 | Chave composta, preservação de nulo, ordenação, reabertura e falha SQL | autorais_historico.py | Comum, fronteira e falha | Volume elevado e acesso concorrente não medidos |
| Interface do supervisório | 6, 7, 8, 9 | Tabela real, alarmes, obsolescência, deduplicação e banco indisponível | test_supervisor.py e autorais_interface_supervisor.py | Comum, fronteira e falha | Falha genérica de acesso à telemetria na tela |
| grafico_sensor e exportar_csv | 8, 9 | Ordenação, trechos separados, nulos, sessões, CSV e interface sem telemetria atual | autorais_apresentacao_historico.py | Comum, fronteira e falha | Layout em diferentes tamanhos de janela |
| mostrar_snapshot | 5, 8 | A tela distingue ID zero, ID aceito com potência zerada e confirmação de aquisição obsoleta | autorais_interface_supervisor.py | Comum e fronteira | AppTest verifica o conteúdo da tela |
| Planta, controlador e supervisório | 1, 5, 6, 8, 9 | Snapshot chega à tela, repetição conserva o pedido, expiração zera os atuadores e mantém o ID aceito | autorais_interface_supervisor.py | Comum, fronteira e falha | Ciclos simulados em sequência; processos contínuos verificados em integração local |
| `make planta` e seleção da falha | 1, 5 | Operação padrão, seis opções, entrada inválida, CLI explícita e execução sem terminal | autorais_falhas_atuadores.py | Comum e falha | Interrupção manual do menu não exercitada |
| `FalhaAtuador`, planta e controlador | 5, 6, 7 | Intervalo exato, potência aplicada, cinco alarmes, recuperação e prioridade do estado seguro nas duas políticas | autorais_falhas_atuadores.py | Comum, fronteira e falha | Integração determinística por ciclo; renderização dos alarmes altos em navegador depende de ensaio |

### Resultados históricos da Etapa 01

- 15 testes oficiais aprovados.
- 7 executáveis autorais C++ aprovados.

### Cobertura C++

| Métrica | Resultado |
|---|---:|
| Linhas | 85,9% |
| Funções | 100% |
| Ramificações | 48,5% |

A cobertura de ramificações indica que nem todos
os caminhos condicionais e de exceção foram
exercitados pelos testes.

### Reprodução dos testes

```bash
make test ETAPA=01
```

### Reprodução da cobertura

```bash
make cobertura ETAPA=01 PYTHON=.venv/bin/python
```

### Documentação da arquitetura

Consulte [docs/ARQUITETURA.md](docs/ARQUITETURA.md)
para conhecer as responsabilidades das classes,
o diagrama UML e as decisões de implementação.

## Etapa 02 — Controle e alarmes

Compile com `make build`. Em um terminal, execute a planta com `make planta`.
Em outro terminal, execute uma das opções de controle no mesmo diretório de dados.
Use um único processo controlador por diretório.

```bash
./build/controlador --dados dados --politica on-off
./build/controlador --dados dados --politica faixas
```

`on-off` é a política padrão. Use `--uma-vez` para processar um snapshot recente e
encerrar. Confira `comando_planta.json` para ver o pedido e `planta.json` para
ver `ultimo_comando` e os atuadores aplicados. O campo `alarmes` de
`telemetria.json` contém os alarmes ativos no ciclo publicado.

### Validação local

```bash
make test ETAPA=00 PYTHON=.venv/bin/python
make test ETAPA=01 PYTHON=.venv/bin/python
make test ETAPA=02 PYTHON=.venv/bin/python
make cobertura ETAPA=02 PYTHON=.venv/bin/python
```

Em 26/11/2026 passaram 12, 15 e 17 testes oficiais nas Etapas 00, 01 e 02,
respectivamente. Na rodada após acrescentar os testes de integração, cada suíte
aprovou os 13 executáveis autorais C++ e os 8 novos casos autorais Python.
O runner fornece `POO_CONTROLADOR` a esses casos. A cobertura usa o binário
instrumentado `build/cobertura/controlador`.
Em diretórios temporários, a planta e o controlador foram executados como
processos independentes nas duas políticas. Foram observados comando, confirmação,
expiração e retomada após reinícios. Cenários controlados também verificaram
falha de publicação, recuperação da reserva, JSON inválido, falha de sensor e
alarmes publicados.

| Cobertura da suíte da Etapa 02 | Linhas ou instruções | Funções | Ramificações |
|---|---:|---:|---:|
| Controlador C++ | 85,4% → 92,7% | 97,4% → 100,0% | 43,7% → 51,2% |
| `main.cpp` | 62,1% → 92,4% | 75,0% → 100,0% | 20,7% → 49,1% |
| Python | 88,4% | — | 84,4% |

A comparação usa a suíte da Etapa 02 antes e depois dos testes autorais de
integração. A cobertura Python de instruções e ramificações permaneceu estável.
O relatório combinado exibe 88%, com 95% para `planta/simulador.py` e 0% para
`supervisor/app.py`, cuja implementação pertence à Etapa 03.

O laço contínuo foi exercitado fora da medição automática. Em `main.cpp`,
a mensagem para um pedido superado por um ID maior e opções secundárias da
CLI ainda ficaram sem execução. Também permanecem lacunas de E/S, como a
falha no fechamento de arquivos.

## Etapa 03 — Validação local

### Validação da versão com menu de falhas e painel visual

A revisão de 07/12/2026 na `main` (`f0287d4`, PR #6) executou
`make test ETAPA=03 PYTHON=.venv/bin/python` e
`make cobertura ETAPA=03 PYTHON=.venv/bin/python`.
As duas execuções passaram com 19 testes oficiais, 13 executáveis autorais
C++ e 53 casos autorais Python. Os relatórios, os percentuais atuais e as
lacunas estão na [documentação dos testes](docs/TESTES.md#regressão-dos-cenários-de-falha-e-do-painel).

### Validação histórica da entrega inicial da Etapa 03

```bash
make test ETAPA=00 PYTHON=.venv/bin/python
make test ETAPA=01 PYTHON=.venv/bin/python
make test ETAPA=02 PYTHON=.venv/bin/python
make test ETAPA=03 PYTHON=.venv/bin/python
make cobertura ETAPA=03 PYTHON=.venv/bin/python
```

| Suíte | Testes oficiais aprovados | Executáveis autorais C++ aprovados | Casos autorais Python aprovados |
|---|---:|---:|---:|
| 00 | 12 | 13 | 42 |
| 01 | 15 | 13 | 42 |
| 02 | 17 | 13 | 42 |
| 03 | 19 | 13 | 42 |

Na validação anterior à correção, houve rejeições intermitentes de
snapshots recém-gerados. O rastreio no WSL reproduziu o erro entre os dois
processos. O controlador leu o segundo anterior em `std::time(nullptr)`,
embora as duas amostras de `CLOCK_REALTIME` ao redor da chamada já
estivessem no segundo do timestamp da planta. A obtenção da hora passou
a usar `clock_gettime(CLOCK_REALTIME)`. Em caso de falha da consulta,
a aquisição termina antes de gravar comando, telemetria ou estado.

O teste determinístico reprovou no executável anterior e passou no
corrigido. Também foram confirmadas a aceitação aos 180 s, a rejeição
aos 181 s e a rejeição de timestamps futuros. As quatro suítes e a
cobertura da Etapa 03 passaram após a correção.

| Cobertura da Etapa 03 | Linhas ou instruções | Funções | Ramificações |
|---|---:|---:|---:|
| C++ | 92,7% | 100,0% | 51,3% |
| `main.cpp` | 92,6% | 100,0% | 49,4% |
| Python | 97,6% | — | 95,0% |

A cobertura combinada do Python foi 97,0%. No supervisório, as instruções
cobertas foram 79/82 em `app.py`, 92/93 em `telemetria.py`, 32/32 na
apresentação do histórico e 20/20 no repositório. Permanecem lacunas nas
falhas genéricas de acesso, em algumas condições inválidas e em caminhos
de E/S e do laço contínuo no C++. Os relatórios ficam em
`build/relatorios/cpp/index.html` e `build/relatorios/python/index.html`.

A integração local verificou aceitação de comandos nas duas políticas,
reinícios do controlador e da planta, alarmes, falha de sensor, obsolescência
e deduplicação. A inspeção no Chrome com os três processos ativos verificou
indicadores, tabela, área de alarmes sem ocorrências, gráficos e botão de CSV.
Alarmes ativos foram verificados separadamente com AppTest usando telemetria
publicada pelo controlador em cenários controlados.

Os testes da revisão da especificação também verificaram ID zero, confirmação
com potência aplicada zerada, confirmação em snapshot obsoleto e o caminho
da planta até a tela e o SQLite, incluindo expiração do comando sem renovação
por releitura do ciclo.

## Contribuição e revisão

A dupla é formada por `vnrochag` e `zyacprogramador`. O fork principal de
entrega é [vnrochag/poo-planta-controle](https://github.com/vnrochag/poo-planta-controle).

O fork individual de `zyacprogramador` é
[zyacprogramador/poo-planta-controle](https://github.com/zyacprogramador/poo-planta-controle),
criado a partir da base `rafaelrezo/poo-planta-controle`.

Conforme relato da dupla, `vnrochag` e `zyacprogramador` desenvolveram
presencialmente todo o projeto, do início ao fim, no mesmo ambiente.
Ambos participaram do planejamento, da arquitetura, da programação,
dos testes, das correções, da revisão e da integração. Não houve
divisão individual por arquivo ou funcionalidade. O código, os testes
e a documentação foram desenvolvidos em conjunto.

Os commits foram centralizados na conta `vnrochag` e reunidos no fork
principal de entrega, `vnrochag/poo-planta-controle`. A autoria registrada
no Git é preservada, incluindo o planejamento inicial (`4654ae2`), a
configuração da CI da Etapa 00 (`f2f66fb`) e os commits de implementação
das Etapas 01 (`5b2c64d`), 02 (`436ed07`) e 03 (`910865c`). O relato da
dupla documenta a participação no trabalho compartilhado, e a seção de
revisões lista os eventos comprovados no GitHub.

### Revisões registradas

- Em 16/11/2026, `zyacprogramador` aprovou o
  [PR #1](https://github.com/vnrochag/poo-planta-controle/pull/1#pullrequestreview-5925293029).
  A aprovação ficou registrada sem comentário técnico.
- A consulta aos PRs #2 e #3 não retornou revisões registradas.
- Em 03/12/2026, `zyacprogramador` revisou e aprovou o
  [PR #4](https://github.com/vnrochag/poo-planta-controle/pull/4).
  Na revisão, declarou ter conferido a interface Streamlit, o histórico
  SQLite, os testes autorais, a confirmação dos comandos e o tratamento de
  dados obsoletos. O PR foi integrado à `main` e a
  [CI pós-integração](https://github.com/vnrochag/poo-planta-controle/actions/runs/47227851043)
  passou.
- Em 07/12/2026, `vnrochag` registrou no
  [PR #4](https://github.com/vnrochag/poo-planta-controle/pull/4#issuecomment-7493317597)
  a revisão técnica do teste de confirmação e expiração de comandos,
  desenvolvido em conjunto pela dupla. A revisão confrontou as asserções
  com o contrato e com as implementações da planta, do controlador e do
  supervisório. Não foram identificados problemas técnicos que exigissem
  alteração no cenário revisado.

### Evidências a formalizar

- Confirmar com o professor se a revisão documentada de um artefato
  desenvolvido em conjunto atende à exigência de revisão cruzada
  independente. A situação do requisito 10 permanece parcial até essa
  confirmação.

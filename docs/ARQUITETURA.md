
# Arquitetura — Controle e Supervisão de Tanque

## 1. Problema

Criar um sistema capaz de monitorar e controlar, de forma automática,
o nível e a temperatura de um tanque, através de uma bomba de
enchimento e um aquecedor.

## 2. Grandezas e atuadores

- Nível: LT-01, medido em %.
- Temperatura: TT-01, medida em C.
- Bomba: atuação entre 0% e 100%.
- Aquecedor: atuação entre 0% e 100%.

## 3. Objetivos de controle

Nível:
- Referência: 70%.
- Faixa desejada: 65% a 75%.

Temperatura:
- Referência: 30 °C.
- Faixa desejada: 28 °C a 32 °C.

## 4. Alarmes e estados

Alarmes publicados pelo controlador na Etapa 02

- NIVEL_CRITICO: nível < 5%.
- NIVEL_BAIXO: 5% <= nível < 20%.
- NIVEL_ALTO: nível > 90%.
- TEMP_BAIXA: temperatura < 22 °C.
- TEMP_ALTA: temperatura > 40 °C.

O supervisório apresenta o alarme crítico primeiro, em vermelho.

O controlador já apresenta diagnóstico de aquisição ausente,
inválida ou obsoleta, além de identificar ciclos repetidos,
regressivos e reinícios da planta.

O campo `alarmes` é um array de objetos com `codigo`, `mensagem` e `severidade`.
`NIVEL_CRITICO` usa `critico`. Os demais usam `aviso`. Sem alarmes ativos,
o array é vazio. Um sensor em falha permanece na telemetria com `valor: null`.
O avaliador considera o outro sensor, se operacional, e o controlador não
publica comando naquele ciclo.

## 5. Estratégias de controle

Selecione a estratégia com `--politica on-off|faixas`. A opção padrão é `on-off`.

Política 1 — ON/OFF com histerese:

- Bomba: liga abaixo de 65%, desliga a partir de 75%.
- Aquecedor: liga abaixo de 28 °C, desliga a partir de 32 °C.
- Dentro da banda, incluindo o limite inferior, usa a potência que a planta
  informa como aplicada. Zero significa desligado e qualquer potência positiva
  significa ligado. Assim, uma potência parcial observada resulta em 100%
  dentro da banda. No limite superior, a saída já é 0%.

Política 2 — Controle por faixas:

Bomba:

- Abaixo de 5%: 100%.
- De 5% até abaixo de 50%: 70%.
- De 50% até abaixo de 70%: 50%.
- A partir de 70%: 0%.

Aquecedor:

- Abaixo de 22 °C: 100%.
- De 22 °C até abaixo de 26 °C: 70%.
- De 26 °C até abaixo de 30 °C: 50%.
- A partir de 30 °C: 0%.

## 6. Arquitetura

Planta Python:

- Valida o comando e determina a potência efetivamente aplicada no ciclo.
- Pode aplicar um cenário opcional de `FalhaAtuador` antes de calcular
  as medições, usando as mesmas equações da operação normal.
- O estado seguro tem prioridade sobre a falha simulada. Como
  simplificação didática, comando ausente, inválido ou expirado zera
  os dois atuadores mesmo em um cenário travado ligado.
- Publica a potência física em `atuadores` e o maior ID aceito em
  `ultimo_comando`. Esses campos permitem observar quando a execução
  física difere da solicitação aceita.

Controlador C++:

- Lê e valida as aquisições.
- Identifica sessões e ciclos.
- Verifica a validade temporal dos dados.
- Persiste o último ciclo concluído e a última solicitação identificada.
- Publica a telemetria com os alarmes ativos.
- Calcula a atuação pela estratégia selecionada.
- Publica comandos e reconcilia sua aceitação com `ultimo_comando`.

Supervisório Python/Streamlit:

- Valida e apresenta apenas a telemetria publicada pelo controlador.
- Exibe idade, origem, medições, atuação observada e alarmes.
- Registra snapshots observados no SQLite e oferece gráficos e exportação CSV.

A comunicação é realizada pelos arquivos JSON definidos
em docs/CONTRATO.md.

### 6.1. Arquivos de comunicação

| Arquivo | Responsabilidade |
|---|---|
| planta.json | Aquisição produzida pela planta. |
| telemetria.json | Dados validados publicados pelo controlador. |
| controlador_estado.json | Sessão, último ciclo concluído, ID confirmado e última solicitação, quando disponível. |
| comando_planta.json | Solicitação com versão, sessão, ID e percentuais dos dois atuadores. |
| historico.sqlite3 | Banco local escrito e consultado pelo supervisório no diretório `POO_DADOS`. |

O controlador utiliza a biblioteca nlohmann/json para
leitura e escrita dos documentos JSON.

Telemetria, estado e comando são publicados
por meio de arquivos temporários, seguidos de renomeação,
evitando a exposição de documentos parcialmente escritos.

### 6.2. Modos de execução

O controlador possui dois modos de execução.

Execução única:

```bash
./build/controlador --dados dados --uma-vez
```

Realiza uma tentativa de aquisição e encerra sem esperar.

Execução contínua:

```bash
./build/controlador --dados dados
```

Realiza tentativas de aquisição com intervalo de um segundo.

## 7. Padrões implementados

- **Strategy**. `PoliticaControle` define a interface abstrata. O laço recebe
  uma referência à interface e o despacho virtual chama `PoliticaOnOff` ou
  `PoliticaFaixas` conforme a escolha da CLI.
- **Command**. `Comando` reúne sessão, ID e `Atuacao` e oferece `publicar()`.
  O arquivo é o canal para a planta, que valida e aplica o pedido antes
  de calcular um novo snapshot.
- **Repository**. `RepositorioHistorico` encapsula SQLite e oferece
  `registrar()` e `listar()`. A apresentação recebe snapshots ordenados
  pela interface do repositório.

Alternativas simples seriam uma condição na função principal para escolher
a política, um objeto JSON local para enviar a atuação e SQL na própria tela.
A interface Strategy permite testar as regras sem a CLI. Command guarda a
identidade e os percentuais para recuperação antes da confirmação.
Repository permite testar transações e consultas sem abrir o Streamlit.

## 8. Limitações da simulação

A planta é uma simulação didática, sem calibração física.

A bomba aumenta o nível em até 3 pontos percentuais
por ciclo, enquanto o consumo retira aproximadamente
1 ponto percentual por ciclo.

O aquecedor aumenta a temperatura em até 1,5 °C
por ciclo. Sem aquecimento, a temperatura tende
a se aproximar de 20 °C.

A planta também possui perturbações pseudoaleatórias:

- Nível: de -0,2 a +0,2 ponto percentual por ciclo.
- Temperatura: de -0,1 a +0,1 °C por ciclo.

O sistema possui aquecimento, mas não possui
resfriamento ativo nem esvaziamento controlado.

Os snapshots JSON representam apenas o estado
mais recente e podem perder ciclos.

A atuação expira após cinco ciclos sem um novo
comando válido, conforme a configuração padrão.

Os limites de alarme são didáticos e não representam
limites de segurança de uma instalação industrial.

Os perfis de `FalhaAtuador` cobrem bomba ou aquecedor individualmente
em 0% ou 100%, além dos dois equipamentos juntos em 0% ou 100%.
Cada sessão começa em operação normal salvo quando uma janela de falha
alcança seu primeiro ciclo. O intervalo da falha é
`inicio <= ciclo < inicio + duracao`. Ao fim, a potência volta a seguir
o comando válido, e a dinâmica original determina o tempo de recuperação.
Consulte a [configuração dos seis cenários](../README.md#cenários-opcionais-de-falha-de-atuadores-no-wsl).

### 8.1. Validade temporal

O prazo de obsolescência das aquisições foi definido
em 180 segundos (3 minutos).

Aquisições com idade superior a 180 segundos ou com
timestamp no futuro são rejeitadas pelo controlador.

Esse limite foi escolhido considerando o ambiente
didático e a realização de testes manuais.

A validade temporal da aquisição é independente
do prazo de expiração da atuação, contado em ciclos.

O controlador obtém os segundos UTC de `clock_gettime(CLOCK_REALTIME)`.
Isso alinha a leitura com o relógio de tempo real usado para gerar o
timestamp da planta. O limite de 180 s e a rejeição de timestamps futuros
continuam em `ValidadeTemporal::avaliar()`. Se a consulta do relógio falhar,
o controlador sinaliza erro antes de publicar telemetria, comando ou estado.

### 8.2. Limitações da persistência

O estado aceita o formato legado com apenas `sessao` e `ciclo`. No formato
estendido, `ciclo: 0` representa uma sessão com estado de comando e sem ciclo
concluído. Os ciclos da planta continuam positivos. A última solicitação guarda
seu ciclo de origem, ID e percentuais. Esse arquivo registra somente a sessão
corrente e a última solicitação.

A reserva é persistida antes da publicação. Se a execução for interrompida, o
controlador recupera o pedido com o mesmo ID e percentuais. Se o JSON já contiver
o pedido recuperado, ele é mantido. A confirmação usa `ultimo_comando` da mesma
sessão. Um ID observado maior que o pendente encerra a pendência sem comprovar
a aceitação do pedido anterior. A troca de sessão descarta o estado da anterior.

Telemetria, comando e estado são publicados atomicamente por arquivo. O protocolo
de reserva protege a identidade do pedido entre escritas. Os três arquivos
não formam uma transação e a renomeação não garante durabilidade após queda
de energia.

## 9. Modelagem orientada a objetos

A arquitetura do controlador utiliza classes com
responsabilidades separadas.

### 9.1. Classes do controlador

| Classe ou estrutura | Responsabilidade |
|---|---|
| Medicao | Representar e validar uma medição da planta. |
| DadosPlanta | Agrupar as informações de uma aquisição validada. |
| Aquisicao | Ler e validar o arquivo planta.json. |
| EstadoAquisicao | Identificar sessões e ciclos, registrar e persistir o último estado processado. |
| ValidadeTemporal | Verificar a idade das aquisições. |
| Telemetria | Serializar e publicar o snapshot validado e os alarmes ativos. |
| Atuacao | Encapsular percentuais finitos entre 0 e 100. |
| PoliticaControle | Definir o cálculo polimórfico de atuação. |
| PoliticaOnOff | Calcular a atuação com histerese. |
| PoliticaFaixas | Calcular a atuação em quatro faixas. |
| Comando | Representar e publicar uma solicitação identificada. |
| AvaliadorAlarmes e Alarme | Avaliar as medições operacionais e representar condições ativas. |

A função main coordena a execução do controlador,
delegando as responsabilidades às classes implementadas.

### 9.2. Diagrama de classes — Etapa 02

```mermaid
classDiagram
    class Medicao {
        -string tag_
        -string tipo_
        -optional~double~ valor_
        -string unidade_
        -string status_
        +tag()
        +tipo()
        +valor()
        +unidade()
        +status()
        +estaOperando() bool
    }

    class DadosPlanta {
        +int versao
        +string sessao
        +uint64_t ciclo
        +string timestamp
        +Medicao nivel
        +Medicao temperatura
        +double bombaAplicada
        +double aquecedorAplicado
        +uint64_t ultimoComando
        +optional~string~ erroComando
        +optional~string~ motivoSeguro
        +optional~string~ falhaSimulada
    }

    class Aquisicao {
        +lerArquivo(caminho)$ DadosPlanta
    }

    class EstadoAquisicao {
        -optional~Registro~ ultimoRegistro_
        +avaliar(sessao, ciclo) ResultadoCiclo
        +registrar(sessao, ciclo)
        +carregar(caminho)
        +salvar(caminho)
        +reconciliar(sessao, ciclo, ultimoComando)
        +reservarComando(sessao, ciclo, atuacao) Comando
        +pendente()
        +ultimoComandoConfirmado()
    }

    class ValidadeTemporal {
        +LIMITE_SEGUNDOS = 180$
        +avaliar(timestamp, agora)$ ResultadoTemporal
    }

    class Telemetria {
        +publicar(dados, caminho)$
    }

    class Atuacao {
        -double bomba_
        -double aquecedor_
        +bomba() double
        +aquecedor() double
    }

    class PoliticaControle {
        <<abstract>>
        +calcular(nivel, temperatura, aplicada)* Atuacao
    }

    class PoliticaOnOff {
        +calcular(nivel, temperatura, aplicada) Atuacao
    }

    class PoliticaFaixas {
        +calcular(nivel, temperatura, aplicada) Atuacao
    }

    class Registro {
        +string sessao
        +uint64_t ciclo
        +uint64_t confirmado
        +optional~Solicitacao~ solicitacao
    }

    class Solicitacao {
        +uint64_t ciclo
        +Comando comando
    }

    class Comando {
        -string sessao_
        -int64_t id_
        -Atuacao atuacao_
        +publicar(caminho)
    }

    class Alarme {
        +string codigo
        +string mensagem
        +string severidade
    }

    class AvaliadorAlarmes {
        +avaliar(nivel, temperatura)$ vector~Alarme~
    }

    PoliticaControle <|-- PoliticaOnOff
    PoliticaControle <|-- PoliticaFaixas
    PoliticaControle ..> Atuacao : calcula
    EstadoAquisicao *-- "0..1" Registro
    Registro *-- "0..1" Solicitacao
    Solicitacao *-- Comando
    Comando *-- Atuacao
    Telemetria ..> AvaliadorAlarmes
    AvaliadorAlarmes ..> Medicao : consulta
    AvaliadorAlarmes ..> Alarme : produz
    DadosPlanta *-- "2" Medicao
    Aquisicao ..> DadosPlanta : produz
    Telemetria ..> DadosPlanta : utiliza
```

### 9.3. Fluxo por aquisição

```mermaid
flowchart TD
    A["planta.json"] --> B{"Aquisição válida e recente?"}
    B -->|Não| X["Diagnosticar falha"]
    B -->|Sim| C{"Sessão e ciclo"}
    C -->|Repetido| H["Ignorar aquisição"]
    C -->|Regressivo| X
    C -->|Novo| D["Reconciliar confirmação e pendência"]
    D --> E["Avaliar alarmes e publicar telemetria"]
    E --> F{"Ambos os sensores operam?"}
    F -->|Não| K["Registrar ciclo concluído e salvar"]
    F -->|Sim| G{"Pedido pendente?"}
    G -->|Sim| J["Recuperar e publicar se necessário"]
    G -->|Não| I["Calcular, reservar e salvar"]
    I --> L["Publicar comando"]
    J --> K
    L --> K
```

A planta confirma o pedido posteriormente no próprio snapshot. A telemetria
preserva a atuação observada, inclusive quando há um pedido aguardando resposta.

## 10. Validação da Etapa 01

A implementação foi verificada por meio dos testes
oficiais fornecidos pelo professor e dos testes
autorais desenvolvidos em C++.

Resultados:

- 15 testes oficiais aprovados.
- 7 executáveis autorais C++ aprovados.
- Cobertura de linhas C++: 85,9%.
- Cobertura de funções C++: 100%.
- Cobertura de ramificações C++: 48,5%.

Também foram realizadas verificações manuais da
persistência, identificação de ciclos repetidos,
reinício da planta, rejeição de ciclos regressivos,
validade temporal e execução contínua.

## 11. Validação da Etapa 02

O README registra os resultados oficiais, autorais e de cobertura. A integração
local executou ambos os processos separadamente para as duas políticas,
observou confirmações, expiração e reinícios e verificou falhas induzidas e
alarmes em snapshots controlados.

## 12. Supervisório — Etapa 03

| Componente | Responsabilidade |
|---|---|
| `LeitorTelemetria` | Abrir e validar `telemetria.json` conforme o contrato v1, calcular idade em UTC e propagar falhas de acesso. |
| `LeituraTelemetria` | Transportar o snapshot validado e a idade. A propriedade `obsoleta` indica idade superior a 180 s. |
| `RepositorioHistorico` | Persistir a primeira observação de cada par sessão/ciclo e consultar os snapshots. |
| `supervisor/app.py` | Coordenar leitura, histórico e interface Streamlit, com diagnósticos de arquivo e de banco. |
| `supervisor/apresentacao_historico.py` | Converter os registros consultados em gráficos Altair e em CSV. |

O limite de 180 segundos classifica a idade da aquisição no supervisório.
Um timestamp futuro é rejeitado. Um snapshot antigo válido é identificado
como antigo e pode entrar no histórico. Nenhum valor é reaproveitado como
medição atual quando o sensor está em falha.

`mostrar_snapshot()` exibe `ultimo_comando` como o último ID aceito pela
planta naquela sessão. Zero indica ausência de confirmação. Em dados
obsoletos, a confirmação é atribuída à última aquisição observada.
O campo opcional `falha_simulada` identifica a janela do cenário no painel.
Em dados obsoletos, ele é atribuído à última aquisição observada. Quando
há `motivo_seguro`, o painel informa a precedência do estado seguro.
O SQLite preserva o campo no JSON do snapshot e o CSV mantém suas colunas.

Os indicadores de bomba e aquecedor mostram a potência aplicada no
snapshot. Quando a atuação expira, o ID aceito permanece e a potência
pode voltar a zero.

A tabela `aquisicoes` tem chave primária composta por `sessao` e `ciclo`.
O ciclo é armazenado como texto decimal para preservar inteiros maiores que
o limite de `INTEGER` do SQLite e é reconstruído como inteiro na consulta.
`timestamp` guarda o instante UTC e `dados_json` conserva os demais campos
do contrato, incluindo os nulos. A inserção parametrizada ignora conflito
somente na chave composta. A consulta ordena por timestamp e, nos empates,
por sessão e valor numérico do ciclo.

O painel usa `st.fragment(run_every="2s")` para atualizar leituras e
histórico. O botão **Atualizar leitura** permite uma consulta imediata.
O histórico registra apenas snapshots observados pelo supervisório. Os
gráficos interrompem os trechos em falhas, lacunas de ciclo ou mudanças de
sessão. O CSV preserva status e alarmes e deixa valores numéricos ausentes
em branco. A lista completa é consultada em memória. Os gráficos usam
por padrão as 60 aquisições mais recentes da sessão atual. Também há
janelas de 30 e 120 aquisições. O histórico completo usa horário UTC e
abre na sessão mais recente, com seleção de outra sessão ou de todas.
Pontos isolados permanecem visíveis. A escala vertical geral usa a
faixa do sensor e a detalhada acompanha os valores exibidos. O CSV
exporta todos os registros consultados. O tanque do painel usa a
medição de LT-01 e CSS para animar a transição entre leituras válidas.
Se LT-01 estiver em falha, o painel indica indisponibilidade.

### 12.1. Diagrama de classes do supervisório

```mermaid
classDiagram
    class LeitorTelemetria {
        -Path _caminho
        -Callable _relogio
        +ler() LeituraTelemetria
    }
    class LeituraTelemetria {
        +dict dados
        +float idade_segundos
        +obsoleta bool
    }
    class RepositorioHistorico {
        -Path _caminho
        +registrar(leitura) bool
        +listar() list~dict~
    }
    class TelemetriaInvalida
    LeitorTelemetria ..> LeituraTelemetria : produz
    LeitorTelemetria ..> TelemetriaInvalida : sinaliza
    RepositorioHistorico ..> LeituraTelemetria : recebe
```

### 12.2. Fluxo entre processos

```mermaid
sequenceDiagram
    participant P as Planta Python
    participant A as planta.json
    participant C as Controlador C++
    participant O as comando_planta.json
    participant T as telemetria.json
    participant S as Supervisório Streamlit
    participant B as historico.sqlite3
    P->>A: Publica aquisição e último ID aceito
    C->>A: Lê e valida o snapshot
    C->>T: Publica aquisição validada e alarmes
    opt Sensores operacionais e nova solicitação
        C->>O: Publica comando após salvar a reserva
        P->>O: Lê e valida a solicitação
        P->>A: Publica atuação aplicada e confirmação
    end
    S->>T: Lê e valida a cada atualização da tela
    opt Snapshot válido
        S->>B: Registra por sessão e ciclo
    end
    S->>B: Consulta histórico se disponível
    Note over S,B: Tabela, confirmação observada, alarmes, gráficos e CSV
```

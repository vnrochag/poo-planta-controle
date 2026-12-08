# Relatório Final — Sistema de Controle de Nível e Temperatura

**IFES — Campus Serra** · Engenharia de Controle e Automação  
**Disciplina:** Programação Orientada a Objetos  
**Integrantes:** vnrochag e zyacprogramador  
**Repositório:** [vnrochag/poo-planta-controle](https://github.com/vnrochag/poo-planta-controle)

## 1. Objetivo

Controlar automaticamente o nível (LT-01, em %) e a temperatura (TT-01, em °C) de um tanque didático. A bomba e o aquecedor atuam entre 0% e 100%. As referências de 70% e 30 °C orientam as escolhas de controle. O supervisório permite acompanhar as medições, a resposta do tanque e a recuperação após falhas.

## 2. Arquitetura e decisões técnicas

A separação em três processos permite iniciar, testar e reiniciar cada parte separadamente. A planta fornecida em **Python** mantém a simulação reproduzível por semente e permite configurar falhas com a biblioteca padrão. O controlador em **C++17**, linguagem prevista para essa parte, concentra a validação e o controle em classes testáveis com entradas conhecidas. O **Streamlit** permite apresentar a telemetria em Python e testar os elementos da tela com AppTest.

A planta publica `planta.json`. O controlador valida a aquisição, publica `comando_planta.json` e emite `telemetria.json` com os alarmes calculados pelo `AvaliadorAlarmes`. Cada JSON tem um único escritor e é publicado por substituição atômica. **Sessão e ciclo** identificam a aquisição, inclusive após reinício. O **timestamp UTC** permite medir sua idade. Aquisições com mais de 180 segundos são obsoletas.

O comando informa a potência **solicitada**. A planta registra em `ultimo_comando` o ID **aceito** e em `atuadores` a potência **aplicada**. Uma falha simulada pode fazer essas potências divergirem. Se faltar comando válido, se o arquivo for inválido ou se o comando expirar, o estado seguro tem prioridade e zera os dois atuadores. O prazo padrão é de cinco ciclos sem novo ID válido.

## 3. Padrões de projeto

- **Strategy.** A interface `PoliticaControle` permite alternar entre `PoliticaOnOff` e `PoliticaFaixas`. ON/OFF usa histerese para evitar alternâncias perto de um único limiar. Faixas usa potências discretas conforme a medição. Isso permite comparar duas respostas na mesma planta.
- **Command.** `Comando` reúne sessão, ID e potência solicitada. `EstadoAquisicao` persiste a reserva e reconcilia a solicitação com a confirmação da planta, permitindo recuperar o mesmo pedido após reinício.
- **Repository.** `RepositorioHistorico` concentra a gravação e a consulta em SQLite. O banco local mantém os snapshots após fechar a tela, sem um serviço externo. A chave sessão/ciclo evita duplicatas nas atualizações.

## 4. Funcionalidades e diferenciais

O painel atualiza a cada dois segundos e mostra um **tanque animado** a partir do nível medido, a temperatura, as potências aplicadas e o último ID aceito. Os cinco alarmes sinalizam nível baixo, crítico ou alto e temperatura baixa ou alta. O nível crítico aparece em vermelho. Os gráficos têm janelas de 30, 60 e 120 aquisições e histórico por sessão. Os dados registrados podem ser exportados em CSV.

O menu **`make planta`** oferece o modo normal e seis falhas opcionais. É possível travar a bomba ou o aquecedor individualmente, ou os dois juntos, em 0% ou 100%. No menu, as falhas começam no ciclo 30. Durante a janela, a potência forçada entra nas equações originais do tanque. Ao sair dela, a planta volta a seguir o comando válido. Assim se pode observar a diferença entre solicitação e execução, acompanhar alarmes simultâneos e comparar a recuperação com ON/OFF e Faixas em diretórios separados.

## 5. Resultados e validação

Na execução local de 07/12/2026, `make test ETAPA=03 PYTHON=.venv/bin/python` e `make cobertura ETAPA=03 PYTHON=.venv/bin/python` passaram com **19 testes oficiais, 53 casos autorais Python e 13 executáveis autorais C++**.

- **C++:** 92,7% de linhas, 100,0% de funções e 51,3% de ramificações.
- **Python:** 96,3% de instruções, 94,2% de ramificações e 95,9% combinados.

Os testes verificaram casos normais, fronteiras e falhas. As **12 combinações** dos seis cenários com as duas políticas confirmaram a potência aplicada, os alarmes e a recuperação. AppTest verificou a lógica do painel com telemetria produzida pelo controlador, incluindo histórico e indicação de falha. A validação desses cenários foi automatizada.

## 6. Limitações e conclusão

O tanque é um modelo didático, sem calibração física, resfriamento ativo ou esvaziamento controlado. Os arquivos mantêm apenas o snapshot mais recente. O SQLite registra as aquisições que o painel observou, com possíveis lacunas entre ciclos. A cobertura indica os caminhos executados e complementa as verificações de resultado.

O sistema permite comparar as estratégias e demonstrar, com a mesma planta, o ciclo de controle desde a solicitação até a atuação observada, incluindo falhas, alarmes e recuperação.

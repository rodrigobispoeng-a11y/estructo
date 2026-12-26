## 22/11/2026 — Processamento global com janela de andamento (travamento ao calcular)

Pedido do Eng. Rodrigo (22/11, 15h41 Cuiabá): «ao clicar em calcular ou nos botões verificar, o programa trava»;
complemento: «o dimensionamento do edifício sempre deve passar pelo processamento global; quero uma janela de
progresso e andamento».

Causa (reproduzida no edifício-modelo, sem tela):
- os Dimensionar (vigas, pilares, fundações) rodavam o cálculo na linha da interface: a janela congelava até o fim
  (vigas de um pavimento ~21 s; pilares mais de 10 min); cada botão refazia o pórtico (pilares, sapatas e blocos três
  vezes no Dimensionar fundações + pilares). Não é regressão dos merges do dia: a versão de 21/11 faz o mesmo;
- lentidão real na leitura dos esforços: `combinacoes.esforcos_combinados` e `deslocamento_combinado` chamavam
  `combinar` (soma da grelha inteira) em cada estação de cada barra só para conferir a superposição; e as buscas de
  barra, nó, offset e cargas eram lineares por estação. Grelha do Térreo do exemplo: de mais de 4 min para 16 s.

O que mudou:
- `estructo/execucao_global.py` (sem Qt): passos do global (pórtico uma vez, grelhas e vigas por pavimento, pilares
  lance a lance, sapatas, blocos), andamento por callback, cancelamento cooperativo, erro de um passo não derruba os
  outros. Não calcula nada novo: chama os processamentos já validados de cada frente.
- `estructo_ui/janelas/andamento.py`: janela de andamento (passos ○ ✱ ✓ ✗, barra do passo e do total, tempo, registro,
  Cancelar, «Fechar ao terminar sem erros» lembrado), cálculo numa `QThread`.
- Janela principal: Dimensionar vigas/pilares/fundações e o Processar (F5, depois do plano) passam pelo
  `processar_global`; os resultados voltam na linha da interface (Central, alturas de bloco pelos comandos D-428).
- `pilares.dimensionamento.dimensionar_pilares` e `vigas.processamento.processar_pavimento` ganharam `andamento`;
  `pilares_do_modelo.dimensionar`, `sapatas/blocos.processamento.processar` aceitam o pórtico pronto (`portico`).
- `analitico.combinacoes`: `_conferir_superposicao` (as mesmas recusas, sem somar) e índice por id guardado no
  snapshot (fora dos campos; hash e igualdade não mudam); `AnalysisSnapshot.no` com índice.

Testes: `tests/test_andamento_global.py` (mesmo resultado do processamento isolado com o pórtico resolvido uma vez,
cancelamento, pórtico que não monta, tela que segue respondendo durante o cálculo, Cancelar na janela, Dimensionar
pela janela de andamento, M = 4,375 kN·m da viga biapoiada sem somar a grelha). `test_aba_modelo`: o texto «em
construção» do plano saiu (o plano agora roda).

Pendências: lajes, escadas e demais grupos do plano ainda sem execução; o pavimento isolado roda as vigas pelo global;
a flecha (ELS) das vigas ainda leva segundos por viga (grelha fissurada resolvida por viga); o registro do último
global (`registrar_global`) ainda não é gravado.

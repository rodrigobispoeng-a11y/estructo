## 06/12/2026 — IU.F22: janelas de diálogo fechadas saem da memória

Rodada com a vigia de travamentos (pedido do Eng. Rodrigo, 06/12): cada janela de diálogo aberta por um comando
(Critérios, Dados do edifício, Unidades e as demais com `exec()`) continuava viva como filha da janela principal depois
de fechada. Critérios deixava ~2 mil widgets a cada abertura; 48 comandos somavam 26,5 mil widgets e 1055 janelas de
topo, e tudo que percorre os widgets (troca de tema, folha de estilo, foco) ficava mais lento com o uso.

- `JanelaPrincipal._liberar_janelas_fechadas`, ligada ao `executado` do registro de comandos: libera (`deleteLater`) o
  QDialog filho que nasceu desde o último comando, está escondido e que nenhum objeto Python guarda (atributo, lista,
  dicionário). Janela solta aberta por `show()` e escondida depois (seleção na planta) nasceu num comando anterior e fica.
- Medido na nuvem (edifício-modelo, 308 comandos em sequência): 6,8 mil widgets no fim; antes eram 26,5 mil já com 48.
  Criterios → Dados do edifício → Unidades repetidos: o total de widgets fica estável (3,5 mil / 2,1 mil / 1,8 mil).
- Sem mudança de desenho nem de cálculo.
- Teste: `tests/test_janelas_liberadas_iuf22.py`; `test_varredura_comandos` com o prefixo `protensao` (igual ao #1041).

## 20/12/2026 — JA.30: Central de critérios sem janela solta nas linhas com valores por edifício

Notebook (OBRA-7, 20/12, main eb3bea8 × ja28, `perfil_comando_janela.py` projeto.criterios_alterados n=7, 3 processos
de cada, alternados): comando P50 662–698 (main) × 674–707 ms (ja28), construtor ~405–417 ms nos dois. A obra tem só 15
sobrescritas, todas por edifício: o JA.28 (contas quadráticas) não pesa nela. No perfil da ja28, 0,297 s dos 0,456 s
do construtor nas 15 `LinhaCriterio`, com 0,146 s em 16 `setVisible` (~9 ms cada) e 0,123 s em 174 `addWidget`.

Causa: o botão «+n» (valores por edifício ou pavimento) recebia `setVisible(True)` ainda sem pai; o Qt cria então uma
janela própria do sistema para ele, desfeita logo depois no `addWidget`. Na vista «Todos» quase toda linha tem «+0»
(`setVisible(False)`, barato); no filtro «Alterados» de uma obra importada, toda linha tem «+1».

- `estructo_ui/janelas/criterios_cartoes.py`: o botão entra no layout e só então recebe `setVisible`.
- `estructo_ui/ferramenta_isolada.py`: o selo de unidades da `FaixaInfo` e o subtítulo do `CabecalhoFerramenta`, o
  mesmo defeito, achados com `medir_aberturas.py` SOLTAS=1 (18 selos em 9 calculadoras, 2 subtítulos; depois, só as
  próprias janelas das calculadoras e a miniatura da planta, que mostra fora da tela de propósito).
- `tools/bench/medir_aberturas.py`: SOLTAS=1 anota os widgets mostrados como janela do sistema sem serem janelas.
- `tools/bench/medir_criterios_alterados.py`: SO_EDIFICIO=1 (só valores no 1º edifício, como a OBRA-7).

Medidas (nuvem, xvfb, Mod-Padrao, 15 sobrescritas por edifício, 3 pares de processos alternados): construtor P50
86/76/85 → 47/70/59 ms; até a 1ª pintura 114/95/108 → 65/94/80 ms. Tela igual pixel a pixel
(`telas_iguais_janela.py`, 4 critérios por edifício, filtro Alterados). Seção oblíqua (selo de unidades) igual pixel a pixel
em 1366×768, abertura e as três abas. Teste novo (nenhum widget mostrado como janela; os dois falham na main). Testes
da Central e das calculadoras (68 + 314) passam. Sem mudança de tela.

Pendência: remedir no notebook.

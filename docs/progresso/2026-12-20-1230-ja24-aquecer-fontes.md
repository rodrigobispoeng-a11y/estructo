## 20/12/2026 — JA.24: fonte de reserva procurada numa linha à parte depois da partida

Notebook (20/12, ja21, processo novo sem obra, `tools/bench/fontes_primeira_vez.py`): calculadora de viga primeiro,
construtor 1071 ms (2ª 260 ms), com o tempo em `QScrollArea.setWidget` 0,44 s, `setVisible` 0,2 s e
`CampoNumerico.__init__` 0,16 s; símbolos primeiro, o «⚙» custa 558 ms para medir (os demais 0–2 ms) e o construtor
da viga cai para 322 ms. Com a obra aberta no app, a 1ª abertura da calculadora de viga era ~1,04 s e a 2ª 12 ms.

- `estructo_ui/aquecer_fontes.py`: `iniciar()` mede (`QFontMetrics.horizontalAdvance`) os símbolos usados nas janelas,
  na fonte da aplicação normal e em negrito, numa linha daemon.
- `app.py`: 1,5 s depois de mostrar a janela principal. `medir_aberturas.py` e `fontes_primeira_vez.py` ganham
  `AQUECER=1`.

Testes novos: a linha mede sem aviso do Qt, os símbolos dos cartões estão na lista, o app aquece depois do `show`. Na
nuvem o custo não aparece (Linux, fontconfig). Sem mudança de tela.

Notebook (20/12, ja24, 2 processos de cada, alternados): sem obra, 1º construtor da viga 844–874 → 366–403 ms (o
aquecimento leva ~545 ms na linha de fundo); com a OBRA-7 aberta (`medir_aberturas.py`, AQUECER=1), 1ª abertura da
calculadora de viga 672–728 → 378–408 ms; pilar e muro iguais. Blocos de detalhes (JA.23) da 2ª em diante: comando
P50 553 ms, construtor 384–445 ms; `abrir` da biblioteca de 22,5 MB 2ª–5ª 336–402 → 28–53 ms.

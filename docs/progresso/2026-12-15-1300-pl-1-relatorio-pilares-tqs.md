## 15/12/2026 — PL.1: relatório de pilares no layout do TQS, na pasta Pilares do pavimento

Pedido do Eng. Rodrigo (15/12, 11h50 UTC): relatórios de pilares idênticos aos do TQS, com o mesmo layout, além dos
já definidos (os relatórios R.1 «parecidos, não iguais» continuam), disponíveis na pasta do pavimento.

O que mudou
- `estructo/relatorios_pilares_tqs.py` (novo, sem Qt): as três páginas do relatório de pilares do TQS (referência
  privada `REF-RESUMO/relatorio-pilar*-tqs.png`): `tqs/pilares[/pav]`, `tqs/pilar/<id>[/pav]` e
  `tqs/lance/<id>/<n>[/pav]`, com a trilha «Pilares / Pilar P1 / Lance n». Cores medidas na captura do TQS
  (cabeçalho #4472C4, linhas #B4C6E7/#D9E2F3, barra de ρ verde/mostarda/laranja/vermelho em relação a 4 %), ícone
  de esbeltez com 1 a 3 barras (λ ≤ 35, ≤ 90, > 90), tf/tfm/kgf/cm² e ponto decimal. Combinações numeradas como o
  TQS com os casos abreviados (PP+PERM+ACID+VENT1). VSd/Vc pelo cortante do processamento (17.4.2.2); 2ª ordem «-»
  quando λ < 35 nas duas direções (λ1 ≥ 35, dispensa certa).
- `relatorios_resultados`: rota e trilha `tqs/…`. `relatorio_global`: imagens `rhotqs:` e `lambdatqs:`.
- `navegador`: subpasta «Pilares» do pavimento (depois de Lajes) com «Relatório de pilares» em Relatórios (página
  com só os lances do pavimento: o lance pertence à planta do topo, D-590) e Listagens vazia (PL.2); miniatura nova.
- `tools/bench/capturar_pl1.py`: capturas no edifício-exemplo.

Diferenças conhecidas em relação ao TQS: σ e ν com o maior Nd das combinações ELU (o TQS usa a combinação 1 de cargas
verticais e mostra ν arredondado para 0); o Estructo lista também as combinações VTN; «-» nas estações sem verificação.

Pendências: PL.2 (SELEC, CARPIL) e PL.3 (LISPIL).

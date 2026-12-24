## 23/12/2026 — VI.11e3r: negativo da bidirecional por faixa como o TQS (D-2643)

- Faixa junto da viga, nervuras e linha do pilar dimensionadas em separado (`lajes/negativos_bi.py`). A faixa da viga passa de −45 % (borda) e −16 %
  (continuidade) para no máximo −0,6 % do TQS; as nervuras, de até +90 % para a até 2 %.
- Placar com o FAN: 236 de 238 trechos a até 2 %; 2 ficam +5,8 % por levarem a armadura da outra ponta do apoio.
- Laje lisa com capitéis: deixa de parar por «não cabe na nervura».
- Apoio com unidirecional: a faixa da bidirecional recebe o que falta além do negativo que cruza a viga.
- Planta negativa: barras contadas junto da viga («4 N2 ø 8 C/9»), com as chamadas fora do cruzamento dos cantos.
- O critério nasce ligado. Os oráculos do negativo único por lado usam a fixture `negativo_do_lado_antes_d2643`.

Testes: `test_laje_nervurada_negativo_faixas_d2643.py`, com os valores do FAN.

Pendências: positivo da linha do pilar da laje lisa e carga nos cruzamentos (VI.11e3s).

Numeração: as dúvidas D-2690 e D-2691 desta frente viraram D-2641 e D-2642, e a nova nasce D-2643. Outra frente já tinha posto na main as D-2690 e
D-2691 das molas de fundação.

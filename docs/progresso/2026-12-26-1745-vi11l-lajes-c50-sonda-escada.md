## 26/12/2026 — VI.11l: lajes especiais em C50 e sonda da escada, comparadas com o TQS (D-3940 a D-3944, D-3879)

Item: VI.11l (`docs/roadmap/23-vi.md`).

- **Obras novas no TQS V26, processadas do zero, Modelo VI:** EST-OP-LAJES-C50 (`tools/obra_padrao_lajes_c50_tqs.py`: nervurada, treliçada, maciça lisa com capitel e nervurada lisa com capitel, tudo em C50,
  vãos de 5 a 8 m) e EST-SONDA-ESCADA (`tools/sonda_escada_tqs.py`: um lance e um patamar entre pilares, sem laje).
- **Lajes:** a ligação da nervura no pilar usa só a alma (D-3940) e a fileira de entrada do capitel fica fora quando a face é rente à nervura (D-3941). Placar do C50: de 62 para 0 linhas fora da meta em
  2.548, com a malha da Cobertura igual barra a barra.
- **Escada:** mola do último andar repetido (D-3942), canto do lance no nó do pilar (D-3943) e rigidez no plano do lance, com as transversais inclinadas com ele (D-3879, resolvida). EST-OP-ESCADA: de 41 para 2
  linhas fora; as duas são do P11, no lance que o patamar divide.
- **Obras-padrão anteriores:** OBRA-PADRÃO, LAJES, GEOMETRIA-2, NIVEIS, FUND-C50 e VAOS repetidas; nenhuma linha nova fora da meta.
- **Em aberto (D-3944, VI.11l2):** na laje lisa com capitel em C50 o TQS concentra o aço negativo numa faixa de 17,5 cm sobre o pilar, e o Estructo reparte em 1,52 m; o total do Estructo é maior e o pico, 30 % menor.
- **Ponte:** planta sem laje ganha os blocos vazios de desenho de lajes e de grelha, sem os quais a extração do TQS para.
- **Roteiro novo:** `tools/bench/rigidez_barras_rsx.py` tira do RSX a rigidez que o TQS usou em cada barra.
- **Recalcular:** edifícios no Modelo VI com escada de lances retos lisos ou com pavimento repetido no topo de um pilar; lajes nervuradas lisas, com ou sem capitel.
- Testes: `tests/test_c50_e_escada_vi11l.py`, `tests/test_obra_padrao_lajes_c50_vi11l.py`, `tests/test_escada_no_portico_vi11f6.py`.

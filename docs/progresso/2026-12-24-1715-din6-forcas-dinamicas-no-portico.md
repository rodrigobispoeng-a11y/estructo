## 24/12/2026 — DIN.6: forças dinâmicas do vento no pórtico como o TQS (EST-OP-DIN-16F)

- **Rodada:** o modelo de cargas de 20 pavimentos no TQS V26.8 do notebook, com a resposta dinâmica ligada pela janela dos dados do edifício.
- **Achado:** o TQS tira o Ca·A de cada piso da força estática e conta a altura desde o piso mais baixo do pórtico. Aqui a altura contava do terreno:
  o total ficava 0,9 % menor e o primeiro piso com vento, 29 %.
- **Mudança:** critério novo `vento_dinamica_area` («força estática», padrão, como o TQS; «fachada», a leitura anterior). O limite de 200 m de 9.1 usa a
  mesma altura do ξ.
- **Revisão independente:** as acelerações tinham mudado com o critério (0,1885 para 0,1869 m/s²); agora usam sempre a fachada, com teste. O
  Resumo estrutural diz de onde sai a área das forças.
- **Resultado:** forças por piso a 0,1 % do TQS, totais a 0,04 %; M1 11.743 × 11.739 tf·m; γz e FAVt a 0,001.
- **Diferença mantida:** com as forças ligadas, o TQS infla as acelerações de conforto em 1,628 (usa a carga já ampliada). O Eng. Rodrigo
  mandou manter as da norma (D-2761).
- **Testes:** `tests/test_vento_dinamico_din.py` (conta à mão do balanço e médias por piso da rodada como medida externa).
- **Roteiro:** `python -m tools.bench.gama_z_cargas --vento-dinamico`.
- **Pendências:** DIN.7, vento sintético do visualizador do TQS (D-2762).

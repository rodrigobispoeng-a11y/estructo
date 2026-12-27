## 26/12/2026 — VI.11k: edifício padrão com escada e reservatório, comparado com o TQS (D-3870 a D-3879)

Item: VI.11k (`docs/roadmap/23-vi.md`).

- **Obra nova:** EST-OP-ESCADA (`tools/obra_padrao_escada_tqs.py`), quatro pisos, Modelo VI, escada de dois lances com patamar em cada andar e reservatório elevado de
  concreto, os dois no pórtico. Montada e processada do zero no TQS V26, até pilares e sapatas.
- **Ponte:** a escada inteira vai ao TQS (D-3871): lances, patamares e viga do patamar no texto da planta, pisos auxiliares pela API. Os degraus vão em parcela própria e, quando o lance tem
  outra carga permanente, não voltam em dobro (D-3872).
- **Pórtico do Modelo VI, como o TQS:** ponta do lance articulada na viga (D-3873), linha do lance que entra no pilar apoiada nele (D-3874), canto da laje com duas ligações no
  pilar (D-3875), faixa da borda do lance só na planta com nervurada ou treliçada (D-3877), o lance como mesa da viga em que chega, só na rigidez (D-3878).
- **Vigas:** a viga do patamar usa a laje do nível dela como mesa; antes ficava sem mesa e o aço mínimo saía abaixo do TQS (D-3876).
- **Placar:** 41 linhas fora da meta apertada em 2.229 (34 de esforço, 6 de reação, 1 de viga com cortante de cálculo). Aço: 413 linhas, nenhuma fora; γz 4 de 4; tampa e fundo do
  reservatório sem linha fora.
- **Consistência:** o C-03 aceita o patamar em que chegam dois lances; com um só ele segue como erro.
- **Obras-padrão anteriores:** NIVEIS, PROTENDIDAS-5VI e OBLIQUA iguais linha a linha; NUCLEO com o pórtico idêntico barra a barra (placar não repetido); TRANS-5 muda com a D-3875 e segue
  sem linha fora em 5.115 (1.347 mais perto do TQS e 1.134 mais longe, diferenças pequenas).
- **Em aberto (D-3879):** o momento maior de P6 e P7, junto da escada, fica 4 a 6 % abaixo do TQS. Duas leituras da rigidez no plano foram testadas e, sozinhas, afastam.
- **Limites:** a água entra como carga na laje do fundo (D-3870); no TQS, P11 e P12 no TEP só trazem o trecho de baixo dos lances que o patamar divide, e para eles vale o CARPIL.
- **Recalcular:** edifícios no Modelo VI com escada de lances retos lisos, ou com canto reentrante de laje em pilar; edifícios com viga em nível auxiliar encostada em laje do mesmo nível.
- Testes: `tests/test_tqs_ponte_escada_vi11k.py`, `tests/test_escada_no_portico_vi11f6.py`, `tests/test_viga_do_patamar_mesa_d3876.py`,
  `tests/test_grelha_g11_canto_reentrante.py`, `tests/test_importar_ldf.py`.

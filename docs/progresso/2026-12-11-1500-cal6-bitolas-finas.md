## 11/12/2026 — CAL.6 calibração do detalhamento: ø8 nas vigas e porta-estribos (D-1825, D-1826, D-1827)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.6 (empilhada na CAL.5, #1338).
- Medição antes da fatia (nuvem, main + #1338): estribos da OBRA-2 já abaixo do TQS (741 × 835 kg); a sobra estava nas
  vigas pequenas com 2 ø10 onde o RELGER do TQS põe 2 ø8, e no porta-estribo ø10 fixo no código.
- Mudou: `vigas_bitolas_flexao` padrão com ø8 e critério `vigas_bitolas_finas_max_barras` = 2 (D-1825,
  `ParametrosArmacao.max_barras_finas`/`fina_demais` na seção, no reforço e no escalonamento); critério
  `vigas_bitola_porta_estribos` = ø8, nunca abaixo do estribo (D-1826, `porta_ao_menos_estribo`); critério
  `vigas_bitolas_finas_so_se_economizam` (D-1827): `armar_viga` arma com e sem as finas e fica a mais leve
  (`massa_kg`), registrando a escolha no memorial.
- Medido: OBRA-2 vigas 3 703 → 3 415 kg (TQS 3 887); OBRA-3 R02 3 097 → 2 892 kg (TQS 2 861); nenhum aviso novo.
- Teste: `tests/test_bitolas_finas_cal6_d1825.py` (As,mín 0,15 %·20·30 = 0,90 cm² → 2 ø8; 2 ø6,3 não serve; As 1,64 →
  4 ø8 sem o limite, 2 ø12,5 com ele; porta-estribo pelo critério e pelo estribo; a armação escolhida é a mais leve).
  Casos antigos com o detalhe de antes (juntar ferros, editor 27/11) fixam os critérios da CAL.5 no próprio caso.
- Pendências: ok visual (capturas V12, V206 da OBRA-2 e V315 da OBRA-3). Fila: juntar positivos iguais nos apoios
  internos (o TQS corre 2 ø8 C=1180 na V12; o Estructo para em cada apoio); trechos de estribos cortados nas cargas
  concentradas; grampos de suspensão do pilar que nasce na V107.

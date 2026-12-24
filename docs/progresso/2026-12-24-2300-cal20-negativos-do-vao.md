## 24/12/2026 — CAL.20: todo trecho negativo do vão armado e conferido (D-2707)

- Sintoma: V20 da Cobertura do edifício-exemplo com aviso de 19,03 kN·m negativos «sem barra» de s = 7,94 a 10,96 m.
- Causas: (1) o segundo negativo do vão não tinha seção de cálculo e ficava com 2 ø8 de porta-estribos (1,01 cm² < mínima de 1,35 cm²);
  (2) a conferência ignorava os critérios da armação e dizia que os 2 ø8 resistiam a zero; (3) nas vigas de 10 cm e nas baixas a
  capacidade era sempre zero; (4) toda viga com a armadura importada do TQS «resistia 0,00».
- Mudou: uma seção por trecho, uma barra corrida quando compensa, conferência com os critérios da armação, resíduo até 0,1 kN·m fora dos
  avisos, trecho sem nenhuma barra reprova a viga (VIG-12).
- Medido, aço das vigas pelo detalhamento do Estructo: edifício-exemplo 1557,9 para 1560,1 kg (muda a V20); OBRA-2 3690,8 para 3697,2 kg
  (V105 e V135); OBRA-3 2603,5 para 2612,0 kg (V301, V313, V322 e V323); OBRA-10 6751,8 para 6746,7 kg (8 vigas).
- Vigas com aviso de cobertura, com a armadura importada do TQS: OBRA-3 de 91 para 14 e OBRA-2 de 121 para 21, agora com o MRd delas.
- Revisão independente: achou dois casos em que o trecho ainda ficava abaixo da mínima (ligado a um apoio extremo de negativo desprezado;
  ponta fina do escalonamento). Corrigidos, com teste.
- Testes: `tests/test_vigas_zonas_negativas_do_vao_d2707.py`, contas à mão.
- Pendente: contar a armadura dupla e a seção de cada trecho na conferência (V116 e V124 da OBRA-2, V114 e V319 da OBRA-3, V205 da OBRA-10);
  passiva da V901 protendida da OBRA-3; textos de costela sobrepostos no apoio curto da V301 da OBRA-3 (já era assim).
- Aprovação visual: o Eng. Rodrigo aprovou em 24/12/2026 (23h17 UTC) as capturas de antes e depois.

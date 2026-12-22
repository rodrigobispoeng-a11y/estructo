## 11/12/2026 — VI.10b3i: ponta de viga sobre viga com torção própria fica contínua (D-1930)

- Achado da VT.2b (fissuração com a armadura do TQS, OBRA-2): 6 seções acima de 0,3 mm por momento frequente maior que
  o característico do TQS. V17 e V38 batem com o pórtico ELS do próprio TQS (PORTELS); a V138 tinha o ELU dobrado.
- Causa da V138: a V124 nasce na VPROT101 («TOR» 0,01, J × 100) e no TQS fica engastada nela pela torção; o Estructo
  punha a rótula da D-51 e a V124 descarregava na V138.
- `analitico/portico.py`: sem rótula quando a viga que recebe tem divisor de torção próprio menor que o critério.
- Teste `tests/test_portico_rotula_torcao_d1930.py` (conectividade, oráculos à mão). Testes do pórtico passam.
- OBRA-2: Mk+ a ±10 % 84 → 89 %; V138 89,9 → 47,7 (TQS 47,6), V124 Mk− 0 → −242 (TQS −248), V116 183 → 343 (TQS 335).
  OBRA-3 sem mudança.
- Pendência: VPROT101 (protendida) segue sem o Mk do TQS.

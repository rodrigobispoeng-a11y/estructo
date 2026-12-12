## 11/12/2026 — VI.10b4h: pórtico elástico fora da envoltória dos pilares com transição enrijecida

- O que mudou: `pilares_do_modelo.combinacoes_do_elastico` tira do pórtico elástico as combinações que o enrijecido
  também monta. Assim os pilares dimensionam pelo enrijecido e pelo VTN, como o TQS-Pilar, e o elástico fica só com o
  P-Δ. Critério novo `pilares_envoltoria_elastico_com_transicao` (Pilares: esforços), padrão não (D-2020, decidida
  pelo Eng. Rodrigo em cartão).
- OBRA-3 R02 (97 lances, com e sem): P10 16 → 14 ø10, P9 14 → 12 ø10, nenhum outro lance muda.
- Testes: `test_pilar_nascendo_carga.py` (novo teste D-2020), critérios, VTN e pilares que nascem em viga: passam.
- Pendências: fundações com o enrijecido; P16 Superior no método geral; desempenho do método geral.

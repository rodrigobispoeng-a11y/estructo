## 14/12/2026 — VI.11b: aço necessário dos pilares contínuo, como o «As nec.» do TQS (D-2233)

Thread «Igualar o aço dos pilares da obra-padrão ao TQS».

- Causa achada no 2º placar da obra-padrão (110 de 112 linhas «Aço necessário» dos pilares fora): o TQS dá o «As nec.»
  contínuo da ASFOCS (quase sempre o As,mín de 0,4 %·Ac) e o Estructo era comparado pelo As do ARRANJO (barras inteiras).
- Mudou: `estructo/pilares/as_necessario.py` (As,nec = máx(As,mín da 17.3.5.3.1; As,calc contínuo por bisseção sobre a
  área das barras do arranjo escolhido, nas seções verificadas do lance)); `comparar_pilares.LanceEstructo.as_nec_cm2`
  e a linha «Aço necessário» com ele; `tools/validar_obra.py --criterio` passa critério sim/não como bool (antes, um
  0/1 num critério sim/não era ignorado em silêncio).
- Teste: `tests/test_pilares_as_necessario_d2233.py` (oráculos à mão: compressão centrada C30, As,mín por Nd e por
  0,4 %·Ac; comparação do P11 30 × 30).
- 3º placar da obra-padrão (mesmo pacote do TQS): pilares · aço necessário 1 → 113 de 113 dentro; o resto igual ao 2º,
  salvo o As positivo das vigas (ver PR: mudança da main desde o 2º placar, D-2251).
- Pendente: pilares L/U (P1, P5) sem arranjo (2·As na emenda > 8 %) nos lances 2–8.

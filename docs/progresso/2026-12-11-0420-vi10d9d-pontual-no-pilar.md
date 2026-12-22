## 11/12/2026 — VI.10d9d: carga pontual sobre pilar entrava duas vezes no pórtico (reações da OBRA-4 × TQS)

- Achado ao procurar a permanente a mais da OBRA-4: no 06-TIPO o pórtico recebia 210,3 tf por andar, contra 203,0 da
  soma de cargas e 202,0 da grelha. As cargas pontuais do LDF sobre pilares de laje nervurada sem viga iam direto ao
  lance (D-461) e subiam de novo pela transferência, na ponta da barra de laje dentro do pilar.
- `analitico/cargas.py`: a carga sobre pilar com lance chegando à planta vai à ponta que é nó de apoio (ou de viga, ou
  ligada ao apoio por elo rígido), com o papel `carga_no_pilar`; `_juntar_cobertura` não soma parcelas de papéis
  diferentes. `analitico/transferencia.py`: desconta essas cargas do nó antes de levá-lo ao pórtico (D-1675).
- Medida (casos VTN, Estructo/TQS): ΣFZ 100,0 → 99,4 %; PP 100,6 %, permanente 99,9 → 98,6 %, acidental 95,0 %. A
  diferença restante de permanente e acidental é a sobreposição de larguras do TQS nas nervuradas (D-1076, erro
  conhecido; o projeto segue com a carga física, decisão do Eng. Rodrigo de 11/12/2026).
- Teste: `test_pontual_pilar_uma_vez_d1675.py` (oráculo à mão: 5 kN sobem 5 kN, antes 10).

## 12/12/2026 — VI.10d8l: ordem das barras de diafragma do TQS na OBRA-4

**Item:** VI.10d8l (frente obras reais × TQS, OBRA-4). Ramo `claude/vi10d8l-faixas-ordem-tqs`, sobre a main
(`e9b805a`, com o #1459).

**O que mudou**
- D-2018 (`portico_faixa_ordem_tqs`, padrão 1; `portico_faixa_angulo_oposto`, 165°): pilares soltos na ordem do nome,
  espera de quem tem um vizinho solto mais perto que a segunda faixa, segunda faixa sem o mínimo de 45° e fora do lado
  oposto. Substitui a D-2014 com o critério ligado. Código em `portico._faixas_na_ordem_do_tqs`.
- Os testes da D-1050 e da D-2014 fixam `portico_faixa_ordem_tqs` = 0 (são das regras antigas).

**Medido (OBRA-4, vento do TQS, módulo na convenção do TQS, nosso/TQS)**
- Faixas × barras tipo 0 do .POR: 26 só nossas + 54 só do TQS → 4 + 6 (234 de 240 iguais).
- Vento X nó a nó a 6,43 m: 0,86–1,07 → 0,88–1,00; fileira y = 72 m 1,07 → 1,00. Médias por piso 0,99–1,00.
- Torre: 0,99–1,00 nos dois ventos, igual à main (os «0,95–0,97» da fila já não se reproduziam com o #1459).
- Cortantes por pilar e reações do pódio no vento X a 1–3 % do TQS.

**Pendências (VI.10d8m):** faixa norte do pódio (y ≥ 83 m) a 0,88–0,95 no vento X, 0,04–0,09 mm abaixo do TQS com os
cortantes iguais: a deriva entre o PAX de 4,72 m e o piso de 6,43 m é menor (P em (15,5; 89,0) 0,08 × 0,13 mm); as 6
faixas restantes.

**Testes:** `tests/test_portico_faixa_ordem_tqs_d2018.py` (3); faixas D-1050/D-1960/D-2014 (55) e pórtico/estabilidade
(727) passando.

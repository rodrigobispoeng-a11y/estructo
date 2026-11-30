## 30/11/2026 — S.11e3g Verticais em dois pórticos, como o TQS (área dos pilares × 10 e VTN)

Item: S.11e3g (resíduo das cargas verticais na R2 em C30; D-1054 respondida pelo Eng. Rodrigo, «Como o TQS, com
envoltória»).

O que mudou:
- `portico.gerar`: com o critério novo `portico_vtn` (padrão 1), a área dos pilares nas verticais (ELU_vertical) do
  pórtico principal é × max(MULAXI, MULETR) (3 e 10 por padrão: × 10), como os casos verticais principais do TQS.
- `analitico/vtn.py`: o VTN, o mesmo pórtico com a área dos pilares (lances e lâminas) × MULAXI nas verticais, e a
  resolução dele (horizontais reaproveitados).
- `pilares_do_modelo.portico_resolvido` devolve também `.vtn`; o dimensionamento dos pilares toma a envoltória com as
  combinações do VTN marcadas «(VTN)» (`esforcos_do_vtn`; as de 2ª ordem pelo P-Δ ficam só no principal, como no
  TQS), e as vigas (`vigas.processamento`) também ganham os diagramas do VTN.
- Teste novo: `tests/test_portico_vtn_s11e3g.py` (encurtamento à mão nos dois pórticos, critério desligado, MULETR ≤
  MULAXI, envoltória dos pilares sem as combinações do P-Δ).

Na R2 (números na pasta privada): com × 10 o encurtamento e as normais dos pilares batem com o TQS (topo do P7 no PP
dentro de 1 %).

Pendências: S.11e3g2 (envoltória do VTN nas fundações); S.11e3h (momento do pilar de borda só com as verticais; a
inércia lateral das vigas como valor fixo de 10 m⁴, lida no .POR pela ponte, não muda esse momento: testado com 0,01 e
0,3 m⁴ fixos; 10 m⁴ deixa o sistema mal condicionado no solver).

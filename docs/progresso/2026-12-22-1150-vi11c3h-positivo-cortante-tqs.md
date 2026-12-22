## 22/12/2026 — VI.11c3h e VI.11c3i: d′ mínimo no positivo, Md+ nos 13 pontos e cortante até o eixo do pilar (D-2495, D-2496)

- **Item:** fila da frente A: Piso 2 V5 vão 5 (+) +1,1 % e momento do pré-dimensionamento do TQS (D-2494); na sequência, as Asw
  da geometria especial fora de 1 %.
- **Positivo (D-2495):** o RELDTFPS lista M, As e x, e o d′ que sai deles é máx(CG; 4,6 cm) em 46 de 46 vãos fora da
  mínima. Novo critério `vigas_d_cg_minimo_positivo` (sim) e `vigas_positivo_pontos_leitura` de 0 para 13; separadas, as
  duas regras se compensavam e cada uma piorava o placar. Corrige a nota da VI.11c3f («não é d′»).
- **Cortante (D-2496):** o VSd do TQS vem da tabela do RELDTVeT, com os pontos até o eixo do pilar interno e 1,015·V
  nele (234 de 246 envoltórias refeitas a 0,01 tf). Novo critério `vigas_cortante_eixo_apoio_tqs` (sim).
- **Pré-dimensionamento (D-2494):** fechada sem mudança no código; a escolha direta dá a bitola listada em 188 de 189 apoios.
- **Medido (linha a linha):** aço das vigas a 1 % obra-padrão 378 → 379/379; geometria especial 170 → 174/176. Esforços,
  reações, pilares e fundações iguais. Obra-padrão medida só nas vigas (`diag_vigas_obra.py`, com a folga das 3 casas).
- **Efeito em projeto:** aço de cálculo do positivo e estribos mudam pouco (até ~2 % na flexão; a Asw sobe ~4 % junto de
  pilar interno largo e cai onde há um pico de V junto do pilar). Os dois critérios desligam a regra.
- **Ferramentas:** `cg_minimo_reldtfps.py`, `cortante_reldtvet.py`, `bitola_apoio_reldtfng.py`.
- **Testes:** `tests/test_vigas_cg_minimo_positivo_d2495.py` e `tests/test_vigas_cortante_eixo_apoio_d2496.py` (contas à
  mão); `tests/test_vigas_positivo_pontos_d2492.py` com o novo padrão do critério.
- **Pendências:** largura do apoio P3 na Piso 1 V1 da geometria (0,20 × 0,40 m do TQS); Piso 1 V4 no P12 (D-2494).

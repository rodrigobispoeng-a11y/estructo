## 22/12/2026 — VI.11c3g: folga das 3 casas do .GRE no aço das vigas ligada por padrão (D-2493)

- **Item:** VI.11c3g, decisão do Eng. Rodrigo no cartão da D-2493 (22/12/2026): «Ligar por padrão».
- **Mudou:** `tools/validar_obra.py` passa a usar `GRUPOS_FOLGA_VARIANTE_ACO` por padrão (esforços, reações, flexão e
  cisalhamento das vigas); a opção `--folga-tres-casas-aco` deu lugar a `--sem-folga-tres-casas-aco`. Placar medido no
  VI.11c3f: aço das vigas a 1 % obra-padrão 280/281, geometria especial 131/132. Sem mudança de cálculo nem de desenho.
- **Testes:** `tests/test_folga_tres_casas_aco_d2493.py` (padrão ligado e o desligar pela linha de comando).
- **Pendências:** Piso 2 V5 vão 5 (+) 1,1 %; momento do pré-dimensionamento do TQS (D-2494).

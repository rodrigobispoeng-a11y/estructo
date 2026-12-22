## 22/12/2026 — PL.9: relatório de pilares completo pelos dados do PILAR.REP do TQS

- **O que mudou:** a página da combinação mostra o Sd/Rd de cada seção e o cálculo da 2ª ordem (ν, κ ou 1/r, M2); o quadro
  Cisalhamento abre a página do lance, com as combinações nas duas direções; σ e Ni são os da combinação só com as
  permanentes, como o TQS (D-2572 fechada). Só relatório: nenhum dimensionamento mudou (`Cortante` guarda também bw, d,
  NSd, MSd e M0, fora da comparação).
- **De onde veio:** o PILAR.REP, lido só para leitura (`docs/inventario/TQS-PILAR-REP.md`). Ele tem os dados, não o desenho da
  tela: o arranjo dessas partes segue o resto do relatório e falta conferir com o TQS (PL.10).
- **Oráculos:** 15.8.3.3.3 e 15.8.3.3.2 à mão, modelo I à mão, corpo livre do pilar na viga (53 kN de permanentes).
- **Conferência:** `tools/bench/comparar_pilar_rep.py` na obra-padrão.

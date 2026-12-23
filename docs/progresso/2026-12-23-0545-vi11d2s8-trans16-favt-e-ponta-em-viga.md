## 23/12/2026 — VI.11d2s8: linhas do TRANS-16 ainda fora do TQS

- **FAVt de cada pórtico (D-2623):** o 0,95·γz do vento saía do pórtico elástico e valia também para a transição enrijecida e para o VTN. Cada
  um passa a usar o seu, em vigas, pilares, sapatas e blocos. A 270°: 1,1685 e 1,1836, contra 1,168 e 1,183 do TQS.
- **Viga que termina em outra viga larga (D-2624, estava abaixo do TQS):** o negativo se lê no eixo da que recebe. As da V8 e da V6 da
  Transição na V1: 5,92 × 5,93 e 5,84 × 5,84 cm² (antes 5,23 na V8).
- **Reação mínima quase nula (D-2625):** a carga distribuída dentro do pilar entrava na soma dos saltos. V4 do Tipo 1 no P15: −0,21 → 0,59
  kN (TQS 0,71). Seis reações mínimas seguem fora da tolerância, com até 0,45 kN: restos de ~40 kN de peso menos ~40 kN de vento.
- **Medido no TRANS-16 (nuvem, só as vigas, sem a folga de três casas):** aço necessário 585 → 586 de 586 na meta, até 1 % do TQS 552 → 556;
  esforços até 1 % 857 → 859 de 894; reações 406 de 412 na meta.
- Roteiro novo: `tools/bench/favt_por_portico.py`.
- **P1 e P5 no lance 2 (seguem fora, a favor da segurança):** As nec. 19,44 × 18,70 e 18,58 × 17,50 cm². O FAVt não era a causa: mandam no VTN a
  270°, que já tinha o fator certo. Os esforços da seção batem com a LISPIL: P1 N 2 908 × 2 914 kN, M 147,6 × 147,8 e 124,0 × 122,6 kN·m; P5
  2 877 × 2 868, 149,3 × 149,3 e 120,2 × 118,1. Sobra a conta do As da seção no arranjo do TQS (VI.11d2s9). Os outros 303 lances estão na meta.
- Revisão independente: reprovou na 1ª rodada (FAVt não aplicável no VTN tirava o fator da viga, sem aviso); corrigido com teste.
- Pendente: placar inteiro do TRANS-16 no notebook (com a folga de três casas).

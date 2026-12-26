## 30/11/2026 — Q.5h6b CSFM contra os ensaios de Delalibera (2006)

- Item: Q.5h6b. Fontes enviadas pelo Eng. Rodrigo (PDFs em `privado/LIVROS/ensaios-blocos/`, fora do git):
  Delalibera (2006, tese EESC-USP), Blévot e Frémy (1967, tradução da IBRACON, só a Parte A: as tabelas dos ensaios
  estão na Parte B) e Miguel (2000, blocos de 3 estacas, fora do domínio desta conferência).
- O que mudou:
  - `docs/blocos/ensaios/delalibera-2006.csv`: os 10 blocos de 2 estacas sem excentricidade, com as tabelas da tese
    citadas (4.1, 4.3, 5.1, 5.40, 5.42, 5.44); fct = 0,9·fct,sp e Ec = αi·Eci,exp (NBR 6118:2023, 8.2.5 e 8.2.8);
    As pelo Ø efetivo medido (20,88 mm); d = h − 10 cm (estaca embutida 10 cm).
  - `csfm_ensaios.bloco`: estaca quadrada entra com o lado no 2D (largura no plano) e pelo círculo de mesma área no 3D.
  - `csfm_bloco.modelo_3d`: o tirante de cada fila virou linhas espalhadas na largura da estaca (uma por passo da
    malha). Achado do ensaio: com uma linha só no eixo, o bloco plano B35P25E25e0 dava 1 042 kN no 3D contra 1 579 no
    2D; a linha única abre deformação transversal e o kc2 da maior tração (D-711) derruba a biela. Agora 1 585 kN.
    Os testes `lento` do 3D (Schlaich e o bloco de 4 estacas) rodaram de novo e passam.
  - Testes: tabela conferida à mão contra a tese; CSFM 2D do lado seguro em cada ensaio (critério da D-712, `lento`,
    16 s); bloco plano igual no 2D e no 3D a 5 % (`lento`, 2 min).
- Quadro (malha H/10 no 2D, 0,05 m no 3D; Pu,ensaio/Pu,previsto):

  | Bloco | Pu,ensaio kN | CSFM 2D | CSFM 3D | Blévot (tirante) |
  |---|---|---|---|---|
  | B35P25E25e0 | 1 821 | 1,15 | 1,15 | 0,97 |
  | B35P25E25e0Asw,C | 1 880 | 1,33 | 1,33 | 1,00 |
  | B35P25E25e0Asw,0 | 1 406 | 1,00 | 1,00 | 0,75 |
  | B35P25E25e0CG | 1 263 | 1,01 | 1,01 | 0,84 |
  | B45P25E25e0 | 2 276 | 1,37 | 1,35 | 0,86 |
  | B45P25E25e0Asw,C | 3 055 | 1,82 | 1,78 | 1,16 |
  | B45P25E25e0Asw,0 | 2 090 | 1,24 | 1,22 | 0,79 |
  | B45P25E25e0CG | 2 270 | 1,51 | 1,48 | 1,08 |
  | B35P50E25e0 | 3 877 | 1,42 | 1,42 | 1,54 |
  | B45P50E25e0 | 4 175 | 1,61 | 1,41 | 1,42 |
  | média (CV) | | 1,35 (0,19) | 1,31 (0,18) | 1,04 (0,26) |

  O CSFM fica do lado seguro em todos; o Blévot só pelo tirante passa da carga de ensaio em 6 dos 10 (os blocos
  romperam pela biela, que essa conta não confere). Os blocos com armadura complementar (Asw,C) resistem mais que o
  modelo, que não a tem.
- Pendências: Q.5h6c (4 estacas de Blévot e Frémy, Parte B; Mautoni 1972); D-712 (critério) aberta.

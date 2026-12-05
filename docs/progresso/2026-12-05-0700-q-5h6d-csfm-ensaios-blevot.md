## 05/12/2026 — Q.5h6d CSFM 3D contra os blocos de 4 estacas de Blévot e Frémy (1967)

- Item: Q.5h6d. Fonte: Blévot e Frémy (1967), relatório final com anexos (CEBTP), anexo 4 (colunas 1 a 18), e o
  artigo (Annales ITBTP, 1967) para a geometria da série em escala real. PDFs em `privado/LIVROS/ensaios-blocos/`,
  fora do git; no repositório só os números.
- O que mudou:
  - `csfm_bloco.modelo_3d(..., as_malha=, n_malha=, as_diag=, phi2=, d_linha2=)`: segunda camada de armadura na cota
    d2 com a malha central (`_malha_central`: n barras por direção no vão livre entre as estacas, ρef com a largura do
    espaçamento) e as barras nas diagonais (`_diagonais`: de estaca a estaca oposta até a face, espalhadas na largura
    da estaca). Sem essas armaduras nada muda.
  - `csfm_ensaios`: campos e colunas opcionais da segunda camada (`malha_cm2`, `n_malha`, `diag_cm2`, `phi2_mm`,
    `d_linha2_cm`); Blévot de 4 estacas com lados e diagonais (H = Rd + √2·Rs).
  - `docs/blocos/ensaios/blevot-1967.csv`: os 8 blocos da série 4N (pilar 50 × 50, estacas 35 × 35 a 1,20 m, h = 75 e
    100 cm). D-714: planta 1,75 × 1,75 m (hipótese), um aço só com o menor escoamento dos grupos, posição da malha,
    barra lisa com a lei de aderência da nervurada.
  - Testes (oráculos à mão): tabela conferida (conversões de t, kg/cm² e kg/mm²), posições e ρef da malha central,
    pontas das diagonais, Blévot com diagonais (5 768 kN); `lento`: 4N4bis com razão ≥ 0,95 e pico.
- Quadro (3D, malha H/10: 0,075 e 0,10 m; Pu,ensaio/Pu,previsto; Blévot só pelos tirantes, sem a malha):

  | Bloco | Armadura | Pu,ensaio kN | CSFM 3D kN | ens/CSFM | ens/Blévot |
  |---|---|---|---|---|---|
  | 4N1 | lisa, lados + malha | 6 865 | 6 106 | 1,12 | 1,38 |
  | 4N1bis | nervurada, lados + malha | 6 570 | 6 047 | 1,09 | 1,31 |
  | 4N2 | lisa, lados + diagonais | 5 472 | 6 264 | 0,87 | 0,95 |
  | 4N2bis | nervurada, lados + diagonais | 7 247 | 6 203 | 1,17 | 1,15 |
  | 4N3 | lisa, lados + malha | 6 374 | 6 318 | 1,01 | 1,28 |
  | 4N3bis | nervurada, lados + malha | 8 826 | 7 119 | 1,24 | 1,62 |
  | 4N4 | lisa, lados + diagonais | 7 384 | 7 685 | 0,96 | 1,00 |
  | 4N4bis | nervurada, lados + diagonais | 8 581 | 8 303 | 1,03 | 1,05 |
  | média | | | | 1,06 (CV 0,11) | 1,22 |

  Barra nervurada: média 1,13; barra lisa: 0,99. O 4N2 fica abaixo do critério da D-712 (0,87): o próprio relatório
  dá a esse bloco a menor razão Qu/Qe (1,09 na coluna 11) e o Blévot também passa dele; barra lisa sem ancoragem
  na ponta (o relatório fala em escorregamento). A lei de aderência da nervurada na barra lisa (D-714) é a suspeita.
- Sensibilidade da planta (D-714): o 4N4 com 1,85 × 1,85 m dá 7 688 kN contra 7 685 kN com 1,75 m (0,05 %).
- Revisor: reprovou o A' do 4N4 (19,53 no relatório; estava 19,63) e números de coluna no CSV e na D-714;
  corrigidos, 4N4 rodado de novo, hipótese do Blévot com diagonais e ρef da segunda camada na D-714.
- Tempo: 6 a 9 min por bloco na malha 0,10 m e 24 a 35 min na de 0,075 m (4 processos ao mesmo tempo).
- Pendências: Q.5h6e (séries em escala reduzida dos anexos 4 a 6; Mautoni); D-711, D-712, D-713 e D-714 abertas.

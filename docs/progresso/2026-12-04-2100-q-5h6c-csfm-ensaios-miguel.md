## 04/12/2026 — Q.5h6c CSFM 3D contra os blocos de 3 estacas de Miguel (2000)

- Item: Q.5h6c. Fonte: Miguel (2000), tese EESC-USP (PDF em `privado/LIVROS/ensaios-blocos/`, fora do git).
- O que mudou:
  - `csfm_bloco.lados_3d` e `modelo_3d(..., as_lado=)`: tirante sobre os lados do polígono das estacas, espalhado na
    largura da estaca, de face a face menos o cobrimento; a ponta recua até cair num elemento ativo (face inclinada em
    escada na malha ortogonal).
  - `csfm_bloco._grade`: um grupo de chaves a menos de h/4 vira uma só, no ponto médio (sugestão do revisor: ficar com
    a primeira aumentava o pilar dos B20 em 5 %). Achado: no bloco de cantos cortados o canto (0,173 m) caía
    a 2 mm da face do pilar (0,175 m); a fatia de elementos de 2 mm travava o Newton e o B30A1 parava em 1 086 kN sem
    queda. Com as chaves unidas: 1 976 kN, tirante escoado. Os testes `lento` do CSFM rodaram de novo e passam.
  - `csfm_ensaios`: blocos de 3 estacas (triângulo equilátero, contorno de cantos cortados `contorno_3_estacas`,
    coluna `borda_cm`) e Blévot de 3 estacas só pelo tirante (IBRACON v. 2, 14.4.4).
  - `docs/blocos/ensaios/miguel-2000.csv`: os 9 blocos (tab. 4.3, 4.5 e 5.1; fig. 4.1 e 4.2).
  - Testes: bloco sintético de 3 estacas entre a estimativa de Blévot (1 163,5 kN) e o limite superior (2 280,9 kN),
    com os três tirantes iguais; tabela e contorno conferidos à mão; união das chaves da malha.
- Quadro (3D; Pu,ensaio/Pu,previsto):

  | Bloco | Pu,ensaio kN | CSFM malha 0,10 | CSFM malha 0,07 | Blévot (tirante) |
  |---|---|---|---|---|
  | B20A1/1 | 1 512 | 0,90 | 0,96 | 1,17 |
  | B20A1/2 | 1 648 | 0,94 | 1,00 | 1,27 |
  | B30A1 | 1 909 | 0,97 | 1,02 | 1,48 |
  | B20A2 | 2 083 | 1,17 | | 1,61 |
  | B30A2 | 2 674 | 1,27 | | 2,07 |
  | B20A3 | 1 945 | 1,08 | | 1,50 |
  | B30A3 | 1 938 | 1,06 | | 1,50 |
  | B20A4 | 2 375 | 1,33 | | 1,84 |
  | B30A4 | 2 283 | 1,24 | | 1,77 |
  | média | | 1,11 | | 1,58 |

  A série A1 tem só o tirante, como o modelo; as A2 a A4 têm armadura secundária que o modelo não tem e resistem mais.
  Na malha de 0,10 m (h/6) o CSFM fica contra a segurança na A1 (até 10 %); na de 0,07 m (h/8,6) os três passam o
  critério da D-712 (≥ 0,95). Cada bloco na malha de 0,07 m leva 15 a 28 min, por isso os outros seis ficaram na de
  0,10 m (todos acima de 1,06).
- Pendências: Q.5h6d (4 estacas de Blévot e Frémy, Parte B; Mautoni 1972); D-711 e D-712 abertas; malha do 3D no
  quadro (Q.5h5) com h/8 ou mais fina.

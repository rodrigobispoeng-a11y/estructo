## 30/11/2026 — Q.5h6a roteiro dos ensaios de blocos no CSFM e parada na queda da fissuração

- Item: Q.5h6a (primeira parte da conferência do CSFM contra ensaios; os dados dos ensaios publicados ainda não estão
  no projeto: as teses da EESC e da UFRJ não abrem pela rede deste ambiente, os PDFs foram pedidos ao Eng. Rodrigo).
- O que mudou:
  - `csfm_ensaios.py` (novo): `Ensaio` (geometria, materiais medidos, carga de ruptura), materiais médios sem
    coeficientes (γc = γs = αcc = 1; ηfc e kc2 continuam), bloco de 2 ou 4 estacas, estaca quadrada pelo círculo de
    mesma área (D-251), carga de Blévot e Frémy só pelo tirante, `prever` no 2D ou no 3D e `ler_tabela` (CSV `;`).
  - `tools/csfm_ensaios.py`: roda a tabela e imprime Pu,ensaio/Pu,CSFM e Pu,ensaio/Pu,Blévot com média e CV.
  - `csfm_bloco.modelo_3d` e `carga_ultima_3d` aceitam concreto e aço próprios (o 2D já aceitava).
  - `csfm.calcular`, controle por deslocamento: a queda abaixo de 85 % do pico só conta enquanto a reação não volta a
    subir. Achado ao montar o roteiro: no bloco de 4 estacas com 2 cm² por fila, o primeiro passo elástico dava
    622 kN, a fissuração derrubava a reação para 287 kN e ela subia devagar; os 4 passos abaixo de 85 % paravam o
    cálculo e a carga última saía 622 kN com o tirante a 5 MPa. Com a regra nova: 1 006 kN, tirante escoado (malha
    0,20 m). Blocos com pouca armadura, como os de ensaio, caíam nesse erro.
  - `tests/test_blocos_csfm_ensaios.py`: materiais, estaca quadrada, Blévot à mão (561,90 kN nos dois casos),
    tabela, faixa da análise limite com valores médios no 2D (557,55 < Pu < 1 274,4 kN) e o caso da queda da
    fissuração (582,0 < Pu < 1 430,3 kN, tirante escoado no pico).
- Ordem: o Q.5h6a veio antes do Q.5h5 por escolha do Eng. Rodrigo no cartão de 30/11 (ensaios antes da linha 3D no
  quadro); a comparação com ensaios saiu do Q.5h5 e ficou no Q.5h6.
- Blévot da conferência sem o fator 1,15 das 2 estacas (previsão contra ruptura, não projeto).
- Os testes `lento` do CSFM já mesclados (Schlaich 2D e 3D, bloco de 4 estacas) rodaram de novo com a regra nova e passam.
- Pendências: Q.5h6b (tabela com os ensaios publicados, rodada, quadro e teste); D-711 fecha com os de 4 estacas.

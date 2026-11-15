## 15/11/2026 — P.7 ajustes: dobra do estribo e estribo suplementar dos pilares pela 011

- Pedidos do Eng. Rodrigo (15/11/2026 12h24 e 12h25 Cuiabá): «a dobra do estribo do pilar ainda está errada» e
  «verifique também o desenho do estribo suplementar».
- O que mudou (`estructo/aplicacoes/pilar_desenho.py`):
  - `_croqui_estribo`: o gancho do croqui segue a geometria medida no DXF 011 (D-355, atualização). A primeira perna
    tem o comprimento do lado curto, a 30° dele, e leva a cota do lado curto. A segunda perna tem 8,25 cm, a 90°. O
    estribo em pé é o deitado girado de 90°.
  - `_laco_grampo`: na seção, o estribo suplementar é um laço em volta das duas barras (meia volta em cada uma e pontas
    de 5 cm), não mais um traço reto.
  - O croqui do suplementar fica com as pontas embaixo, a medida em cima e a chamada embaixo, em duas linhas.
- Testes: `tests/test_pilar_croqui_011.py`, com oráculo das medidas da 011 feitas à mão.
- Capturas: `/mnt/project-files/estructo/capturas-P7/ajustes-pilares-gancho-suplementar-011.png` e
  `ajustes-pilares-gancho-suplementar-folha.png`.
- Pendências: D-355 (estribo em pé girado é hipótese); prancha com a armação dimensionada (cálculo de cerca de 2 h).

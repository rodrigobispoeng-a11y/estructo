## 11/12/2026 — VI.10b3g: verticais do VTN na torre da escada da OBRA-8 (D-1852, D-1853, D-1854)

- Item: VI.10b3g (thread «Igualar as verticais na torre da escada»; continuação da VI.10b3f, D-1851).
- Achado: no RSX do TQS (casos «- VTN») a base da torre recalca (P959/P957/P955 0,64/1,12/1,04 mm) e o P957 sai
  tracionado; no Estructo a base era travada. Três diferenças de modelo, todas conferidas no FOR0001.POR:
  1. D-1852: 13 pilares «NAS» sem AP da 00-TOPO-FUND, recebidos pelo baldrame («RP»), entravam «Vinculado no solo».
  2. D-1853: a ponta do baldrame V23 cai na borda do bloco B3, a 2,3 m do P3; o TQS liga à base do P3 por trecho
     rígido, o Estructo deixava solta.
  3. D-1854: a mola vertical do bloco («ELA TZ 331626» tf/m) era ignorada.
- Medida (OBRA-8, pórtico na nuvem, ~4,5 min): recalques da V327 no VTN (PP) 0,64/1,10/1,22 × TQS 0,71/1,10/1,14 mm;
  normal do topo da torre na ordem do TQS; V327 Mk+ 5,5 → 25,9 kN·m (TQS 17,0); V306 Mk+ 1,1 → 20,9 (TQS 9,6);
  TIPO_02 241 → 234 linhas dentro (o canto passou de abaixo a acima do TQS).
- Testes: tests/test_importar_nas_viga_planta_baixa_d1852.py, tests/test_portico_viga_na_borda_do_bloco_d1853.py,
  tests/test_importar_mola_do_bloco_d1854.py; importação, pórtico e ponte (test_tqs*, test_importar*, test_portico*)
  passam.
- Pendência: VI.10b3h (D-1855) a V327 fica 1,5× o TQS: mesa T no Estructo × retangular no .POR do TQS (só ela leva o
  PP de 8,7 a 7,6 kN·m; TQS 5,3–6,4) e o salto de momento no P957; normal do P955 no LAZER (V114); nó rígido do bloco
  com dois ou mais pilares.

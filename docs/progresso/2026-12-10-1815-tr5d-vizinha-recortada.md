## 10/12/2026 — TR.5d largura da vigota na borda da recortada (D-1455)

Thread «Passar as duas últimas treliçadas no VRd1». Das 122 treliçadas das 10 obras dos pacotes da emissão, 2 ficavam
acima do VRd1 depois da TR.5c:

- OBRA-9 Superior L210 (erro nosso): a vigota da borda de um retângulo da recortada levava meio intereixo do lado do
  outro retângulo (D-1455). Corrigido em `lajes/trelicada.larguras_das_vigotas(vizinhas=)` e
  `lajes/processamento._vizinhas_de_outro_retangulo`. V 20,5 → 7,9 kN (VRd1 10,6), adicional 2 ø16 → 2 ø8. Muda prancha
  (folha de armadura positiva da OBRA-9 Superior, só a L206 e a L210).
- OBRA-3 Cobertura L309 do pacote R00 (sem código): o .GRE/.RSX da R00 do TQS tem a mesma nervura de travamento
  apoiada na viga a 0,39 m do eixo (barra 1245) e a vigota com 2,38 tf CTNM na face (32,5 kN no ELU; nós 39,7), acima
  do VRd1 (16,6) e do VRd3 (25,0); a > 2d, sem redução da 17.4.1.2.1 b. Na R02 (a revisão emitida) essa nervura não
  existe e a L309 passa (V/VRd1 0,59, conferido com a importação da R02).

Censo: 120 → 121 de 122. Testes: `tests/test_trelicada_vizinha_recortada_tr5d.py` e os 24 arquivos de treliçadas.

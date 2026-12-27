## 27/12/2026 — MET.28l: raio do recorte no Tekla no perfil U e com o arco junto da mesa

- Data: 27/12/2026. Item: MET.28l.
- O raio do canto do recorte volta a ir ao Tekla em todos os perfis. Entre o fim do arco e a mesa ficam pelo menos 1,25 mm (`FOLGA_DO_ARCO`); o raio que não cabe vai menor.
  No U 200 × 75 × 4,75 com recorte de 20 mm, 14 mm no lugar dos 15 do 3D.
- Segunda rodada no Tekla 2025 (EST-TEKLA-01, sem salvar), 26 de 26 certas: o U com o canto vivo sai certo. No ensaio com um raio por viga, numa ponta só, a mesa saiu nos
  pontos medidos em todos os casos, mas no U com 15 mm (0,25 mm até a mesa) o volume ficou 14,8 cm³ maior, cerca de meia mesa do recorte; com 14 mm, não.
  Deu igual com o arco do Tekla e com o arco em lados retos, então a causa é a proximidade da mesa, e não o tipo de canto.
- Na primeira rodada, com 15 mm nas duas pontas, a mesa ficou inteira nas duas.
- O roteiro `tekla_muda_forma.py recorte` agora mede o arco também no U e compara o volume de cada viga.
- Rodada final, com raio nas duas pontas: 33 de 33 certas. No U com 14 mm, em 0° e 180°, a mesa sai, a alma vai a 3983,4 mm (conta 3983,3) e o volume é 7977,3 cm³ (7976,9 com o canto vivo).
- Pendência: nenhuma.

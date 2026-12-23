## 23/12/2026 — P.12f1: esquema em 3D cotado nas calculadoras

- **Pedido do Eng. Rodrigo (23/12/2026):** esquema 3D com as dimensões na calculadora, no padrão do editor de blocos de enchimento (CT.2),
  «e o mesmo para outras calculadoras». A calculadora de consolos citada no pedido ainda não existe (P.12e1): nasce com o esquema.
- **O que mudou:** viga, pilar, laje, escada, punção, sapata, bloco sobre estacas, estaca, muro e chumbamento ganham a vista isométrica
  cotada, em escala, redesenhada a cada campo, sem calcular. Na viga o 3D fica em cima da seção; nas outras, dois botões trocam entre o 3D
  e a figura que já existia. Pilar e muro abrem na figura plana (barras do resultado; cota do campo em edição destacada).
- **Como:** `janelas/esquema_3d.py` (prisma por contorno, ordem das faces, cotas; a cota e a projeção do CT.2 passaram para lá) e
  `janelas/cenas_calculadoras.py` (a cena de cada calculadora, com as medidas que a figura plana já guarda).
- **Hipóteses do desenho:** pilar esbelto (altura acima de três vezes o lado maior) sai interrompido com a cota real; a estaca muito fina
  ganha uma largura mínima; o comprimento do trecho de viga e de muro é só ilustrativo e não leva cota.
- **Testes:** `tests/test_esquema_3d_calculadoras_p12f.py`: cada cota da cena mede o que o texto diz; faces à vista e ordem do prisma.
- **Capturas:** `docs/capturas/P.12f1-*.png`.
- **Pendências:** P.12f2 (seção oblíqua, protendidas e alavanca). No pilar em U a espessura da alma e a da aba menor não levam cota no 3D (estão na seção).

## 26/12/2026 — BP.2d: T como banzo e viga na mesa de baixo do pilar

- Pilar de mesas diferentes: a viga se liga na mesa a que chega. A calculadora ganhou «Na mesa de baixo do perfil», o projeto separa os lugares das
  duas mesas em grupos, e a ligação importada fica desatualizada quando o pilar vira (D-3574). As ligações guardadas antes não mudam.
- Banzo T: na lista da treliça pronta, com o par dos dois lados da alma; na tesoura, com o de baixo virado; no nó calculado, com a chapa soldada de topo
  na ponta da alma (D-3576).
- Perfil apagado da biblioteca com a calculadora aberta vira aviso na tela; antes, erro solto.
- Oráculos: comprimentos, volumes e posições à mão; equilíbrio do nó; o pilar virado contra o mesmo pilar cadastrado com as mesas trocadas.
- Roteiro da conferência no Tekla: `tools/bench/tekla_perfis_do_escritorio.py`, testado só com a leitura simulada. A rodada de verdade é a BP.2e.
- Capturas: `docs/capturas/bp-2d-no-com-banzo-t.png`, `docs/capturas/bp-2d-trelica-com-banzo-t.png` e `docs/capturas/bp-2d-mesa-de-baixo.png`.
- D-3574 resolvida pelo Eng. Rodrigo: a força axial fica no centroide, como já estava.
- Pendência: rodada no Tekla (BP.2e).

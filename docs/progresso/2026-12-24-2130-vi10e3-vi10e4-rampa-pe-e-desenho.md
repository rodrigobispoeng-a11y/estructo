## 24/12/2026 — VI.10e3 e VI.10e4: carga do pé da rampa e rampa inclinada no desenho

- **VI.10e3 (D-2912, decidida pelo Eng. Rodrigo).** Metade do peso e das cargas da rampa de escada vai, na largura do pé, à
  planta ou ao nível auxiliar na cota dele. O TQS não leva; critério `rampa_carga_do_pe` para desligar. A planta só de vigas
  que recebe a ponta de uma escada passa a gerar grelha: a carga se perdia sem aviso, também nas escadas comuns.
- **VI.10e4.** `solidos.RampaNaVista`: malha com o topo no plano da rampa e espessura vertical h/cos α, no 3D, nas
  perspectivas e no IFC; os encontros com pilar, viga e laje são cortados em 3D, como os da escada. Nos cortes do pavimento e do
  edifício a seção e a vista saem como paralelogramo, não como a caixa. Na planta, a seta de descida e uma marca de
  nível em cada ponta. As cargas seguem pelo prisma em projeção (`solidos_da_laje`), como antes.
- **Ajustes pedidos pelo Eng. Rodrigo.** A rampa chega ao topo do patamar mesmo quando ele tem o DFS próprio (D-2913; só o
  desenho e o concreto; a análise fica nos vértices, como no .GRE do TQS). A seta fica no meio da largura, de borda a borda e no
  sentido da descida (a da escada continua subindo).
- **Textos da rampa e do patamar.** Título, h e «CD» giram com a rampa, embaixo da seta; as marcas de nível ficam aos lados deles ou,
  na rampa curta, em cima da seta. No patamar curto, a marca que caía sobre o título da viga vai para cima do título da laje.
- Efeito no quantitativo de fôrmas: o concreto da rampa passa de A·h a A·h/cos α.
- Testes: `tests/test_rampa_desenho_vi10e4.py` (caso à mão) e `tests/test_rampa_patamares_d2910.py`.
- Capturas: `docs/capturas/VI.10e4-planta.png`, `VI.10e4-3d.png` (caso sintético).
- Pendências: VI.10e5; o `.estr` importado antes da VI.10e2 não tem os dados da rampa e precisa ser importado de novo.

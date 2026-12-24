## 24/12/2026 — SE.6b1: tubulão no modelo, na planta e no 3D

- **O que mudou:** o tubulão é elemento do modelo (`elementos.Tubulao`, lista `pavimento.tubuloes`), com fuste e base circulares, altura da base,
  rodapé e desnível do topo. Fundações › Tubulão abre a janela com o corte cotado, o volume e os avisos; dois cliques editam.
- **Onde aparece:** planta (fuste e base tracejada, título, medidas e cotas), 3D, corte do edifício (só o fuste), planta de cargas (uma linha por
  tubulão, no eixo do fuste), locação, título da folha, painel de propriedades, IFC (`IfcFooting`, `CAISSON_FOUNDATION`) e catálogo de comandos
  (`criar_tubulao`).
- **Pórtico:** a ponta da viga que cai no fuste, longe do pilar, liga na base dele, como já era na sapata e no bloco (D-1853).
- **Avisos:** β, rodapé e altura da base (NBR 6122), fuste e profundidade na escavação manual (NR-18), classe do concreto pela agressividade, pilar
  fora do fuste.
- **Conferido:** volume à mão e pela malha fechada, ida e volta do arquivo e do IFC, comandos com desfazer; o hash do edifício sem tubulão não muda.
- **Revisão independente:** o tubulão faltava na planta de cargas e no corte; a janela arredondava medidas que ninguém tinha mudado. Corrigido, com teste.
- **Pendências:** o concreto do tubulão ainda não entra no quantitativo e o arranque do pilar ainda não vê o tubulão (SE.6c); molas no pórtico e
  verificação (SE.6b2). A bacia das bases na tela passou para a SE.10.
- **Capturas:** `docs/capturas/SE.6b1-*.png`. Roteiro: `tools/bench/capturar_se6b1.py`.

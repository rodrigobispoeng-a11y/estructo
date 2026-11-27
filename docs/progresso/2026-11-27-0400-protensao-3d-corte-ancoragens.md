## 27/11/2026 04h00 UTC — W.8a: corte da vista 3D pelas ancoragens da viga protendida

**Item:** retomada do 3D realista da viga protendida (#584 e #587 já mesclados em 23/11). Conferência na janela
«Ferros em 3D» da main atual (passiva realista P.4e3d2, cubo de vistas, luz realista).

**Achado:** o botão «Elevação» (e qualquer seção que passasse pela cunha) falhava com «polígono não triangulável».
Duas causas na cunha bipartida (`ancoragem_3d`):
- a ponta fina tinha o chanfro de 0,07 cm maior que a parede (r(c1) − furo ≈ 0,067 cm): o perfil se cruzava;
- as tampas da metade da cunha tinham vértices próprios (malha aberta, 178 arestas com um triângulo só), e o corte
  da vista 3D não fechava o anel da seção.

**O que mudou:** chanfro da ponta limitado à metade da parede; tampas presas aos vértices do perfil nas pontas do arco,
com a normal para fora. Todas as peças da ancoragem (ativa e passiva) passam a ser malhas fechadas.

**Testes (só do item):** `tests/test_protensao_w8_3d.py` (malha fechada, perfil simples com n − 2 triângulos, 57
planos de corte por peça) e `tests/test_protensao_grade.py`; os novos falham no código anterior.

**Capturas:** /mnt/project-files/estructo/viga-protendida-27-11/ (renderizadas na nuvem com FXAA desligado: o Mesa
da nuvem apaga a cena com FXAA; no Predator continua ligado).

**Pendências:** ok visual do Eng. Rodrigo; suíte completa depois do ok.

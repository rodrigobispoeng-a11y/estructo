# 22/11/2026 06h30 — Q.7: bloco flexível pelo modelo sólido (motor, dimensionamento, visualizador, validação)

Pedido do Eng. Rodrigo (thread «Fluxo completo blocos»): blocos sob vários pilares e sobre um número qualquer de
estacas (normalmente flexíveis), motor com visualizador de campo de tensões colorido, reações, cortes, revisão das
hipóteses do BlocoCalc e casos de validação para outros programas.

O que mudou:
- `estructo/fundacoes/blocos/solido.py`: sólido de 20 nós (R5); seções pelas forças nodais da parte isolada
  (equilíbrio exato); estacas poligonais; linhas extras na malha.
- `estructo/fundacoes/blocos/flexivel.py`: flexão inferior e superior por varredura, cortante na faixa b + d (CEB S2 e
  NBR 19.4.1), punção de pilares (C, C′ com desconto proporcional) e estacas, cortante local CEB 6.4.
- `estructo/fundacoes/blocos/campo.py` e `estructo_ui/blocos/campo_tensoes.py`: visualizador (σ3, σ1, componentes,
  von Mises, tensões principais, corte x/y com a seção colorida e as resultantes, deformada, faixas apagadas, malha,
  reações, valor máximo); botão «Sólido 3D e tensões…» no visualizador do bloco.
- `docs/blocos/REVISAO-BLOCOCALC-FLEXIVEL.md`, D-438, D-439, `docs/validacao/blocos-flexiveis/`.
- Testes: `test_blocos_solido.py` (patch, Timoshenko, simetria, Nokkentved, estática da seção, Bavaresco 2016),
  `test_blocos_flexivel.py`, `test_blocos_campo_tensoes.py`. Capturas `docs/capturas/Q7-*.png`.

Pendências: respostas da D-438 e D-439; integrar o dimensionamento flexível ao processamento e ao detalhamento
(armadura superior, faixas); malha mais fina sem perder tempo (precondicionador melhor que Jacobi).

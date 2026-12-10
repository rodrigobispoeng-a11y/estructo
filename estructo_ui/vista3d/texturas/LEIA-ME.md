# Texturas PBR das perspectivas (G.10)

Enviadas pelo Eng. Rodrigo em 27/11/2026 (pacotes 4K do Poly Haven, licença CC0: domínio público, uso comercial
livre, sem atribuição obrigatória). Reduzidas a 1024 px (a 300 dpi e 1:120 uma repetição de 2 m ocupa ~200 px no
papel) e convertidas do EXR: `cor.jpg` (albedo, sRGB), `normal.png` (normal OpenGL, espaço tangente) e
`rugosidade.png`.

| Pasta | Origem (Poly Haven) | Repetição adotada |
|---|---|---|
| `concreto_granular` | granular_concrete | 2 m (hipótese, D-595) |
| `concreto_desgastado` | concrete_floor_worn_001 | 2 m (hipótese, D-595) |
| `reboco` | plastered_wall_04 | 2 m (hipótese, D-595) |

## Aço das armaduras (preset «Armaduras», 10/12/2026)

`aco_laminado` não vem do Poly Haven: é gerada por `tools/gerar_textura_aco.py` (ruído fractal periódico, semente fixa;
carepa de laminação cinza-azulada, riscos de laminação e manchas leves de oxidação). Repetição adotada: 0,15 m.

## 05/12/2026 — Estilo de plotagem: EPS, hachura do pilar, título da viga e círculo do desnível

Pedidos do Eng. Rodrigo (05/12/2026 17h04–17h06 Cuiabá, thread «ESTILO DE PLOTAGEM»), na planta de fôrmas em modo de
plotagem (Ctrl+P):

- Bloco de EPS da laje treliçada: parte própria no esquema (`Cubeta.enchimento_trelicada`, situação da figura
  «enchimento_trelicada», mesma layer BLOCOEPS no DXF): cantos vivos, nível 9 no estado fôrmas e pena do nível 9 de
  0,10 mm (era 0,09; o nível 9 também é o do vizinho, da bolha do eixo e das hachuras de desnível).
- EPS da laje nervurada (`Cubeta.enchimento`, 17h14): pena fina na cor 8 (0,13 mm; era 1, 0,5 mm) e cantos arredondados
  como antes.
- Hachura do pilar que continua: na plotagem usa a pena impressa do nível da parte (antes 1 px cosmético); nível da
  parte no estado fôrmas passa de 8 (cinza, 0,13 mm) a 253 (cinza, 0,18 mm). Modelador e verificação não mudam.
- Título e dimensão da viga (e a seção do trecho): `FOLGA_TITULO_VIGA` de 1,0 para 2,0 unidades de anotação.
- Círculo do desnível do título: caneta cosmética de 1 px (antes 1 unidade de anotação, engrossava com o texto).

Teste: `tests/test_estilo_plotagem_05_12.py` (7). Testes de plotagem, planta, DXF e títulos: 1008 passaram.
Capturas (antes à esquerda, depois à direita): `docs/capturas/estilo-plotagem-trelicada.png` (L1/L2 do Tipo como
treliçada com EPS 40×100), `docs/capturas/estilo-plotagem-nervurada.png` (L3 com EPS) e
`docs/capturas/estilo-plotagem-titulo-desnivel.png`, só para as capturas.

Pendência: o LAYERST de fôrmas do escritório põe a camada BLOCOEPS na cor 8; quem exporta o DXF com essa tabela recebe 8.

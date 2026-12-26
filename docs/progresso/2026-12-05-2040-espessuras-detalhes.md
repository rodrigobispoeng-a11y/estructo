## 05/12/2026 — Espessuras de plotagem dos detalhamentos de armaduras

Pedido do Eng. Rodrigo (05/12/2026 20h23 Cuiabá, thread «ESTILO DE PLOTAGEM»), válido para todos os detalhamentos de
armaduras: textos e cotas impressos com 0,20 mm e ferros da cor 160 (camada FERRO) com 0,40 mm.

- `dxf_documento.espessura_do_nivel`: ferros da camada FERRO com 0,40 mm (era 0,35) e, pedido das 20h47, o contorno das
  seções em corte com 0,20 mm (era 0,35); barras e estribos na seção (FERROLONG) continuam com 0,35.
- Pedido das 20h47: o ARQUIVO DXF sai sem lineweight nas entidades (a espessura é a da layer e do CTB):
  `dxf_documento.gravar_sem_lineweight`, usado no DXF do detalhe, da folha e da planta de fôrmas. O DXF em memória
  continua com as espessuras, que o PDF e a folha na tela leem.
- `saida_folha`: `ESPESSURA_FERRO_PDF` 0,38 → 0,40 e `ESPESSURA_PADRAO_PDF` (textos e cotas) 0,21 → 0,20; a regra
  do PDF virou `espessura_impressa_mm` / `espessura_impressa_do_nivel`, usada também pelo editor.
- Editor do detalhe no modo de plotagem (Ctrl+P): os traços seguem a mesma regra do PDF (antes, a pena genérica do
  nível na tabela de conversão, 0,18 mm) e os textos em Romans saem com 0,20 mm (título com a pena do título).

Testes: `tests/test_espessuras_detalhes_05_12.py` (4); `test_muro_estilo_p17m` e `test_fatia_viga_grelha` atualizados para
as regras novas. Testes de folha, PDF, DXF, planta e editor: 2274 passaram.
Captura (antes à esquerda, depois à direita): `docs/capturas/espessuras-detalhes-plotagem.png` (P1=P4=P9, lances 7–8).

### 05/12/2026 21h59 — círculo do eixo sem hachura no modelador e na verificação

Pedido do Eng. Rodrigo: no modelador e na verificação o círculo do eixo fica sem hachura sólida (esquema padrão,
`Eixo.bolha` com hachura 0 nesses estados; era 251). A plotagem (fôrmas) continua com a hachura cinza-clara do nível 9.
Teste `test_bolha_eixo_22_11` atualizado. Captura: `docs/capturas/eixo-bolha-sem-hachura.png`.

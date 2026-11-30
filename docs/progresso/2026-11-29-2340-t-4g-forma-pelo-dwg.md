## 29/11/2026 — T.4g Fôrma do TQS lida direto do DWG nativo

Pedido: os edifícios de teste dos encontros de vigas (EST-ENC-…) foram processados no TQS do notebook, que tem licença
acadêmica e não exporta DXF; o DWG do TQS é formato próprio (nenhum conversor abre). O Eng. Rodrigo escolheu ler a
fôrma direto do DWG, como os ferros (`dwg_ferros`).

O que mudou:
- `estructo/tqs/formas_dwg.py`: `entidades_dwg` lê LINE, CIRCLE, TEXT e POLYLINE do DWG R10 do TQS, com o nível do TQS
  convertido no nome da camada do DXF (`NOMES_CAMADAS`); entidades próprias (IPOCOT) puladas.
- `formas_dxf`: `ler_formas` passa por `EntidadeForma` (DXF e DWG iguais) e aceita `.DWG`; `arquivo_de_formas` usa o
  DWG quando a planta não tem DXF; a conferência anota que as cotas do DWG não são conferidas.
- Formato no `docs/inventario/TQS-DWG-FERROS.md`.

Conferido no FOR0004 do edifício de conferência (cópia da nuvem): mesmas entidades do DXF exportado pelo TQS nas
camadas usadas e as mesmas 62 diferenças na conferência; só as 107 cotas ficam de fora.

Testes: `tests/test_tqs_formas_dwg_t4g.py` (6, arquivos sintéticos, oráculos no cabeçalho).

Pendências: decifrar a cotagem associativa (IPOCOT) se as cotas do DWG forem necessárias.

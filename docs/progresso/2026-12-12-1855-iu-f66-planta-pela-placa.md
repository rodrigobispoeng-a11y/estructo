## 12/12/2026 — IU.F66 (M1c): protótipo da planta pela placa de vídeo e ADR-0018

- `estructo_ui/desenho2d/placa_tracos.py`: itens do `QGraphicsScene` → registros da placa (traços em instâncias,
  triângulos dos preenchimentos com a regra par-ímpar, tracejado pela distância ao longo do caminho, hachuras do Qt,
  textos Romans pelos traços da fonte); o que fica com o Qt (camada transitória, itens que ignoram a escala).
- `estructo_ui/desenho2d/placa.py`: `CenaNaPlaca` (montagem em fatias, atualização só do que mudou, ordem do Qt como
  profundidade), `DesenhadorPlaca` (OpenGL 3.3, MSAA 4×, consulta de tempo sem `glFinish`, perda de contexto),
  `PintorPlaca` (paintEvent da vista; volta ao Qt sem 3.3 ou com erro). Desligado por padrão
  (`ESTRUCTO_PLANTA_PLACA=1` liga).
- `CenaPlanta`: avisa a placa dos itens postos e tirados e liga o `changed` só durante os eventos `MetaCall` da cena
  (o Qt trocava as regiões por «mudou tudo» ao tirar item ou mudar a geometria de item com caixa nula).
- `tools/medir_planta_placa.py`: Qt × placa numa obra (P50/P95, capturas de longe e de perto, lado a lado).
- Teste `test_planta_placa_m1c.py`: oráculos à mão das contas (subcaminhos, tracejado, área com furo, ordem,
  Romans) e oráculo da atualização por partes = montagem inteira nova depois de cada comando (registros e ordem
  dos itens que se tocam). O oráculo achou um erro de empilhamento (itens repostos pelo Qt): corrigido.
- Medidas na nuvem (llvmpipe, sem placa) no ADR-0018; capturas: 1,2–3,4 % de pixels com diferença > 48 (bordas).

Pendências: medida no notebook (RTX 3070) e numa Intel UHD; M3 (cada comando refaz ~1.000 itens na OBRA-7);
buffers por faixa; DPI por tela.

AGUARDA VALIDAÇÃO: aceite do ADR-0018 (planta desenhada pela placa de vídeo) pelo Eng. Rodrigo, depois da medida no
notebook.

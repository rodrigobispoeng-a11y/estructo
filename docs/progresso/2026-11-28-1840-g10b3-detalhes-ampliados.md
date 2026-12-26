## 28/11/2026 — G.10b3 Detalhes ampliados das perspectivas

Terceira fatia da G.10b (thread «Gerar perspectivas e detalhes ampliados»), no mesmo PR da G.10b1 e G.10b2 (#726).

O que mudou:
- `estructo/desenho/perspectivas_detalhes.py` (novo, sem Qt): regiões do modelo (contenções, escadas, reservatório),
  recorte das peças na caixa 3D (Clipper em planta, cotas), mapa de ocupação do papel para achar lugar livre
  (soma acumulada, numpy), moldura tracejada com dois cantos arredondados, retângulo da região e linha de ligação.
- `perspectivas_folha.documento`: os detalhes entram na folha geral (nível «Detalhes ampliados (tracejada)», ligação
  no nível das chamadas); cada imagem ampliada é uma figura com `recorte`, renderizada só com as peças cortadas.
- `perspectiva.Perspectiva.recorte` e critério `detalhes_ampliados` (0 a 4, padrão 2, fora da chave do PNG); campo
  na janela Estilo das perspectivas.
- Hipóteses em D-802.

Testes: `tests/test_perspectivas_detalhes.py` (recorte com furo e cotas, malha, regiões, moldura contínua, ligação,
lugar livre, documento com o detalhe do reservatório sem distorção e dentro da área, critério), janela em
`test_perspectiva_vtk.py`.

Capturas: `docs/capturas/G.10b3-*.png`.

Pendências: no exemplo a contenção não é ampliada (já aparece grande, D-802); rampa depende do elemento rampa.

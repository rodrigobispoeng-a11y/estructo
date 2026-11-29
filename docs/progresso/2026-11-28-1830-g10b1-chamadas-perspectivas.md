## 28/11/2026 — G.10b1 Chamadas automáticas nas perspectivas da estrutura

Frente reaberta pelo Eng. Rodrigo em 28/11/2026 (thread «Gerar perspectivas e detalhes ampliados»), fila G.10b no
HANDOFF. Referência: prancha 001-SCO-PE-TREL-PER-GERAL-R00 do escritório (fora do repositório).

O que mudou:
- `estructo/desenho/perspectivas_chamadas.py` (novo, sem Qt): alvos tirados do modelo (fachadas pelos pilares e
  vigas, com o nome da rua; pavimentos de reservatório/casa de máquinas; contenções; escadas), visibilidade pelo raio
  até a câmera contra os prismas extrudados (furos de laje respeitados), escolha do ponto mais perto da borda e
  arranjo dos textos fora da silhueta, sem texto × texto, linha × texto nem linha × linha (`sobreposicoes`).
- `perspectivas_folha.documento`: as chamadas entram como anotações «Chamada» (nível 8 «Chamadas», editáveis); a
  figura cresce com elas e a escala sobe até tudo caber.
- As imagens das perspectivas vão para baixo de tudo na ordem de desenho (SORTENTSTABLE), no DXF e no PDF.
- `EstiloPerspectiva`: `chamadas`, `fachadas` (lado → rua), `altura_chamada`; a chave do PNG guardado não muda com
  eles (`para_render`). Janela «Estilo das perspectivas» com o grupo «Chamadas».
- Hipóteses em D-800.

Testes: `tests/test_perspectivas_chamadas.py` (novo, oráculos de geometria analítica), `test_perspectivas_folha.py`
(ordem de desenho das imagens), `test_perspectiva_vtk.py` (janela).

Capturas: `docs/capturas/G.10b1-*.png`; lado a lado com a referência fora do repositório.

Pendências: fila G.10b2–G.10b5 no HANDOFF.

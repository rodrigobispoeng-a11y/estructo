## 08/12/2026 — EO.1 OBRA-3 R02, folha 001 (Perspectivas) no padrão do escritório

- Estilo padrão das perspectivas = entrega 001 do escritório (esquemático cinza, 4 quinas na ordem da entrega,
  «PERSPECTIVA DA ESTRUTURA n» com a letra da 1ª linha do título de fôrmas, títulos alinhados por coluna). O padrão
  anterior virou o estilo «Referência G.10».
- Bloco do Viewer 3D no alto da coluna do carimbo: imagem do celular (biblioteca particular), QR do link do modelo (ou
  o lugar marcado), INSTRUÇÕES e NOTA do «perspectivas.dxf» do escritório. NOTA antiga só com `nota`.
- Novos campos do estilo: `titulos_numerados`, `nota`, `ordem_vistas`, `bloco_viewer`. D-1333 (hipóteses).
- Testes: tests/test_perspectivas_folha001.py; os testes G.10 partem do estilo «Referência G.10».
- Pendente: escolha do estilo pelo Eng. Rodrigo (cartão), ok visual da folha 001, opções novas na janela do estilo.
- (15h19 Cuiabá) Rodrigo escolheu o preset 4: estilo «Ray tracing» (Mitsuba, «Externo, fundo branco») é o padrão,
  em projeção paralela (sensor orthographic, sem o corte no pé das vistas); janela do estilo com o preset, as
  amostras e as opções da folha (títulos, bloco do Viewer, nota antiga). OBRA-3: ~45 s pelas 4 quinas no processador.

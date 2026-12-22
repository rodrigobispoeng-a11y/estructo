## 11/12/2026 — EM.6: blocos da planta de fôrmas desenhados uma vez na folha

- A aba da folha desenha a planta pelo frontend do ezdxf, que explode cada INSERT (`virtual_entities` e a
  transformação de cada vértice). As cubetas da laje nervurada são um bloco só, inserido milhares de vezes com o mesmo
  giro. `desenho_vista._frontend_de_blocos`: o bloco é desenhado uma vez por nome, giro, escalas e propriedades
  herdadas (BYBLOCK); as outras inserções iguais copiam os itens do Qt deslocados. Recorte (XCLIP/dicionário de
  extensão), atributos, MINSERT e item que não se copia (ponto, imagem) continuam pelo ezdxf.
- Medida (OBRA-7, sem perfil, grupo da planta): garagem 4,85 → 0,53 s, lazer 4,97 → 0,71 s, térreo 2,89 → 0,61 s,
  tipo 1 1,76 → 0,45 s. 25 imagens (planta inteira a 6.000 px e 4 ampliações por planta, 5 plantas) iguais pixel a
  pixel. Itens comparados nas 14 plantas: iguais, fora 2 tracejados do térreo com a ponta de um traço 0,15 mm
  diferente (o ezdxf corta o traço nas coordenadas transformadas e o arredondamento muda com a posição; 0,003 mm no
  papel a 1:50). A prancha emitida (DXF e PDF) não passa por aqui.
- Teste: `tests/test_em6_blocos_uma_vez.py` (oráculo: o `Frontend` do ezdxf sem atalho; itens e imagem iguais; o
  tracejado com os mesmos traços até 0,5 mm; só uma exploração por grupo de inserções iguais).

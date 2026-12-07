## 07/12/2026 — DT.2/DT.3 Tracejados e categorias dos detalhes típicos

- Item: DT.2 (tipos de linha ESTILO_TQS_0004/0005 na prancha) e DT.3 (FOR-FURO-VIGA e categorias), thread «Ajustar
  tracejados e categorias dos detalhes típicos». Hipóteses em D-1313, D-1314, D-1315.
- O que mudou:
  - `saida_folha`: ESTILO_TQS_0004 (eixos, traço-dois-pontos) e 0005 (tracejada curta, nível 177) com o padrão de
    papel do TQS; antes saíam contínuos.
  - `padrao_tipicos.nivel_da_camada`: linha tracejada do TQS numa camada de nível contínuo vai para o nível tracejado
    do estilo (D-1313).
  - `padrao_tipicos.organizar` e `tools/padronizar_tipicos.py`: FOR-FURO-VIGA → FOR-JUNTA-01, categorias pelo
    conteúdo e na ordem da emissão, nomes em ordem natural, ids preservados (D-1314, D-1315).
- Testes: `tests/test_padrao_tipicos.py`.
- Pendências: regerar a biblioteca padrão com os DXFs do escritório e capturas antes/depois; detalhe de furo em viga.
- DT.2b (pedido do Eng. Rodrigo, 07/12/2026 14h49 Cuiabá: «substitua por linhas de chamada nativas do estructo»):
  `chamadas_tipicos.converter` troca, na importação no padrão de fôrmas, «texto + linha + seta» por chamadas nativas
  (502 nos 73 detalhes). Testes: `tests/test_chamadas_tipicos.py`. Hipótese D-1316.

- DT.2c (07/12): chamadas nativas com a forma do original: dobras (L a 90° e trechos inclinados mantidos),
  alinhamento das linhas, ligação do patamar (meio da linha k ou texto apoiado na linha) e pontas «Seta aberta» /
  «Sem ponta» (D-1317). Comparação original × regerado dos 73 típicos em det-tipicos/dt2c/.

- DT.2d (07/12/2026, pedido do Eng. Rodrigo às 17h13 Cuiabá): `chamadas_tipicos.afastar` tira setas e linhas de
  chamada de cima dos textos (ponta recua ou perna anda de lado até 4 mm) e o texto da chamada de cima das linhas e de
  outros textos (anda no patamar até 20 mm). Colisões na biblioteca: 39 → 2 linha×texto e 5 texto×linha, todas já no
  original (D-1318). Testes: `tests/test_chamadas_tipicos.py` (16).
- DT.2d (revisão): último recurso de `afastar` leva o texto à área livre mais próxima (até 30 mm) e desliza a ponta
  que cai sobre outro texto; corrige também os casos herdados do original. Varredura da biblioteca: zero sobreposições.

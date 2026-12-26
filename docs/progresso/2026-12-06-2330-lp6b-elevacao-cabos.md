## 06/12/2026 — LP.6b: elevação dos cabos e cortes das ancoragens das lajes protendidas na prancha

Frente «Lajes protendidas», fatia LP.6b (thread «Fazer a LP.6b das lajes protendidas»), empilhada no PR da LP.6
(#1050).

O que mudou:
- `lajes/elevacao_cabos.py` (novo, sem Qt e sem grelha): grupos de cabos iguais do pavimento com o perfil gravado,
  pontos cotados nas estações da planta (50 cm das pontas e de metro em metro), espessura da laje sob o cabo (RPU.alturas ou laje do
  pavimento), apoios atravessados, e as combinações de ancoragem para os cortes (pontas e placas).
- `lajes/elevacao_rpu.py`: `apoios_na_linha` (a busca de vigas e pilares ao longo de uma polilinha, que a
  `apoios_na_rpu` passa a usar).
- `aplicacoes/elevacao_cabos_desenho.py` (novo): documento «<pavimento> - Elevação dos cabos (cm)» com título 4 mm,
  escalas H 1:50 e V 1:20, um desenho por grupo «F5 (4X)» (laje, apoios com linha de interrupção, cabo no nível dos
  ferros, placa e cunha nas pontas, pontos com pontilhado, alturas verticais em fila, cadeia de distâncias) e, à
  direita, uma linha por feixe (1, 2, 3, 4… cordoalhas): a vista frontal das ancoragens (placas em pé lado a lado
  numa linha, bloco PROT-PLACA-FRONTAL, distâncias entre placas e alturas na laje) e o «Det. Fretagem» da ativa e da
  passiva em colunas fixas, o mesmo da calculadora de vigas protendidas (`protensao.desenho.detalhe_da_fretagem`, agora com título,
  nota e multiplicador parametrizados), em 1:15; vista frontal só com o feixe e 20 cm de cada lado; fundo da laje interrompido nos apoios; aviso quando a placa em pé não
  cabe na espessura; conferência `colisoes`.
- Detalhador `cabos_lajes`: a elevação logo depois da planta de cada pavimento.
- Critério novo `lajes_prot_escala_v_elevacao` (padrão 1:20, como o TQS).
- Testes: `tests/test_lajes_protendidas_elevacao.py` (8, oráculos à mão); o teste do detalhador da LP.6 passa a
  esperar os dois documentos.
- D-1235 (hipóteses); próxima dúvida D-1236.

Pendências:
- Comparar lado a lado com os DXFs L_3_7/L_3_9 do TQS (estão no notebook).
- Conferir as hipóteses de D-1235 (placas a 8 cm, transversais com 20 cm além do feixe) com o detalhe do escritório.

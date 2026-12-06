## 06/12/2026 — LP.6b: elevação dos cabos e cortes das ancoragens das lajes protendidas na prancha

Frente «Lajes protendidas», fatia LP.6b (thread «Fazer a LP.6b das lajes protendidas»), empilhada no PR da LP.6
(#1050).

O que mudou:
- `lajes/elevacao_cabos.py` (novo, sem Qt e sem grelha): grupos de cabos iguais do pavimento com o perfil gravado,
  pontos notáveis (pontas, fim dos retos, altos e baixos), espessura da laje sob o cabo (RPU.alturas ou laje do
  pavimento), apoios atravessados, e as combinações de ancoragem para os cortes (pontas e placas).
- `lajes/elevacao_rpu.py`: `apoios_na_linha` (a busca de vigas e pilares ao longo de uma polilinha, que a
  `apoios_na_rpu` passa a usar).
- `aplicacoes/elevacao_cabos_desenho.py` (novo): documento «<pavimento> - Elevação dos cabos (cm)» com título 4 mm,
  escalas H 1:50 e V 1:20, um desenho por grupo «F5 (4X)» (laje, apoios com linha de interrupção, cabo no nível dos
  ferros, placa e cunha nas pontas, pontos com pontilhado, alturas verticais em fila, cadeia de distâncias) e, à
  direita, os cortes das ancoragens ativa e passiva em 1:10 (nicho, placa, cunha, trombeta, cordoalha, cotas, notas);
  níveis 231–236; conferência `colisoes`.
- Detalhador `cabos_lajes`: a elevação logo depois da planta de cada pavimento.
- Critério novo `lajes_prot_escala_v_elevacao` (padrão 1:20, como o TQS).
- Testes: `tests/test_lajes_protendidas_elevacao.py` (7, oráculos à mão); o teste do detalhador da LP.6 passa a
  esperar os dois documentos.
- D-1235 (hipóteses); próxima dúvida D-1236.

Pendências:
- Comparar lado a lado com os DXFs L_3_7/L_3_9 do TQS (estão no notebook).
- LP.6c: fretagem das ancoragens de laje (21.2.3) no corte.

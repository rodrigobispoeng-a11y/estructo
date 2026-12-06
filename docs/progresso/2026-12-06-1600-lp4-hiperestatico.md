## 06/12/2026 — LP.4: hiperestático de protensão das lajes na grelha

Frente «Lajes protendidas», fatia LP.4 (thread «Calcular o hiperestático das lajes protendidas»).

O que mudou:
- `analitico/contrato.py`: `EngastamentoBarra` (curvatura livre por barra) e `AnalysisSnapshot.engastamentos`, fora do
  texto canônico quando vazio (hashes antigos iguais).
- `analitico/solver/nucleo.py` e `snapshot.py`: o engastamento entra nas forças nodais equivalentes do elemento
  (c e −c nas pontas); capacidade «engastamento_barra».
- `lajes/hiperestatico.py`: `calcular` (m1 = P∞·e ao longo da RPU, gravado em `RPU.hiperestatico`), `engastamentos`
  (mapeamento nas barras de laje), `com_hiperestatico`, `combinacoes_com_hiperestatico` (γp 1,2/0,9; serviço 1,0),
  `avisos`.
- `vigas/processamento.resolver_grelha`: a grelha das lajes leva o caso e as combinações quando há RPU calculada.
- Editor: Planta › Hiperestático › «Calcular hiperestático» ligado (confirmação, um Ctrl+Z); Geral › Combinação
  («Envoltória ELU» ou «HIPER») nos diagramas em planta; `lajes.visualizar.diagramas(combinacoes=...)`.
- Hipóteses em D-1159 (última da faixa D-1150..D-1159).

Testes: `tests/test_lajes_protendidas_hiperestatico.py` (oráculos à mão: contínua de 2 vãos com cabo reto,
Mhip = 1,5·P·e no apoio; com cabo parabólico, Mhip = P·a; combinações; mapeamento; hash; arquivo) e
`test_lajes_protendidas_editor.py::test_calcular_hiperestatico_pela_janela_e_diagrama_hiper`.

Pendências: hiperestático no ato (P0) e combinações ATOPRO; HIPER na lista da Elevação; conferir no TQS os momentos
HIPER em planta e o caso «Forças de alívio».

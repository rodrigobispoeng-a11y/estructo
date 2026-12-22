## 15/12/2026 — VI.11y altura útil com a bitola do estribo do próprio vão (D-2320)

- Vigas: o arranjo que dá a altura útil (D-2311/D-2317) usa a bitola do estribo do vão (antes, a dos critérios), como
  o CAD/Vigas do TQS: 287 de 287 CGs do RELGER da obra-padrão iguais (antes 284). Os estribos passam a ser
  dimensionados antes da flexão; os avisos do cortante continuam depois dos da flexão.
- Critério novo `vigas_d_estribo_do_vao`. `tools/bench/cg_arranjo_relger.py --estribo-do-vao`; `tools/bench/
  diag_vigas_obra.py --de <pkl> --par campo=valor` redimensiona do pickle com o código atual.
- Não muda o arranjo do desenho, só a As calculada. Pendente: D-2321 (espaçamento mínimo dos estribos do TQS).

## 26/12/2026 — BP.2c: T e I de mesas diferentes na Central

- Três tipos de seção novos do escritório: I soldado de mesas diferentes, T laminado e T soldado. Nenhum vem de fábrica, e a série só aparece nas
  listas quando há perfil cadastrado nela.
- Dimensionamento pela NBR 8800:2024: Rm no Cb do I de mesas diferentes, kc do T com a altura toda e o T no plano da mesa (D-3573).
- Ligações por elementos finitos e macros do 3D com a largura e a espessura de cada mesa; o T entra como viga (D-3574).
- Fabricação, CNC, IFC (`IfcAsymmetricIShapeProfileDef` e `IfcTShapeProfileDef`), Tekla com ida e volta e aviso na ida ao TQS (D-3575).
- Oráculos: WT7×26.5 do AISC, T cortado de W da tabela, contas à mão, equilíbrio das ligações e o Mcr do Anexo D contra a flambagem da casca, com
  até 5 % de diferença. Testes: `tests/test_i_mono_e_t_bp2c.py` e `tests/test_i_mono_e_t_saidas_bp2c.py`.
- Pendências: ok visual do Eng. Rodrigo e BP.2d em `docs/roadmap/56-bp.md`.

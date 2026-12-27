## 25/12/2026 — MET.20b1: viga e pilar em perfil de aço

- A viga e o lance do pilar guardam o perfil do catálogo. Medidas, planta, 3D, IFC (`IfcMaterialProfileSet`) e prévia saem dele. O nome do
  perfil é o texto de dimensão na planta.
- Na barra de opções e nas propriedades entram «Série» e «Perfil» no lugar de b e h; os campos que só servem ao concreto somem.
- No 3D, a viga para na mesa ou na alma do pilar e na alma da viga que a apoia, com a mesa recortada (D-3071).
- O aço sai dos quantitativos de concreto. A obra com perfil ainda não processa: aviso ACO-01, até a MET.20b2.
- Testes com contas à mão: `tests/test_edificio_metalico_met20b.py`.

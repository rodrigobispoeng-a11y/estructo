## 11/12/2026 — CA3D cortina atirantada completa no 3D do modelo e no IFC

- Decisão do Eng. Rodrigo (cartão de 11/12, «Concreto completo, sem solo»).
- `geometria/cortina_3d.py`: longarinas (prisma b × h da linha abaixo da viga, da face da 1ª à da última estaca,
  10 cm dentro da estaca), tirantes nas juntas (n = ⌈L/s_t⌉, D-780) com barra, perfuração e bainha no livre, bulbo
  translúcido e a cabeça em tamanho real (a do «Ferros em 3D»), por trecho da polilinha e lado contido.
- `solidos.solidos_da_cortina`: estaca até o pé calculado (lido do detalhamento gravado, só com a geometria de agora;
  o detalhe recusado ID.2 leva `dados_3d`); toco D-458 só sem cálculo.
- IFC: sólidos em malha (tirante, cabeça, sapata chanfrada, muro, escada, pilar inclinado) em IfcTriangulatedFaceSet
  em vez da extrusão da silhueta; tirante IfcTendon .BAR., cabeça IfcTendonAnchor, longarina IfcBeam «CE1 L1»;
  materiais de aço, calda e PEAD.
- Encontros e cortes do edifício deixam os tirantes de fora (malha inclinada).
- `tools/capturar.py`: `armaduras_3d_cortina` sem o crivo da recusa (o C12 saía vazio); nova `modelo_3d_cortina`.
- CA3D.3: `longarina.cobrimento_junto_da_espiral` pronto e testado, não aplicado: aguarda a D-782 (a).
- Testes: `test_cortina_ca3d.py` (13, oráculo à mão do C12). Capturas em capturas/CA3D/ (pasta do projeto).
- Pendências: D-782 (a); choques arranque × viga de coroamento e tirante × armadura da longarina; CA3D.5 se pedido.

## 26/12/2026 — AS.9a Fechamentos de telha e painéis

- Três macros na vista de trabalho: «Telhas da cobertura», «Telhas e painéis da parede» e «Steel deck e painéis», com produto do catálogo ou digitado
  (D-3580), chapas cortadas de apoio a apoio (D-3581), peso e avisos (D-3582, D-3583). As chapas aparecem no 3D, no IFC (IfcCovering) e no viewer.
- «Lista de chapas»: quantidade, medidas, corte, área, massa e arremates, com exportação em CSV.
- Oráculos: contas à mão de área, número de chapas, peso e volume no próprio teste.
- O núcleo em Rust mudou uma linha (a chapa não recorta nem é recortada): recompilar no notebook ao atualizar.
- Fila: AS.9b (prancha e lista na emissão), AS.9d (aberturas na cobertura, telha translúcida, fixadores) e a laje mista.
- Revisão independente: reprovou a chapa mais curta que a emenda, que travava a tela, e a troca do peso, que refazia o perfil das terças e não chegava à
  verga e ao peitoril das aberturas. Corrigidos, com testes.

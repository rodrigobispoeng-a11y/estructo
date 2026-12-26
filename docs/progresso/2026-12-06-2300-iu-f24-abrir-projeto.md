## 06/12/2026 — IU.F24: abrir projeto com a leitura e o 3D numa linha de cálculo

Rodada com a vigia de travamentos (pedido do Eng. Rodrigo, 06/12): abrir o edifício-modelo deixava a tela parada
~3,9 s na linha da interface (leitura do arquivo 0,8 s, recorte dos encontros do 3D 1,0 s, malha dos prismas 0,9 s e a
montagem das vistas).

- A leitura (`arquivo.abrir_detalhado`) e `cena3d.preparar` (recorte dos encontros e malha de cada prisma do primeiro
  edifício) rodam em `em_segundo_plano.executar(..., janela=False)`, por trás da janela «Abrir projeto» que já existia.
  As duas contas ficam guardadas pelo valor dos prismas; a cena montada depois na linha da interface as acha prontas,
  com o mesmo resultado (teste `test_abrir_preparado_iuf24`).
- `em_segundo_plano.executar` ganhou `janela=False` para quem já mostra a sua janela de andamento.
- Medido na nuvem: `definir_projeto` 2,9 → 0,8 s; vigia ao abrir 1,3 s + 0,5 s → 0,7 s (criação da vista VTK).
- Sem mudança de desenho nem de cálculo.

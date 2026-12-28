## 27/12/2026 — AS.11d: escada de longarina central e pé com cantoneiras

- Comando novo «Longarina central» (Estrutura metálica › Telhas, pisos e escadas): escada reta num tubo só, com degraus de chapa, grade ou madeira em balanço para os dois lados, suporte, placa do pé e ligação do
  topo em viga de aço ou de concreto. Contas do degrau, do suporte, do tubo com a torção da carga de um lado, do pé e do topo (D-4347).
- Escada reta e em L ou U: opção «Cantoneiras» no pé, com as contas (D-4346).
- Os chumbadores da placa do pé foram para os lados da longarina: antes o de trás encostava de 2 a 4 mm na mesa inclinada. Escada já lançada muda ao aplicar a macro de novo.
- «Conferir modelo»: parafuso logo além do corte inclinado de um tubo não é mais apontado como dentro dele.
- Revisão independente: seis correções antes do commit (chumbador fletido pelo graute, cortante da prancha em balanço, tração nas cantoneiras do pé, caminho da carga do primeiro degrau, bocel grande e espelho
  baixo).
- Testes: `tests/test_escada_central_as11d.py`. Capturas: `tools/bench/capturar_as11d.py`.
- Pendências: guarda-corpo na longarina central (AS.11f); vibração não verificada.

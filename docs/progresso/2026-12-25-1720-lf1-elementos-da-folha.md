## 25/12/2026 — LF.1 Elementos de cada folha na lista de emissão

Pedido do Eng. Rodrigo (25/12/2026): «No gerenciador de folhas de emissão, cada folha terá um submenu recolhido que
apresenta os elementos que fazem parte daquela folha».

- `estructo/desenho/elementos_da_folha.py`: os elementos da folha em grupos, das vistas dela e do que cada documento
  grava (nome do detalhe, lajes, peças, cabos), sem montar documentos.
- Ajuste do Eng. Rodrigo (25/12/2026 17h02 UTC): «Nas pranchas com plantas apenas, não indique os elementos
  nominalmente». A folha só com plantas (fôrmas, lajes, cabos) mostra «Plantas: <nome de cada uma>».
- `estructo_ui/janelas/tabela_de_folhas.py`: a seta de cada folha (e → / ← no teclado) abre a linha dos elementos;
  «Expandir todas» / «Recolher todas». Usada na lista de emissão e na janela Emitir; tudo nasce recolhido.
- Nenhuma prancha muda. OBRA-7 (90 folhas, 509 documentos), na nuvem: abrir a lista 66 a 93 ms (main 77 a 91),
  abrir os elementos de uma folha 11 a 34 ms, «Expandir todas» 0,3 s, nenhum documento montado (`tools/bench/capturar_lf1.py`).
- Capturas: `docs/capturas/LF.1-lista.png` e `LF.1-emitir.png`.
- Testes: `tests/test_elementos_da_folha_lf1.py`.

Pendências: ok visual do Eng. Rodrigo; os desenhos da estrutura metálica entram na lista quando o PR deles entrar.

## 27/12/2026 — AS.9l5: barras da laje sobre os apoios da viga mista contínua

**O que mudou**
- A prancha da laje de steel deck desenha as barras ao longo das vigas mistas, sobre os pilares, com posição, comprimento, quantidade e peso na lista, descontada a tela (D-4229).
- Nos perfis de mesa larga que atendem ao Anexo L da NBR 8800:2024, elas contam na resistência do apoio; nos outros só seguram a fissura. O relatório diz qual é o caso e por quê.
- O momento do apoio ganha um acréscimo de até 25 % pela rigidez das barras, tirado de pórticos resolvidos inteiros.
- Na mesma prancha, os textos das barras e os nomes das vigas da borda procuram um lugar livre melhor.

**Reprocessar:** as vigas mistas contínuas ou de ponta rígida, e emitir de novo a prancha da laje.

**Testes:** `tests/test_barras_viga_mista_as9l5.py`: o momento do W 200 × 86 com 4 ø8 à mão (323,9 kN·m) e por lamelas, a distorção, a fissura e a ancoragem à mão, 160 pórticos inteiros,
o lugar das barras, o edifício e a prancha.

**Capturas:** `docs/capturas/AS.9l5-planta.png` e `AS.9l5-canto.png` (`tools/bench/capturar_as9l5.py`).

**Pendências:** ok visual da prancha. Entra na pilha, depois do AS.9i8. A ligação da viga ao pilar não conta com as barras.

## 26/12/2026 — AS.9i: carga concentrada e punção na laje de steel deck

**O que mudou**
- A área de steel deck tem o grupo «Carga concentrada»: a força, o contato, a espessura do piso e se age junto com a sobrecarga (D-4122).
- A laje é verificada com a carga na pior posição de cada vão: momento, cortante, cisalhamento longitudinal, flecha e punção (NBR 8800:2024, N.3.1.4 e N.6).
- Quando a laje não passa só com o que o concreto espalha, o programa escolhe a armadura de distribuição. Ela sai no relatório, na janela da laje e na prancha de steel
  deck, com o peso no quadro.
- De partida a carga é zero e nada muda.

**Testes:** `tests/test_carga_concentrada_deck_as9i.py`, com as contas à mão.

**Pendências:** visual aprovado pelo Eng. Rodrigo em 26/12. A pilha do steel deck entra antes. Fila: AS.9l2 (vibração), AS.9l3 (viga contínua).

Capturas: `docs/capturas/AS.9i-*.png`, por `tools/bench/capturar_as9i.py`.

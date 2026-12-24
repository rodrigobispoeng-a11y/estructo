## 24/12/2026 — GD.30: a folha pintada uma vez também no Windows, e a OBRA-7 inteira na meta

- **Problema:** depois do GD.28 a folha ainda era pintada duas vezes ao abrir no Windows (na nuvem, uma). O sistema devolve as mudanças
  de tamanho das janelas nativas depois da montagem da aba, e a pintura já tinha voltado.
- **Correção** (`TelaInicialMixin._uma_pintura_ao_abrir`): a pintura volta na próxima volta do laço de eventos (`QTimer.singleShot(0)`).
  Se a montagem falhar, volta na hora. Dos sete jeitos comparados no notebook, os cinco que esperam o laço dão uma pintura.
- **Medida no notebook** (OBRA-7, janela real, 3 rodadas de cada lado, alternadas, sem CI nem TQS), mediana até a folha pintada: média das 14
  folhas 259 → 221 ms, locação 315 → 270, as duas fôrmas mais lentas 307 → 248 e 320 → 257. Nenhuma abertura passou de 272 ms
  (meta: 300). Telas iguais pelo hash nas 14 folhas.
- **Cuidado:** até a próxima volta do laço a área das abas não pinta; quem captura a janela logo depois de abrir chama `processEvents()` antes.
- **Testes:** `test_gd28_folha_pintada_uma_vez.py` (a volta da pintura, duas folhas seguidas, fechar antes de pintar). A pintura única no
  Windows só a medida do notebook mostra. Revisor independente: aprovado, ressalvas atendidas.

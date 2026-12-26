## 26/12/2026 — IU.RM1 Ribbon do edifício metálico

Pedido do Eng. Rodrigo (26/12/2026): «Organize os botões da ribbon para edifícios em estruturas metálicas».

- O grupo «Aço» da aba Modelo virou duas abas, só no edifício metálico. «Estrutura metálica»: Lançar, Cobertura, Pilares e paredes, Perfis, Modificar e
  Verificar. «Ligações e fabricação»: Ligações, Soldas, Conjuntos, Peças, e Pranchas e fábrica.
- Todos os comandos têm nome à vista em 1920; em 1366 só o grupo Modificar mostra ícones, e nenhum grupo vira menu.
- A ribbon do concreto não muda: captura idêntica ponto a ponto antes e depois, em 1920. Sem edifício aberto, os botões da metálica não aparecem.
- O lugar de cada comando fica em `ribbon_aco.py`, já com os de frentes ainda fora da main (posição, abertura, numerar, conferir). Limites na D-3560.
- Capturas: `docs/capturas/iu-rm1-antes.png`, `iu-rm1-depois.png` e `iu-rm1-depois-1366.png`.

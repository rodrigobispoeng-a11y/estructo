## 28/11/2026 — Perspectivas: visibilidade das chamadas 3,7 vezes mais rápida

Regra 14 (otimização), thread «Gerar perspectivas e detalhes ampliados», PR #726.

`perspectivas_chamadas.esconde` rejeita o prisma pela caixa em planta antes dos testes de polígono (exato: os testes
só dão verdadeiro dentro da caixa aumentada da tolerância `pg.TOL`). O documento das perspectivas do edifício-exemplo
caiu de 6,8 s para 1,8 s; saída bit a bit igual à de antes (todos os objetos, escala e figuras comparados).

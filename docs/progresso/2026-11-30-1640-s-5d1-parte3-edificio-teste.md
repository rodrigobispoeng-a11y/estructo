## 30/11/2026 — S.5d1 Parte 3 do edifício de teste (treliçadas e PavPlus)

Item: S.5d1 (preparo do S.5d; pedido do Eng. Rodrigo de fechar a fase S).

O que mudou:
- `tools/edificio_teste_tqs.py --parte3`: no Piso 3, L1 treliçada com vigotas em x, L2 com vigotas em y (enchimento
  de 12 cm no intereixo de 42 cm, capa de 4 cm) e L5 em PavPlus (fôrma Impacto 10+10, capa de 10 cm, vazios
  distribuídos fora das vigas e dos pilares). Fôrmas de teste, não de projeto.
- Teste: `tests/test_edificio_teste_tqs_parte3.py` (12 linhas de vigota a meio intereixo, no máximo 49 cubetas no
  painel, Σ reações do Permanente igual à do Piso 3 todo maciço).

Pendências: a ida da main ainda manda laje não maciça como maciça; a rodada no TQS (S.5d) é da frente PONTE, com a
ida do ramo v26c. Treliçada bidirecional (S.5b) só se o TQS a trouxer.

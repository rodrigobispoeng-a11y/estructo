## 13/12/2026 — IU.CH2 cota contínua segue a última cota feita

Pedido do Eng. Rodrigo (13/12/2026, ao aprovar o IU.CH1): «a cota contínua deve dar sequência à última cota feita e não
ser uma ferramenta extra. Ao fazer uma cota linear e então clicar em cota contínua, ela segue a sequência da cota
linear pedindo novos pontos.»

### O que mudou

- `estructo/desenho/cotas.py`: `cota_continuavel`, `ultima_cota_continuavel` (a preferida, senão a mais nova; pula a
  automática `auto|…` e a acumulada) e `sequencia_da_cota` (2º ponto, posição da linha, orientação).
- Modelador: `VistaPlanta.continuar_cota` ao ligar a Cota contínua; a janela guarda a última cota feita
  (`_ultima_cota`). Cota seguida sem cadeia entra na cadeia nova junto com o 1º elo (uma só diferença).
- Editores: `CotaContinua.preparar(doc)` segue a última cota linear do desenho; mesma regra da cadeia.
- `tests/test_pedidos_j15.py::test_cadeado_da_cota_continua_troca_a_cadeia`: o 1º elo da cadeia passa a ser a cota
  linear (a contínua não pede mais os três pontos quando há cota antes); a cota avulsa é feita depois. Mudança pela
  decisão do Rodrigo, os oráculos (cadeados, desfazer) são os mesmos.

### Conferência

- `tests/test_cota_continua_segue.py` (oráculo à mão: 200, 250, 250 cm na mesma linha e cadeia; um Ctrl+Z tira o 1º
  elo e a cadeia da cota linear; segue a última feita; editor igual). Testes de cotas vizinhos: 121 passaram.
- Capturas `docs/capturas/iu-ch2-*.png`.

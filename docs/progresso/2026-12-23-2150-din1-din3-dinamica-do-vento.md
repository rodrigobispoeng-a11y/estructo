## 23/12/2026 — DIN.1 e DIN.3: modos do edifício e vento com resposta dinâmica (NBR 6123:2023, seção 9)

- **Dados:** Figuras 20 a 25 digitalizadas (`tools/digitalizacao_xi/`, D-2760).
- **`estructo/cargas/vento_dinamico.py`:** Vp, ξ, modelo discreto de 9.4.3, aceleração e limite de conforto (9.6), limites de 9.1.
- **`estructo/analitico/dinamica_vento.py`:** modos do pórtico com a massa das cargas concentrada nos nós, participação em X, Y e torção, o modo de cada
  direção de vento, acelerações e as forças X̄ + X̂ por piso.
- **Núcleo:** `modos(..., concentrada=True)`: massa pela carga nodal equivalente com sinal; aceita cascas e superelementos.
- **Critérios (7):** `vento_analise_dinamica` (padrão «não») e `vento_dinamica_*`. No nível das forças, os casos de vento do pórtico levam a resposta dinâmica.
- **Medida:** modelo de cargas de 20 pavimentos (57 m, V0 45 m/s, categoria II): f = 0,314 Hz (Y) e 0,329 Hz (X); ξ 1,91 e 1,98; força total
  1,37 e 1,41 vezes a estática; cálculo em 0,7 s.
- **Testes:** `tests/test_vento_dinamico_din.py` (modelo discreto, modos do balanço, conforto e ξ com oráculo à mão ou lido a olho).
- **Pendências:** Resumo estrutural (DIN.2), vento sintético (DIN.4) e a rodada no TQS (DIN.5, D-2761).

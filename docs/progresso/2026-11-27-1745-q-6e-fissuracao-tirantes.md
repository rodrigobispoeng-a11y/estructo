## 27/11/2026 — Q.6e Abertura de fissuras nos tirantes do bloco

O que mudou:
- `estructo/fundacoes/blocos/fissuracao.py`: `abertura(t, n, φ, s, c, fck)` pela 17.3.3.2 (σs = T/As,ef no tirante;
  Acri = mín(s; 15φ)·(c + φ/2 + 7,5φ); η1 da tabela 8.2; Es = 210 GPa; limite padrão 0,3 mm da Tabela 13.4, CAA II
  e III, hipótese) e `tracoes_frequentes(bloco, combinações)`: maior tração de serviço por linha de tirantes nas
  combinações frequentes, pela mesma treliça do ELU.

Testes (`tests/test_blocos_fissuracao.py`): 5 ø16 a 15 cm com 300 kN, wk1 = 0,466 mm e wk2 = 0,250 mm à mão; s > 15φ
limita a largura; tração frequente de 243,75 kN pela fórmula de Blévot.

Pendências:
- Ligar à Central e à armação adotada junto com o fendilhamento (Q.6d), depois dos PRs #635 e #647.
- Achado ao escrever o teste: com os critérios padrão (tg θ mínima 0,57, solução elástica), a tração do tirante não
  sai proporcional a N (1500 contra 2000 kN: 2,3 %). Conferido depois (27/11): não é tolerância do SLSQP (o mínimo é o
  exato do NNLS e converge em 6 iterações); é o próprio modelo elástico, em que o EA do tirante vem de As = T/fyd e
  cresce com a carga, enquanto o das bielas é fixo (Ecs), e a carga migra entre os caminhos. Sem correção.

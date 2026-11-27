## 26/11/2026 — VI.0: plano de validação independente do TQS

Thread «Planejar validação independente do TQS», pedido do Eng. Rodrigo de 26/11/2026: validar o programa sem
depender só da comparação com o TQS, para que ele não fique «viciado» em critérios e hipóteses do TQS.

O que mudou (só documentação, nenhum teste nem código):
- `docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md`: princípios, camadas C1 a C10 (norma com fronteiras, analíticas,
  publicados com classes de fonte, outros programas, pairwise de critérios, propriedades, mutação, Lean 4 piloto,
  rastreabilidade, edifícios executados), matriz de casos por elemento, invariantes, níveis N0 a N4 e gate G-VI.
- PLANEJAMENTO v0.20, seção 19.5 e histórico.
- ROADMAP: fase VI (VI.0 a VI.9).

Levantamento: os oráculos atuais estão nos testes do Estructo e dos apps da família (Bowles, Velloso e Lopes,
Cintra e Aoki, Blévot e Frémy, Timoshenko, Bares, Carvalho e Figueiredo, Das, Moliterno, GEO5, CEB-70, Melges,
Bavaresco). As notas de aula do Bastos são oráculo em cerca de 15 testes (classe C pela Lição aprendida 7). Os
pilares não têm exemplo de livro de flexo-compressão.

Testes: nenhum (item só de documentação).

AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprova o plano (seção 7: princípios, classes de fonte, gate G-VI, dependências de
teste, livros e programas disponíveis, três edifícios executados, piloto Lean).

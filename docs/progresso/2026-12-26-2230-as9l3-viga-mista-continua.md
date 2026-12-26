## 26/12/2026 — AS.9l3: viga mista contínua ou de ponta rígida

**O que mudou**
- A viga com pinos sob o steel deck que tem momento nas pontas deixa de ser verificada só com o perfil: a laje conta no trecho de momento positivo e o perfil responde sozinho no
  apoio (NBR 8800:2024, L.1.1.2 d; D-4126).
- O momento do vão e a flecha levam em conta o que a laje puxa dos apoios (D-4127). O relatório pede as barras da laje sobre os apoios (D-4128).
- Duas verificações novas: «Momento no apoio na concretagem» e «Tensão no perfil em serviço, no apoio».

**Reprocessar:** as obras com «viga mista» ligada em que as vigas são contínuas ou rígidas nos pilares. As biapoiadas não mudam.

**Testes:** `tests/test_viga_mista_continua_as9l3.py`, com contas à mão e a linha de vigas resolvida inteira por elementos de barra.

**Pendências:** entra na pilha, depois do #2705. Fila: barras sobre os apoios na prancha e a seção com a armadura (L.2.4 e L.2.5) nos perfis de mesa larga.

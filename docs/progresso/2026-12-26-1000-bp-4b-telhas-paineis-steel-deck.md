## 26/12/2026 — BP.4b: telhas, painéis e steel deck do escritório

- A Central ganhou a aba «Telhas e painéis», com uma categoria por tipo de produto. Cria, copia, edita, apaga, importa e exporta, com o croqui da seção.
- Os produtos do escritório entram nas macros de cobertura, parede e área, na lista de chapas, na laje de steel deck e nas vigas mistas. O projeto
  leva as medidas dos que usa.
- O ramo junta a pilha dos fechamentos (#2544) com a da Central (#2554), com seis conflitos resolvidos. Na verificação da terça, o lado comprimido do T
  e do I de mesas diferentes passou a valer junto com a mesa presa pela telha. A classe do parafuso do transpasse aceita as do escritório.
- Oráculos: o concreto na onda, a laje mínima e o peso da bobina contra os catálogos publicados; a cópia de cada produto de fábrica; e a laje do
  escritório contra a de fábrica completada no projeto. Hipóteses na D-3578.
- Capturas: `docs/capturas/bp-4b-*.png`, por `tools/bench/capturar_bp4b.py`, com nomes fictícios.
- Revisão independente: reprovou por dois pontos, corrigidos. A escora em caixão dobrado ou dupla cantoneira que trava outras peças era comparada
  com uma resistência maior que a dela, e apagar uma telha levava o aço de mesmo nome. De quebra, a peça em T ou dupla cantoneira passou a pedir
  também a parte do momento na força de travamento (D-3579).

## 26/12/2026 — AS.9i2: carga concentrada nas vigas de apoio, no pórtico e no balanço

**O que mudou**
- A carga concentrada da área de steel deck passa às vigas e barras de apoio, às vigas principais e aos pilares de aço, resolvida no pórtico em cada posição (D-4123).
  Vale na flexão, na cortante, na compressão, na flecha, na viga mista e nas ligações do projeto. A combinação diz em que viga e a que distância a força está.
- No balanço da laje com mais de 30 cm, a força na ponta entra na armadura negativa, na cortante e na flecha. No menor, desce direto na viga ou sai «não verificada».
- O processamento avisa, na Central, que peças de concreto, fundação e terças contínuas não recebem a carga, com os nomes e o valor.
- Viga de concreto sob a área com carga concentrada: a área sai «não verificada».

**Reprocessar:** só os edifícios com «Carga concentrada» preenchida.

**Testes:** `tests/test_carga_concentrada_portico_as9i2.py`, com as contas à mão. `tests/test_etapas.py::test_limites_de_crescimento` já falha na base da pilha (67bed875).

**Pendências:** AS.9i3, levar a carga a essas peças. entra depois do #2690. Fila: AS.9l2 (vibração), AS.9l3 (viga contínua).

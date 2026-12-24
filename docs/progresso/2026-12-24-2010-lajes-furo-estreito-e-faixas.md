## 24/12/2026 — Leitura do código: pico junto do furo estreito e faixas positivas separadas

**O que mudou**
- Laje maciça com furo que cabe entre duas barras: o pico de momento junto dele saía da camada (D-1142) e devia ir para o reforço, mas sem barra
  cortada não havia reforço, nem aviso. Agora o reforço sai com a bitola da camada.
- Faixas positivas separadas (zona do máximo e demais): as linhas da malha sem tração embaixo não entram no agrupamento e abriam um trecho sem
  barra de baixo junto das vigas ou entre as faixas. As das pontas vão até a face da viga e as vizinhas se encontram, como nos negativos (D-2468).

**Oráculos** à mão em `tests/test_laje_macica_furo_pico.py` e `tests/test_fatia_laje_faixas.py`.

**Efeito:** nenhum no edifício-exemplo, no modelo de geometria nem no de lajes especiais.

**Lido por inteiro em `estructo/lajes/`, sem outro erro:** dimensionamento, esforços, Wood–Armer, volvente, cantos, colapso, cortante da RPU, flecha
diferida, faixas, processamento, painel, armação, lisa, furos, negativos bidirecionais, nervurada e treliçada.

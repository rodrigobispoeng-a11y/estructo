## 24/12/2026 — Revisão linha a linha do código (3): blocos repetidos

- `estructo/geometria/basicas.py` (novo) reúne as contas de geometria plana que estavam copiadas em até sete módulos: distância ao trecho,
  ponto no polígono, cruzamento de trechos, caixa, ponto na abscissa, trecho mais longo e anel aberto.
- As outras cópias iguais entre módulos (correlações do NSPT, vistas do pilar em sapatas e blocos, K da punção, aderência e ganchos do muro,
  número das memórias, chamadas dos típicos) passaram a importar uma só. Cerca de 50 cópias e 600 linhas a menos, com resultado idêntico.
- Dois textos errados achados na comparação das cópias, corrigidos: no consolo, o aviso de ancoragem escrevia «3 cm» no lugar de «30 cm»; nas
  cortinas, a fonte da coesão pelo NSPT cortava o zero final da faixa de Stroud. As contas não usavam esses textos.
- Saiu a exportação CSV e XLSX do quantitativo do motor das cortinas: ninguém a chamava e ela pedia pandas e openpyxl, que o programa não
  instala (achado da conferência das chamadas no CI).
- Ficaram as funções de uma linha repetidas e as cópias em arquivos com PR aberto.

- `tools/conferir_chamadas.py` (novo, com teste): confere cerca de 56 mil chamadas e as importações dentro de funções contra os módulos de
  verdade, para um botão quebrado como o «Corte da piscina» não passar de novo. Achou também um tratamento de erro do DXF das protendidas com nome
  que não existe (caía com entidade em camada não declarada), corrigido.

Testes: `test_geometria_basicas.py`, `test_consolo_p12e1.py`, `test_cortina_motor_correlacoes.py` e os dos módulos mudados.

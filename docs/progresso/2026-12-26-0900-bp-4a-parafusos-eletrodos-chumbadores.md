## 26/12/2026 — BP.4a: parafusos, eletrodos e chumbadores do escritório

- A aba Materiais da Central cria, copia, edita e apaga parafusos, eletrodos e chumbadores. O parabolt entra pela tabela da avaliação técnica do
  produto, que se cola do Excel; o químico leva a aderência e o coeficiente de instalação.
- Eles aparecem na calculadora de ligação, nas ligações e peças soldadas do 3D, na do perfil por elementos finitos e nos critérios. O projeto leva os
  valores dos que usa, como já fazia com perfis e aços.
- O que a norma só dá para os itens de fábrica ficou com hipótese conservadora (D-3577).
- Oráculos: contas à mão da NBR 8800:2024 e da EN 1992-4, e a cópia de cada item de fábrica dando o mesmo resultado.
- Capturas: `docs/capturas/bp-4a-*.png`, por `tools/bench/capturar_bp4.py`, com nomes e valores fictícios.
- Conferido também: a calculadora aberta vê o que se cria na Central e diz qual item saiu da biblioteca, em vez de trocar por outro.
- O teste do gancho nervurado passou a dizer que a barra é nervurada no dado, e não no nome; os números do programa de referência são os mesmos.
- Pendências: telhas, painéis e steel deck do escritório (BP.4b).

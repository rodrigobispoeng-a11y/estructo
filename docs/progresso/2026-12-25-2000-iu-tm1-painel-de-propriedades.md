## 25/12/2026 — IU.TM1: painel Propriedades com peças de tipos diferentes e conjuntos de propriedades

- Pedido do Eng. Rodrigo: «crie ferramentas iguais aos do tekla para modelagem e edição de propriedades». Primeira de três fatias; as outras são copiar,
  mover, dividir e cortar (TM2) e alças, capturas e cota digitada na edição direta (TM3).
- Peças de tipos diferentes juntas mostram só as propriedades que têm o mesmo sentido em todas (`EQUIVALENTES` em `estructo/propriedades.py`); valor
  diferente aparece como «(vários)». Aplicar grava só o que mudou, num Ctrl+Z, e a recusa de uma peça desfaz as outras.
- Lista de tipos no alto do painel: deixa na seleção só os tipos marcados, e a planta e o 3D acompanham.
- Campo alterado fica âmbar com uma caixa; clicar nela desfaz só aquela alteração.
- Conjuntos de propriedades por nome, por tipo de peça, guardados no programa para todos os projetos. Carregar preenche os campos; só Aplicar grava.
- Copiar e colar propriedades no painel, também entre tipos diferentes.
- Nome, posição, pavimentos e o que é do projeto não entram em conjunto nem na cópia.
- Seleção mista até o painel pronto, na nuvem: 12 ms (pilar e viga) e 12 ms (pavimento de 27 peças), mediana de 15.
- Teste: `tests/test_ferramentas_modelagem_iu_tm1.py`; capturas e tempo por `tools/bench/capturar_tm1.py`.

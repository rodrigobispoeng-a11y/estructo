## 26/12/2026 — MET.28d: cantoneiras na alma pelas macros e ligação típica na viga inclinada e no pilar U

- Macro nova «Cantoneiras na alma»: uma ou duas cantoneiras do catálogo, cada aba parafusada ou soldada, em pilar (mesa ou alma) e em viga, com o recorte das mesas. Escolhas na D-3421.
- A cantoneira solta tem marca própria (CLn), desenho, peso, lista e arquivo de CNC; a soldada entra no conjunto com a mesma marca.
- «Importar ligações»: a ligação de cantoneiras calculada vai ao 3D com os furos da conta, e o tipo aparece para os nós do projeto (viga em pilar e viga em viga).
- Ligação típica dos critérios também na viga inclinada, na que chega a ela e no pilar de perfil U.
- O detalhe e o quadro de nós somam os parafusos da alma da viga aos do apoio.
- Na peça curta, a cota total diz só «ACABADO», para a frase não passar por cima das linhas de chamada.
- No IFC a cantoneira é `IfcMember` com o perfil do catálogo; no CNC, a mesma cantoneira virada de ponta a ponta é uma peça só.
- Revisão independente: cinco defeitos corrigidos (furo fora da peça, viga inclinada contínua, vigas de alturas diferentes no mesmo nó, aço fora da lista das macros e marca repetida no CNC).
- Testes com conta à mão em `tests/test_cantoneiras_na_alma_met28d.py` e `tests/test_ligacoes_tipicas_met28d.py`; capturas por `tools/bench/capturar_met28d.py`.
- Pendências: resistência das cantoneiras soldadas (D-3203).

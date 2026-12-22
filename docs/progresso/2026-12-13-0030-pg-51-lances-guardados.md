## 13/12/2026 — PG.51 Resultado dos lances de pilar guardado entre processamentos (G3)

Item G3 do 2º diagnóstico de desempenho (ordem do Rodrigo 12/12: G1 → G3 → G2). O dimensionamento de um lance
(`calculadora.dimensionar_lance`) é função pura das entradas; num 2º processamento os lances que a edição não tocou
refaziam a mesma conta (a memória `_avaliados` do PG.22 só vale dentro de um processo).

`pilares/memoria_lances.py` guarda o resultado (ou a recusa, ValueError) em disco, fora do projeto (o `.estr` não
cresce): %LOCALAPPDATA%\EstructoCalc\Estructo\memoria-lances no Windows, ~/.cache/estructo/memoria-lances nos demais,
ou a pasta de `ESTRUCTO_MEMORIA_LANCES` (vazio desliga; os testes desligam no conftest). Aparada em 1 GB, mais antigos
saem; gravação atômica, segura com os processos de trabalho; zlib (≈ 120 kB por lance).

Nenhum acerto falso: a chave é o SHA-256 do pickle das entradas inteiras (`DadosPilar` com as opções dos critérios,
`LancePilar` com a seção e o concreto, os esforços) mais a impressão do código (todos os fontes do pacote `estructo`, o
arquivo do núcleo compilado, Python, numpy, SciPy). Na dúvida recalcula: entrada sem pickle, código sem fontes,
arquivo estragado, resultado que não volta igual do pickle (repr comparado antes de gravar). Os filtros da
uniformização viraram objetos com os dados explícitos (mesmo teste, mesmo motivo), para o lance refeito também entrar.

Medida (nuvem 4 CPUs, OBRA-3 R02, 3 processos, sem perfilador, pilha G1c + main): 1º processamento 207 s (pilares 128),
2º 89 s (pilares 12); os dois textos iguais (cmp.py). P9/P13/P21 sozinhos: 61,6 → 2,7 s, sha ec3324600bf3. 123
lances, 14 MB. Testes: `tests/test_memoria_lances_g3.py` (volta igual sem recalcular; 9 mudanças de entrada, código,
filtros da uniformização mudam a chave; recusa; arquivo estragado; desligada).

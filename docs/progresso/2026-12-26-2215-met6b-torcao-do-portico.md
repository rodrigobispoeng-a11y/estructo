## 26/12/2026 — MET.6b: torção do pórtico na verificação dos perfis de aço (D-4240)

**O que mudou:** a torção que o pórtico dá às barras entra na verificação, na linha «Torção com flexão», pela NBR 8800:2024, 5.5.2. Antes a peça só ganhava um aviso (D-4140).
Nas seções abertas a barra inteira é resolvida com o empenamento, livre ou preso conforme a ligação de cada ponta. O caixão conta como tubo, e as cantoneiras, só com o cisalhamento. O aviso fica
para o I de mesas diferentes.

**Testes:** `tests/test_torcao_das_outras_pecas.py`, com as soluções fechadas de Vlasov, o Exemplo 5.1 do AISC Design Guide 9, a mesa como viga isolada (também na altura variável) e a estática à mão no
edifício. `tests/test_torcao_ignorada.py` ficou só com a seção que segue em aviso.

**Medida:** `tools/bench/medir_torcao_aco.py`, em três galpões de exemplo (260 peças): seis peças ganham a linha, no máximo de 0,15 para 0,17, nenhuma deixa de passar, e a conta soma até 0,4 s.

**O que reprocessar:** os edifícios metálicos com barra presa de lado noutra (marquise, balanço, carga fora do eixo). Vigas I comuns nessa situação podem deixar de passar.

**Revisão independente:** o cálculo bateu com outro método (`solve_bvp`). Corrigidos: o pavimento repetido, o vão vizinho sem torção, a solda do caixão, os cortes e o limite por vão.

**Pendências:** carga fora do centro de torção no U, giro em serviço e I de mesas diferentes.

**Junção com a main (27/12):** o #2816 trouxe a torção das vigas (AS.2l, D-4166). Ela fica com as vigas em I, U, Ue e tubo, e esta com as outras peças e perfis; nas vigas, as duas dão os mesmos
esforços. a terça contínua (MET.9g) tem verificação própria, sem a torção; ela ganha o aviso da D-4140 quando o cisalhamento passa de 5 % da resistência, com teste.

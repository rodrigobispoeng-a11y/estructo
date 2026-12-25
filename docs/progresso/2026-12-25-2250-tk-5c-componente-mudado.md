## 25/12/2026 — TK.5c: a ligação acompanha o componente mudado no Tekla

**O que mudou**
- «Atualizar pelo Tekla» traz para a ligação do Estructo os parâmetros do componente que mudaram lá, e a refaz: «Muda: ligação CT1: espessura 16 mm → 22 mm».
- Os parafusos do componente movidos no Tekla vêm com ela. Antes entravam como um grupo novo, ao lado do que já havia.
- O que mudou só aqui fica. O mesmo parâmetro mudado nos dois lados é conflito, e fica o do Estructo (D-3334).
- O que a ligação não reproduz só é listado, com o motivo, e nada entra em dobro.
- A ligação apagada aqui não volta em pedaços.

**Oráculo** (`tests/test_tekla_componentes_tk5c.py`): os parâmetros dados à ligação de origem, que voltam só como chapas, parafusos e soldas, e o deslocamento dos
parafusos somado à mão. Sete casos de mudança, em seis tipos de ligação (faltam a emenda com chapas de topo e a chapa de nó), com as peças do componente mantidas e
refeitas (GUIDs novos).

**Revisão**: reprovou a primeira versão com sete achados. Os principais: enrijecedor em dobro no conflito, enrijecedor perdido ao voltar no Tekla, ligação só daqui
tomada por um componente novo e mudança local desfeita sem o registro. Corrigidos com teste, e os roteiros da revisão repetidos; não houve segunda rodada. Ficou o
do projeto sem o registro dos componentes com as peças todas refeitas no Tekla: as ligações de lá entram como novas.

**Pendências**
- Conferir no Tekla de verdade: não foi feito. O roteiro é `tools/bench/tekla_componentes_mudados.py`, ainda não executado.
- Ligação mudada aqui não muda o componente lá; o envio pode pôr os parafusos dela ao lado dos dele.
- Componente apagado no Tekla só é listado.

## 25/12/2026 — MET.4b: seções de um eixo de simetria, barra composta e torção

- `estructo/aco/monossimetricas.py`: flexão do T e da dupla cantoneira com a mesa ou a alma comprimida (D.2.3, D.2.4) e do I soldado de mesas
  diferentes (Tabela D.1, D.2.8); compressão da dupla cantoneira com ligações intermediárias soldadas ou de aperto normal (5.3.6); torção dos
  tubos e a interação dela com N, M e V (5.5.2). `barras.flexao_x` ganha `comprime_em_cima`.
- `secoes.py`: `secao_2l` e as mesas do I monossimétrico.

**Conferência** (`tests/test_aco_monossimetricas_met4b.py`): Mcr do I monossimétrico até 8 % da teoria com o parâmetro de Wagner integrado chapa a
chapa; o do T é a teoria com βx = 0,909·d, e o βx real é menor (D-3046); com mesas iguais volta a fórmula do I comum; contas à mão da linha
plástica, da alma comprimida, da barra composta e dos tubos.

**Pendências:** dupla cantoneira na calculadora (MET.4c); MetalCheck (MET.6).

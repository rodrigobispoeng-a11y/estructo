# TQS: FOR####.FAT, faixas de cisalhamento das lajes

Estudado em 23/12/2026 (TQS V26.8, modelo-padrão de lajes, D-2610). Só leitura: `tools/bench/cisalhamento_lajes_tqs.py`.

Fica na pasta do pavimento, ao lado do .FAP (positivas), do .FAN (negativas) e do .FAC (punção, contornos críticos dos pilares).
Uma faixa por barra da grelha em que V > VRd1.

Registro de 282 bytes entre faixas da mesma laje, tudo em «little-endian». A partir do campo x:

| Deslocamento | Tipo | Conteúdo |
|---|---|---|
| −4 | float | Vk por metro de largura da seção (tf/m) |
| 0, +4 | float | x, y do começo da faixa (cm) |
| +8 | float | comprimento (cm) |
| +12 | float | largura da seção (cm): bw da nervura ou b da faixa maciça |
| +16 | float | ângulo (°) |
| +20 | int32 | −1 (nas faixas gravadas pelo lote) |

VSd = 1,4 · Vk · largura. Registro vazio: −1 em todos os campos. Asw não aparece no arquivo gravado pelo lote.

Conferência: 16 de 17 faixas do Piso 1 com o VSd do Estructo a até 1,3 %, na mesma linha e no mesmo trecho.

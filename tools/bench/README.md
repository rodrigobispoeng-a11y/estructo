# Roteiros de medida das folhas e do «Gerar detalhamento» (frente GD)

Medem tempo; não entram na suíte. Rodar com o Python do ambiente, a partir da raiz do repositório
(`QT_QPA_PLATFORM=offscreen` ou xvfb). As obras medidas (OBRA-n) ficam fora do repositório.

| Roteiro | O que mede |
|---|---|
| `gd.py <raiz> <pasta TQS\|.estr> <saída> <rótulo>` | `tools/emitir_obra` com o tempo de cada etapa do «Gerar detalhamento». `SEM_RENDER=1` pula o render; `CRONOS=mod:func,...` cronometra funções; `OBRA_JSON` = dados da obra para o carimbo. Usar `ESTRUCTO_MEMORIA_LANCES=<pasta>` para não refazer as grelhas. |
| `gd11.py <raiz> <.estr> <saída>` | Quantos renders cada «Gerar detalhamento» faz (1ª, 2ª na mesma sessão e, com `REABRIR=1`, depois de gravar e reabrir). |
| `folhas_it.py <raiz> <.estr> <saída.json>` | Monta as folhas a partir do projeto gravado antes delas, com assinatura de cada uma. |
| `sig_estr.py <raiz> <.estr> <saída.json>` | Assinatura das folhas, lajes, cabos, RPUs e vigas de um .estr (para conferir resultado igual). |
| `abrir_folhas.py <raiz> <.estr> <saída.json> [n]` | Tempo de abrir cada tipo de folha no editor até o quadro pintado (P50/P95). `COLETA_APP=1` instala o coletor do app; `HACHURA_FIXA=1` fixa a origem das hachuras para comparar telas; `GRAB=1` grava as telas (`GRAB_PASTA`); `PYSPY=<arq>` perfil nativo com py-spy. |
| `cmd_perfil.py <raiz> <.estr> <saída.json> [n]` | Tempo de um comando (mover detalhe) por tipo de folha. |
| `cmp_saida.py <a.dxf> <b.dxf>` | Compara dois DXF pelas entidades. |
| `cronos.py` | Cronômetros por função (o cProfile do Python 3.12+ mistura linhas). |

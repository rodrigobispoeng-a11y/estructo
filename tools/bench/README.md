# tools/bench — roteiros de medição e diagnóstico

Regra 19 do projeto (14/12/2026): roteiros de medida reutilizáveis ficam aqui, nunca só no `/tmp`. Nenhum roteiro
traz obra, caminho privado ou dado de cliente: a obra entra sempre por parâmetro.

| Roteiro | Mede | Uso |
|---|---|---|
| `medir_modelador.py` | comandos do modelador em séries (P50/P95) até o quadro na tela e o maior bloqueio depois | `medir_modelador.py <raiz> <obra.estr> <saida.json> <planta\|3d> <pav1,pav2\|-> [n]` |
| `medir_folhas.py` | abrir cada tipo de folha no editor até o quadro pintado | `medir_folhas.py <raiz> <obra.estr> <saida.json> [n_por_tipo] [perfil]` |
| `medir_emissao.py` | emissão das folhas (DXF/PDF) com tempo por etapa e do carimbo | `medir_emissao.py <raiz> <obra.estr> <pasta_saida>` |
| `comparar_saida.py` | duas pastas de emissão: DXF por entidades, PDF sem datas | `comparar_saida.py <pasta_a> <pasta_b>` |
| `medir_interface.py` | operações da interface numa obra grande, cada uma com cProfile próprio | `medir_interface.py <obra.estr> <saida>` |
| `cronos.py` | cronômetros por função sem cProfile (que derruba o PySide na nuvem) | `import cronos; cronos.instalar([(modulo, "Classe.metodo")])` |

## Cuidados que já custaram medidas erradas

- Instalar `coleta_lixo.instalar(app)` (com `congelar_projetos()`) e `prioridade_tela.instalar()` como o `app.py`;
  sem isso a coleta de lixo do Python aparece como bloqueio que o programa real não tem.
- Na nuvem, rodar sob `xvfb-run -a`, não `QT_QPA_PLATFORM=offscreen` (o offscreen mede outra pintura).
- `ESTRUCTO_PREPARO_FOLHAS=0` quando a medida não for do preparo das folhas (ele disputa a CPU em segundo plano).
- Contas puras em Python: medir com `gc.disable()` e repetir; publicar P50/P95, nunca uma rodada só.
- Comparar saídas com `PYTHONHASHSEED=0` e pelo `comparar_saida.py` (DXF normalizado), nunca pelo hash do arquivo.
- Roteiro que usa processos filhos precisa de `if __name__ == "__main__":` (spawn no Windows).
- Resultados e obras ficam fora do repositório (pasta privada do projeto).

## Roteiros de medida das folhas e do «Gerar detalhamento» (frente GD)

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

# tools/bench — roteiros de medição e diagnóstico

Regra 19 do projeto (14/12/2026): roteiros de medida reutilizáveis ficam aqui, nunca só no `/tmp`. Nenhum roteiro
traz obra, caminho privado ou dado de cliente: a obra entra sempre por parâmetro.

| Roteiro | Mede | Uso |
|---|---|---|
| `medir_modelador.py` | comandos do modelador em séries (P50/P95) até o quadro na tela e o maior bloqueio depois (SO= filtra; VIGA=, ESTICAR=1 no grip; MINIATURA=1 pede a miniatura da planta antes de cada série, SEM_MINIATURA=1 a desliga; QUEM=1 lista quem trava o «depois»; PASSOS=1 dá o tempo de cada passo do redesenho em <saida>.passos.txt; PERFIL=modulo:Classe.metodo faz o cProfile só nela em <saida>.perfil.txt; CPU=1 mede CRON e PASSOS pelo tempo de CPU da linha; FIGURAS=1 lista as figuras refeitas no redesenho com o tempo de cada uma em <saida>.figuras.txt; SEM_TROCAS=1 pula as trocas de pavimento do fim) | `medir_modelador.py <raiz> <obra.estr> <saida.json> <planta\|3d> <pav1,pav2\|-> [n]` |
| `passos_miniatura.py` | duração de cada passo da miniatura da planta do Início (EMPRESTAR=1: com a planta aberta emprestando as figuras; IU.F120) | `passos_miniatura.py <raiz> <obra.estr> <pavimento> [repeticoes]` |
| `medir_selecao.py` | clique que seleciona viga/pilar na planta, fase por fase até o 1º quadro (apertar, soltar, pintura, funções cronometradas; SO=, LISTAS=1, SONDA=1; espera as linhas de fundo pararem, ESPERA_MAX=0 e ESTRUCTO_PREPARO_FOLHAS=1 medem no meio delas) | `medir_selecao.py <raiz> <obra.estr> <saida.json> <pav1,pav2> [n]` |
| `vigas_da_roda.py` | sem tela: grip nas vigas mais compridas e o tempo das vigas da planta pela conta por partes (PERFIL=cumtime perfila a 1ª; ESTICAR=1 estica na mesma reta; MOVER=1 move a viga 5 cm; RODAS=1 mostra cada conta: vigas na roda, alvos, ms) | `vigas_da_roda.py <raiz> <obra.estr> <pavimento> [n_vigas] [repeticoes]` |
| `igual_plano_blocos.py` | IU.F123: na VistaPlanta de uma obra real, com comandos aleatórios, o plano em blocos do redesenho por partes × o laço figura a figura no mesmo estado (RETRATO=k: a cada k comandos a cena × a planta desenhada inteira; ETAPAS=1: a 2ª etapa pelas voltas da tela, IU.F126) | `igual_plano_blocos.py <raiz> <obra.estr> <pavimento> <semente> <n>` |
| `igual_planta.py` | comandos aleatórios (mover, apagar, seção, vértice, grip na ponta, desfazer) com ESTRUCTO_CONFERIR_PLANTA=1: vigas por partes × conta inteira; mostra a viga e os campos que diferem (ATE=n para); confere também as linhas dos vizinhos com a guarda × conta inteira (IU.F121) | `igual_planta.py <raiz> <obra.estr> <semente> <n>` |
| `arestas_vigas.py` | sem tela: faces vistas, ocultas e degraus das vigas de todas as plantas num JSON, e `--comparar a.json b.json` (o que muda no desenho entre dois ramos) | `arestas_vigas.py <raiz> <obra.estr> <saida.json>` |
| `capturar_planta.py` | captura de um pedaço da planta do modelador (xvfb, QT_QPA_PLATFORM=xcb), para antes × depois | `capturar_planta.py <raiz> <obra.estr> <pavimento> <x0,y0,x1,y1> <saida.png> [L,A]` |
| `medir_folhas.py` | abrir cada tipo de folha no editor até o quadro pintado | `medir_folhas.py <raiz> <obra.estr> <saida.json> [n_por_tipo] [perfil]` |
| `medir_emissao.py` | emissão das folhas (DXF/PDF) com tempo por etapa e do carimbo | `medir_emissao.py <raiz> <obra.estr> <pasta_saida>` |
| `medir_emissao_processos.py` | emissão pela janela com os processos (EM.15+): tempo, pico de memória da árvore, 2ª emissão | `PYTHONHASHSEED=0 [SEM_TRAVA=1] [DUAS=1] [PROC=n] [CRONOS=1] xvfb-run -a python medir_emissao_processos.py <raiz> <obra.estr> <pasta_saida>` |
| `gerar_sem_protensao.py` | «Gerar detalhamento» sem a Protensão (SEM_PLANTAS=1: sem as folhas de fôrmas, para medir a 1ª emissão) | `gerar_sem_protensao.py <raiz> <obra.estr> <saida.estr>` |
| `comparar_saida.py` | duas pastas de emissão: DXF por entidades, PDF sem datas | `comparar_saida.py <pasta_a> <pasta_b>` |
| `medir_interface.py` | operações da interface numa obra grande, cada uma com cProfile próprio | `medir_interface.py <obra.estr> <saida>` |
| `gd.py` | `tools/emitir_obra` com o tempo de cada etapa do «Gerar detalhamento» (`SEM_RENDER=1`, `CRONOS=mod:func,...`, `OBRA_JSON`; usar `ESTRUCTO_MEMORIA_LANCES=<pasta>`) | `gd.py <raiz> <pasta TQS\|.estr> <saída> <rótulo>` |
| `gd11.py` | renders de cada «Gerar detalhamento» (1ª, 2ª na sessão, `REABRIR=1` depois de gravar e reabrir); com xvfb | `gd11.py <raiz> <.estr> <saída>` |
| `folhas_it.py` | monta as folhas a partir do projeto gravado antes delas, com assinatura de cada uma | `folhas_it.py <raiz> <.estr> <saída.json>` |
| `sig_estr.py` | assinatura das folhas, lajes, cabos, RPUs e vigas de um .estr (resultado igual) | `sig_estr.py <raiz> <.estr> <saída.json>` |
| `abrir_folhas.py` | abrir folha (frente GD), com `COLETA_APP=1`, `HACHURA_FIXA=1` (comparar telas), `GRAB=1`/`GRAB_PASTA`, `PYSPY=<arq>` | `abrir_folhas.py <raiz> <.estr> <saída.json> [n]` |
| `cmd_perfil.py` | comando da folha (mover detalhe) por tipo, P50/P95; com xvfb (no offscreen a Vista3D escondida renderiza a cada comando) | `cmd_perfil.py <raiz> <.estr> <saída.json> [n]` |
| `cmp_saida.py` | dois DXF pelas entidades | `cmp_saida.py <a.dxf> <b.dxf>` |
| `global_gd.py` | global e «Gerar detalhamento» de um .estr gravado, com os passos do global (`PERFIL=1`, `SEM_GERAR=1`, `DE_NOVO=1`) | `PYTHONHASHSEED=0 ESTRUCTO_MEMORIA_LANCES=<pasta vazia> xvfb-run -a python global_gd.py <raiz> <.estr> <saída>` |
| `colisao_central.py` | colisão cabo × passiva da Central (tempo e avisos, para comparar) | `colisao_central.py <raiz> <.estr> <saída.json>` |
| `cronos.py` | cronômetros por função sem cProfile (que derruba o PySide na nuvem) | `import cronos; cronos.instalar([(modulo, "Classe.metodo")])` |
| `diag_vigas_obra.py` | vigas de uma obra do TQS sem a rodada inteira: envoltória nos 13 pontos, seções de flexão, lados do negativo; `--mesas` compara bw + abas com o BCs do RELGER (VI.11t/u) | `diag_vigas_obra.py <pasta TQS> --guardar <pkl> "Planta:Viga" ...` ou `--de <pkl>` |
| `cg_arranjo_relger.py` | «CG» das barras de flexão do RELGER do TQS × o arranjo do Estructo (sem e com a abertura do vibrador no negativo), por seção (VI.11w, D-2317) | `cg_arranjo_relger.py <pasta TQS> [--vibrador 4.0] [--lista]` |
| `gre_tqs_solver.py` | solver independente do FOR*M.GRE do TQS (reproduz o RSX); carga que a laje entrega a uma linha de viga, com as cargas do TQS ou as do Estructo barra a barra (VI.11z3, D-2324) | `gre_tqs_solver.py <pasta TQS> Tipo --caso 4 --linha x=15:0:5 [--cargas-estructo Variável]` |
| `mesas_grelha_tqs.py` | seção de cada trecho de viga do FOR*M.GRE do TQS × a da grelha do Estructo (bf, hf, inércia) (VI.11z5, D-2326/D-2327) | `mesas_grelha_tqs.py <pasta TQS> "Piso 2" [--dif 0.005]` |
| `secoes_laje_grelha.py` | b da seção das barras de laje do FOR*M.GRE do TQS × as da grelha do Estructo que fogem do espaçamento da malha (VI.11z13, D-2337) | `secoes_laje_grelha.py <pasta TQS> Tipo [--b 0.35]` |
| `molas_g11_tqs.py` | Molas G11 do FOR*M.GRE do TQS (RIGID da face ao nó da mola, d, kz, b pelo kz e b da seção que chega) × o kz do G11 do Estructo no nó da face (VI.11z14, D-2338) | `molas_g11_tqs.py <pasta TQS> "Piso 2" [--h 3.0] [--estructo]` |
| `medir_aberturas.py` | menus, janelas, propriedades e calculadoras pela janela principal até a janela pintada (P50/P95, bloqueio depois) | `[SO=id,...] [CALC=laje,...] xvfb-run -a python medir_aberturas.py <raiz> <obra.estr> <saida.json> [n] [menus,janelas,propriedades,calculadoras]` |
| `perfil_janela.py` | uma janela construída e mostrada n vezes (`PERFIL=1`: cProfile) | `perfil_janela.py <raiz> <obra.estr> <modulo:Classe> "<expr com C, p, ed>" [n]` |
| `somatorio_cargas.py` | todos os somatórios de cargas da obra, tempo e JSON para comparar (resultado igual) | `somatorio_cargas.py <raiz> <obra.estr> <saida.json>` |
| `medir_armaduras3d.py` | 3D com armaduras no editor (pilar, viga, laje, bloco): abrir, girar longe e perto, zoom | `xvfb-run -a python medir_armaduras3d.py <raiz> <obra.estr> <saida.json> [tipos] [n_giros]` |
| `apagar_vigas_paineis.py` | sem tela: move pilares, apaga/desfaz/move vigas e confere que painéis e lajes triangulam e `planta.vazios` não quebra | `apagar_vigas_paineis.py <raiz> <obra.estr> [...]` |
| `ajustar_lajes_iguais.py` | sem tela: apagar/mover/grip de vigas com `ajustar_lajes` e o histórico; uma linha por comando (diferença e pavimento depois de executar, desfazer e refazer) para comparar main × ramo com `cmp` | `ajustar_lajes_iguais.py <raiz> <saida.txt> <obra.estr> [...]` |
| `global_assinatura.py` | global de uma obra com hash por viga processada e por documento (ids e uuids fora), para conferir otimização sem mudança | `global_assinatura.py <raiz> <obra.estr> <saida>` |
| `linha_do_tempo/sitecustomize.py` | início e fim de cada tarefa do global nos processos de trabalho e das fases do processo principal (o que corre junto com o quê; o perfil por amostras só soma o processador) | `LINHA_DO_TEMPO=<arq.txt> PYTHONPATH=tools/bench/linha_do_tempo:<raiz> python tools/bench/global_assinatura.py ...` |
| `hiperestatico_rpus.py` | hiperestático das RPUs de cada planta como o pórtico o calcula: tempo da grelha, tempo da conta e hash das RPUs (resultado igual entre ramos) | `PYTHONHASHSEED=0 python hiperestatico_rpus.py <raiz> <obra.estr> <saída.json> [planta,...]` |
| `flechas_captura/sitecustomize.py` | grava em pickle cada flecha de pavimento do global (argumentos, projeto do processo, resultado e tempo) para medir só as flechas | `FLECHAS_CAPTURA=<pasta> PYTHONPATH=tools/bench/flechas_captura:<raiz> python tools/bench/global_assinatura.py ...` |
| `flechas_pavimento.py` | refaz as flechas capturadas: tempo de cada grelha e hash do resultado (igual ao do global e entre ramos; `PERFIL=<arq>` perfila a 1ª) | `PYTHONHASHSEED=0 python flechas_pavimento.py <raiz> <pasta das capturas> <saída.json> [n] [filtro]` |
| `perfil_funcao/sitecustomize.py` | cProfile de uma função dentro do global (também nos processos de trabalho), um .prof por chamada | `PERFIL_FUNCAO=<módulo>:<função> PERFIL_SAIDA=<pasta> PYTHONPATH=tools/bench/perfil_funcao:<raiz> python tools/bench/global_assinatura.py ...` |
| `transferencia_passos.py` | tempo de cada passo da transferência ao pórtico (hiperestático, giros, pilares em laje, transferir), num processo, e o hash do pórtico transferido (`CONTAR_RESOLVER=1` lista cada grelha resolvida; `PERFIL=<passo>` grava o cProfile) | `PYTHONHASHSEED=0 python tools/bench/transferencia_passos.py <raiz> <obra.estr> [saída.json]` |
| `portico_voltas.py` | o pórtico do processo do global (`portico_resolvido`, com as duas voltas do D-2335) com as grelhas gravadas pelo `hiperestatico_portico.py`: tempo de cada passo em cada volta e o hash (`CONTAR_RESOLVER=1`, `PERFIL=<passo>`) | `PYTHONHASHSEED=0 LER=<grelhas.pk> python tools/bench/portico_voltas.py <raiz> <obra.estr> [saída.json]` |
| `hiperestatico_portico.py` | hiperestático das RPUs como o processo do pórtico do global o faz (todas as grelhas da transferência resolvidas antes), com o tempo de cada planta e o hash do pórtico; `GUARDAR=`/`LER=` gravam e leem as grelhas para rodadas seguidas | `PYTHONHASHSEED=0 python tools/bench/hiperestatico_portico.py <raiz> <obra.estr> [saída.json]` |
| `global_processos.py` | `global_assinatura.py` com processos fixos (`PROCESSOS`, padrão 2) e `CEDO=0` para desligar o pórtico começado junto com as grelhas: simula na nuvem uma máquina com processador sobrando | `CEDO=0\|1 PYTHONHASHSEED=0 python tools/bench/global_processos.py <raiz> <obra.estr> <saída>` |
| `medir_janelas.py` | do clique até a 1ª pintura de critérios, configurações, estilos, calculadoras etc. (xvfb; `ESTRUCTO_PREPARO_FOLHAS=0` para não medir o preparo das folhas junto) | `xvfb-run -a python medir_janelas.py <raiz> <obra.estr> <saida.json> [n] [filtro]` |
| `medir_visualizador_esforcos.py` | visualizador de esforços (pórtico e grelhas): abrir, trocar combinação/grandeza/modelo, girar e zoom com e sem o Modelo 3D (transparência), deslizantes, clicar numa barra; o cálculo fica fora (GUARDAR=/LER= um pickle; SO= filtra; PORTICO=0) | `xvfb-run -a -s "-screen 0 1920x1080x24" python medir_visualizador_esforcos.py <raiz> <obra.estr> <saida.json> [pav1,pav2\|-] [n_giros]` |
| `igual_diagramas.py` | hash dos atores e das cenas do visualizador de esforços em 360 casos, para comparar dois ramos (VE.1–VE.3) | `python igual_diagramas.py <raiz> <obra.estr> <modelos.pk> <saida.json>` |

## Cuidados que já custaram medidas erradas

- Instalar `coleta_lixo.instalar(app)` (com `congelar_projetos()`) e `prioridade_tela.instalar()` como o `app.py`;
  sem isso a coleta de lixo do Python aparece como bloqueio que o programa real não tem.
- Na nuvem, rodar sob `xvfb-run -a`, não `QT_QPA_PLATFORM=offscreen` (o offscreen mede outra pintura).
- `ESTRUCTO_PREPARO_FOLHAS=0` quando a medida não for do preparo das folhas (ele disputa a CPU em segundo plano).
- Contas puras em Python: medir com `gc.disable()` e repetir; publicar P50/P95, nunca uma rodada só.
- Comparar saídas com `PYTHONHASHSEED=0` e pelo `comparar_saida.py` (DXF normalizado), nunca pelo hash do arquivo.
- Roteiro que usa processos filhos precisa de `if __name__ == "__main__":` (spawn no Windows).
- Resultados e obras ficam fora do repositório (pasta privada do projeto).

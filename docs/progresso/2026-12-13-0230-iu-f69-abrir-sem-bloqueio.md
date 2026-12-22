## 13/12/2026 — IU.F69 (M11): abrir a obra sem bloqueio

Frente «Modelador sem travar» (meta do Eng. Rodrigo, 12/12: o modelador sempre abaixo de 100 ms). Item M11 do 2º
diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12: «4,6 s de bloqueio ao abrir o modelador»). Empilhado no
IU.F67 (PR #1515).

## Onde estava o bloqueio

Medido na OBRA-7 (nuvem, xvfb, caminho real: «Abrir» com a janela de andamento e logo depois o modelador no maior
pavimento), com um batimento de 10 ms na linha da tela e `time.thread_time` dela: nos blocos longos a tela fazia conta
só ~60 % do tempo; o resto era espera pelo interpretador (GIL), tomado pelas linhas do 3D (sólidos do edifício,
recorte), das malhas e da miniatura 3D, todas em Python. Na conta da própria tela: conferência dos 509 documentos de
desenho 0,5–0,9 s, coleta de lixo percorrendo o modelo recém-lido 0,2–0,7 s (inclusive durante a leitura), traços da
fonte Romans com o import do ezdxf 0,1–0,2 s, primeira planta 0,4–0,5 s.

## O que mudou

- `estructo/prioridade.py` (novo, sem Qt): prioridade cooperativa. A linha marcada com `baixa_prioridade()` chama
  `ceder()` entre peças e espera, dormindo, enquanto a tela estiver ocupada há mais de 8 ms. Não espera se a tela está
  parada numa espera do Python (`Future.result`, `Event.wait`, `join`: ela espera esta linha) e nunca mais que 2 s
  de uma vez. Sem a tela instalada não faz nada (testes, processamento, scripts).
- `estructo_ui/prioridade_tela.py` (novo): `awake`/`aboutToBlock` do despachante de eventos marcam a tela ocupada e
  parada; o `app.py` instala.
- Linhas marcadas: recorte do 3D (`Cena3D._executor`), malhas (`RendererVTK`), miniatura 3D do Início. Pontos de
  ceder: `solidos_do_edificio` (por pavimento e laje), `_recortar_encontros` (por elemento), `_malha_de_prismas` (por
  peça), desenho da miniatura 3D.
- `estructo/modelo.conferir_documentos`: a conferência de cada documento no memo que a janela usa; `_ler_e_preparar`
  (linha de leitura) a faz, e também os glifos da Romans, e devolve `(aberto, memo)`; `definir_projeto(..., memo)`.
- `estructo_ui/coleta_lixo.py`: `adiada()` (o temporizador não coleta durante a leitura) e `congelar_projeto` (o
  projeto posto em uso vai para a geração permanente; ligado só no programa por `congelar_projetos()`). Medido: o
  modelo não tem ciclos (0 objetos numa coleta completa depois de soltar o projeto). Hipótese conservadora na troca de
  projeto: tudo volta às coletas e só é congelado de novo depois da próxima coleta completa.
- Teste novo `tests/test_abrir_sem_bloqueio_m11.py` (11 casos): ocorrências com o memo da leitura = `validar` sem memo
  (oráculo: a conta de sempre noutra cópia do arquivo) e pelo caminho do histórico; a janela usa o memo; ceder só na
  linha marcada e com a tela instalada; espera até a tela parar (relógio); sem espera mútua com a tela em
  `Future.result`; teto; sólidos, recorte e malha na linha que cede = na linha da tela; coletor congela no 1º projeto,
  recongela só depois da coleta completa, nada muda sem a opção do programa, coleta adiada na leitura.

## Conferência

- OBRA-7: `validar` com o memo da leitura = sem memo (90 ocorrências iguais).
- 20 arquivos de teste vizinhos (abrir, 3D, encontros, malhas, miniaturas, coleta, recuperação, conferência em fatias)
  passam.

## Medida (OBRA-7, 5 aberturas por arranjo, abrir e já entrar no modelador; P50/P95)

| | antes | depois |
|---|---|---|
| Com 3D: maior bloqueio | 1.701 / 1.946 ms | 1.073 / 1.263 ms |
| Com 3D: soma dos bloqueios > 60 ms | 5,2 / 5,9 s | 3,3 / 3,9 s |
| Só planta: maior bloqueio | 1.461 / 1.601 ms | 925 / 999 ms |
| Só planta: soma | 3,8 / 4,0 s | 2,3 / 2,4 s |
| Durante a leitura (janela de andamento): soma | 2,0 s (com 3D) | 0,7 s |

Roteiros e saídas em `privado/DESEMPENHO/m11/` (abrir2.py, serie.sh, serie/).

## Pendências

- O maior bloqueio que sobra (~1 s) é a tela pondo o projeto em uso e desenhando a primeira planta do modelador no
  mesmo instante (o roteiro entra no modelador logo depois de abrir): a planta pronta antes vem do pré-aquecimento
  (M2b2, outra thread).
- A miniatura da planta do Início (M2a) ainda leva 0,4–0,8 s quando o mouse fica parado 3 s com o modelador aberto.
- `json.loads` dos 60 MB do edifício segura o interpretador ~0,6 s durante a leitura: sai com os desenhos sob demanda
  (M10, D-1950, «Sim, sob demanda» do Eng. Rodrigo em 13/12).
- Medir no notebook (no Windows o 3D não desenha por software).

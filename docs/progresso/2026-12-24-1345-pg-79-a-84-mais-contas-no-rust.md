## 24/12/2026 — PG.79 a PG.84: mais contas lentas no Rust, e as grelhas da protensão uma vez só

- **Pedido (Eng. Rodrigo, 24/12):** «Verifique mais contas lentas que podem ser portadas para o rust».
- **Como foi medido:** perfil de amostragem na nuvem do global da OBRA-7 e da OBRA-3, do «Gerar detalhamento», da emissão e dos
  comandos do modelador da OBRA-7. O que saiu dali, do maior para o menor, está na lista abaixo.
- **Medidas na nuvem (OBRA-7), antes → depois:**
  - global sem pilares, 3 processos, máquina livre, uma rodada de cada: 512 → 325 s (−37 %), 408 vigas com o mesmo hash
    (e66721069edd);
  - etapa Protensão do «Gerar detalhamento», obra aberta sem processar na sessão: 725 → 204 s, com o mesmo conteúdo dos cabos e
    desenhos (26 MB de texto);
  - planta de cabos das lajes, 3 plantas: 94 → 3,5 s (a versão antiga com a máquina ocupada), desenhos iguais;
  - cargas na grelha de 5 plantas: hashes iguais; na 06-LAZER, 26,4 → 9,5 s já só com o PG.79.
- **O que mudou, com o resultado igual bit a bit:**
  - PG.79: cada carga da grelha contra todas as barras de viga (núcleo); trecho e ordem de cada barra uma vez por grelha; a linha
    de carga repartida uma vez para todos os casos dela.
  - PG.80: rigidez e cargas das barras do solver em lote (numpy, `matmul` = `@` de cada uma).
  - PG.81: envoltória das vigas deslocada de aℓ e distância do ponto ao polígono (núcleo); células do capitel só na faixa do ponto.
  - PG.82: vazios da nervurada nas faixas das barras e corte da RPU na faixa da barra (núcleo).
  - PG.83: textos das chamadas dos detalhes típicos de furo (núcleo).
  - PG.84: textos das cotas da planta de cabos (núcleo); no «Gerar detalhamento» da obra aberta e não processada na sessão, as
    grelhas da protensão num bloco só, com o pórtico das mesas e as grelhas de cima uma vez para todas as plantas. Aqui vale o
    reuso dos andares iguais do PG.74 (até ~1e-14 relativo, já aceito).
- **Lista do que sobra, por ganho esperado (OBRA-7):**
  1. Fatoração do sistema (`splu`, 32 s de processador no global): é da scipy, já compilada; não há o que portar.
  2. Texto e hash do modelo e dos snapshots (~38 s): espalhado e já guardado onde se repete.
  3. Linhas de laje da grelha (`linha_de_laje`, ~89 s espalhados em dezenas de funções pequenas): só compensa refazendo o gerador.
  4. «Gerar detalhamento», plantas de fôrmas das folhas (~85 s): quantitativos e sólidos; frente das folhas.
  5. Emissão (OBRA-7): espalhada no ezdxf e no reportlab; o único ponto isolado é a conferência do nome da layer do ezdxf (~13 de
     ~250 s de processador), que se resolve guardando a resposta, sem Rust.
  6. Modelador: nenhum comando tem conta em Python que valha portar; o tempo está na pintura e no VTK.
  7. Global da OBRA-3: quase tudo já no núcleo (método geral dos pilares).
- **Testes:** `test_cargas_rust_pg79.py`, `test_dados_em_lote_pg80.py`, `test_envoltoria_rust_pg81.py`,
  `test_vazios_e_faixas_rust_pg82.py`, `test_chamadas_rust_pg83.py` e `test_planta_de_cabos_rust_pg84.py`, contra a referência em
  Python; 345 arquivos ligados a essas contas (2.742 testes). O teste da memória do solver em `test_flechas_grelha_nl.py` passou a
  olhar a memória da rigidez, porque a geometria em lote não passa mais pela dela.
- **Revisão independente:** aprovada, sem diferença nos resultados; os apontamentos menores foram corrigidos.
- **Roteiros:** `tools/bench/grelhas_pg79.py` e `tools/bench/protensao_pg84.py`.
- **Pendente:** medir no notebook.

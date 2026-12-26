# Como testar o Estructo no seu PC

## Uma vez só
1. Instalar o [Git](https://git-scm.com/download/win) e o [Python 3.13](https://www.python.org/downloads/) (marcar "Add python.exe to PATH" e manter o "py launcher").
2. Clonar o repositório: `git clone https://github.com/rodrigobispoeng-a11y/estructo.git Estructo_v0.1`.

## A cada etapa
- Dar **duplo clique em `Abrir Estructo.cmd`**. Ele:
  1. baixa a versão mais recente do GitHub (`git pull`), a menos que haja alterações locais;
  2. cria o ambiente Python na primeira vez e reinstala as dependências só quando elas mudam;
  3. abre o Estructo, que mostra a tela de carregamento do programa.
  A janela do atalho fica minimizada na barra de tarefas; se algo der errado, aparece uma caixa com o aviso.
- Os testes não rodam mais a cada abertura (pedido de 11/11/2026): toda versão publicada já passou pela suíte
  completa. Para conferir no seu PC, **duplo clique em `Testar Estructo.cmd`**: roda a suíte, avisa em vermelho se
  algum teste falhar e abre o Estructo. A versão do código aparece nessa janela (ex.: `g00-aceito-3-gab12cd`).

## Voltar para uma versão aceita
No PowerShell, na pasta do Estructo:
- `.\iniciar.ps1 -Versao g00-aceito` (ou outra marca `*-aceito`);
- `.\iniciar.ps1 -Versao main` para voltar à mais recente.

## Roteiro de aceite de cada etapa
Cada item `[validação]` de aceite traz aqui o roteiro: o que clicar e o que conferir.

### J.1 — Planta de lançamento (conferência rápida, sem aceite)

Abra `exemplos\Edificio-exemplo-3D.estr`, escolha o pavimento Tipo no topo e dê duplo clique nele na árvore (abre o
modelador com Planta e 3D).
- [ ] A planta segue a legenda do TQS: pilar que continua hachurado, com "P1" e "20/40" (azul) ao lado; vigas com
  "V1 15/50" no início (à esquerda nas horizontais, em cima nas verticais); lajes com "L1", "h=12" e o nível +3,00 m
  (a sacada rebaixada mostra +2,95 m); furo com o X; o Térreo aparece esmaecido por baixo. Em Vizinhos, troque para Nenhum, Acima e Abaixo e acima.
- [ ] Roda do mouse aproxima e afasta no cursor; botão do meio arrasta; duplo clique do meio ou Enquadrar mostra tudo.
  A grade fica mais fina ao aproximar.
- [ ] Clique num pilar: ele fica destacado na planta, na árvore, no painel Propriedades e no 3D; Ctrl+clique soma.
  Clique no 3D ou na árvore: a planta acompanha.
- [ ] Passe o cursor perto de um canto de pilar e de um cruzamento de eixos: aparece o quadrado (ponto) ou o X
  (interseção); X e Y aparecem na barra de estado. Desligue Ponto e Extrem. nas Capturas: o quadrado some.
- [ ] Medir: clique num canto, leve o cursor para o lado, digite 3 e Enter: a barra de estado mostra "medida: 3,00 m".
  F8 liga o ortogonal (a caixa Ortog. da barra acompanha). Esc larga o ponto, outro Esc sai do Medir.
- [ ] Troque o pavimento para Cobertura: os pilares de fora do núcleo aparecem em cinza cheio (morrem ali) e a V20
  mostra 50 num círculo (topo 50 cm acima do nível); os do núcleo mostram 30/60 e 25/50 (sup), com a parte que acaba em
  cinza. Fundação: os pilares ficam vazios com os traços nos cantos (nascem ali).

### I.6 — Aceite do G02 (vista 3D, seleção, cortes e latência)

Material: `docs/gates/G02-ACEITE.md`. abra pelo `Testar Estructo.cmd`; a janela dele deve dizer que os testes
passaram. Use o projeto de exemplo `exemplos\Edificio-exemplo-3D.estr` (≡ Arquivo › Abrir projeto): 12 pilares,
Térreo, Tipo ×6, Cobertura e Reservatório, laje com furo, sacada rebaixada e viga invertida. Ele é só geometria
para teste; para gerar de novo: `.venv\Scripts\python -m tools.exemplo_3d`.

**1. Vista 3D na tela inicial**
- [ ] Na árvore, abra **Estrutura 3D**. O edifício aparece em cinza, com pilares, vigas e lajes no lugar.
- [ ] Troque o modo na barra 3D (Pavimento isolado, Vizinhos esmaecidos, Edifício). A câmera não pula.

**2. Navegação com o mouse (só dá para conferir à mão)**
- [ ] Botão esquerdo arrastado gira em volta do alvo, o botão do meio ou o direito faz pan, e a roda dá zoom no
  ponto sob o cursor (esse ponto fica parado).
- [ ] O cubo de orientação no canto gira a vista. Topo, frente e isométrica, Ortogonal e Enquadrar funcionam.
- [ ] Nada trava nem pisca ao girar o edifício inteiro.

**3. Seleção**
- [ ] Clique numa viga: ela fica destacada no 3D e selecionada na árvore e no inspector. Ctrl+clique soma outra.
  Clique no vazio limpa.
- [ ] Selecione um pilar na árvore: ele fica destacado no 3D.
- [ ] Clique bem perto de uma viga, sem acertar: ela é escolhida (raio de 5 px).

**4. Ocultar, isolar, transparência e cor**
- [ ] Com uma viga selecionada, Ocultar a tira só desta vista; a árvore continua com ela. Mostrar tudo a devolve.
- [ ] Isolar mostra só os selecionados. Transparência deixa a laje translúcida, e a viga atrás continua clicável.
- [ ] Cor › Escolher cor… pinta os selecionados. Cor original volta à cor do tipo.
- [ ] **Estilos** (barra 3D): na aba Elementos, mude a cor e a transparência de um tipo e dê OK: todas as vistas
  mudam, e um pilar novo já nasce com a cor. "Aplicar a todos" põe a mesma cor e transparência nos três tipos.
  Com elementos selecionados, "Aplicar cor" e "Aplicar transparência" valem só nesta vista. Salve, feche e abra o
  projeto: o estilo volta igual.

**5. Cortes**
- [ ] Plano de corte em Z: o 3D corta 1 cm acima do pavimento ativo. Arraste o plano: o corte acompanha. Troque o
  pavimento ativo: o plano vai junto.
- [ ] Planos de corte em X e em Y: corte vertical no meio do que aparece, visto de frente na isométrica; o plano só anda
  na própria direção. Plano livre: inclinado, a seta gira o plano.
- [ ] Caixa de corte: arraste uma face da caixa; o que fica fora some. Clique num elemento cortado: ele é escolhido.
- [ ] Os pilares, vigas e lajes cortados aparecem com a seção cheia e hachurada. Em Estilos › Seção cortada, troque o
  preenchimento, a hachura (diagonal, cruzada, concreto…), a cor e o espaçamento: a seção muda junto.

**6. Edição e desfazer com o 3D aberto**
- [ ] No painel Propriedades, mude a altura de uma viga: o 3D muda na hora. `Ctrl+Z` volta.
- [ ] Abra a janela 3D do modelador junto: as duas vistas mudam juntas.

**7. Janela própria**
- [ ] Botão **Janela própria** na barra 3D: abre uma janela separada. Leve-a para outro monitor. A seleção vai e
  volta entre ela e a árvore. Fechar o Estructo fecha a janela própria junto.

**8. Decisões D-25 a D-29** (tabela da seção 2 do `G02-ACEITE.md`): responda a cada uma, ou "mantém".

### H.6 — Aceite do G01 (domínio, desfazer, revisões e arquivo de projeto)

Material: `docs/gates/G01-ACEITE.md`. Antes de começar, abra pelo `Testar Estructo.cmd`. A janela do atalho
deve dizer que os testes passaram, e esses testes já cobrem o domínio inteiro. O roteiro abaixo confere o que
aparece na tela.

**1. Inserir e desfazer**
- [ ] Crie um projeto novo com um edifício e um pavimento Tipo. Na etapa 2 Modelo, insira um pilar (`P`) e uma
  viga (`V`).
- [ ] `Ctrl+Z` desfaz a viga e depois o pilar. `Ctrl+Y` refaz os dois, com os mesmos nomes.

**2. Salvar no formato novo**
- [ ] ≡ Arquivo › Salvar projeto propõe a extensão **`.estr`**. Salve numa pasta do OneDrive com acento e `#`
  no nome (por exemplo `Obra São João #2`).
- [ ] Feche o Estructo e abra o arquivo de novo: os pilares, as vigas e os nomes voltam iguais.

**3. Projeto antigo**
- [ ] ≡ Arquivo › Abrir projeto e escolha um `.estructo.json` antigo. Ele abre com tudo, e a lista de comandos diz
  que foi importado.
- [ ] Salvar pede o nome do novo `.estr`. O `.json` original não muda.

**4. Pranchas desatualizadas**
- [ ] Documentação › Criar folha e Lista de emissão › Emitir: a folha fica "Emitida".
- [ ] Mude o pé-direito em Dados do edifício: a folha passa a **"Atualizar"**.
- [ ] `Ctrl+Z` não a devolve a "Emitida" (hipótese D-21).
- [ ] `F5`: o plano diz que o global é obrigatório.

**5. Compactar e restaurar**
- [ ] Com o projeto salvo, use Ferramentas › Compactar modelo e grave `...-compactado.estr`.
- [ ] Ferramentas › Restaurar modelo com esse arquivo abre o projeto igual.

**6. Medição no Predator (ADR-0004)**
- [ ] No PowerShell, na pasta do Estructo, rode:
  `.venv\Scripts\python -m pytest -q tests/test_arquivo_projeto.py -k medicao -s`.
  Mande a linha "H.5 medição: ..." que aparecer.
- [ ] Rode também `.venv\Scripts\python -c "import sqlite3; print(sqlite3.sqlite_version)"` e mande a versão.
  O limite do ADR é de 200 ms para gravar uma alteração.

**O que ainda não está na tela** (não bloqueia este aceite):
- editar pelo painel Propriedades ainda não gera revisão nem marca as pranchas;
- a recuperação automática ainda usa a cópia em JSON;
- não há vistas desenhadas (G02).

### D.3 — Aceite da interface (Fases A a D, Conceito A com o ADR-0003)

Antes de começar: abrir com `Testar Estructo.cmd`; a janela dele deve dizer que os testes passaram.
As capturas estão em `docs/capturas/` (geradas em Linux, fonte diferente da Segoe UI). Os itens 1 a 7 citam as capturas de cada fase; o jogo completo e atual, com os nomes citados nos itens 8 a 14, está em `docs/capturas/D3/`.

**1. Shell e etapas** (captura `B2`, `D2B-1-2`)
- [ ] A janela abre na etapa **2 Modelo**, abas Estrutura, Referências, Editar, Instalações, Ver.
- [ ] `Ctrl+1` a `Ctrl+9` e `Ctrl+0` (10ª) trocam de etapa; a faixa de etapas (abaixo da barra azul, sem números) marca a etapa atual; o texto da barra azul mostra "Etapa › Aba".
- [ ] A lateral esquerda é o painel **Edifícios**: Obra › Edifícios › Edifício › Espacial, Pilares, Fundações, Pavimentos › pavimento › Vigas, Lajes, Escadas (como no TQS). Ao lado, a coluna **Itens da pasta** mostra os produtos da pasta em seções recolhíveis, com busca, caminho clicável no topo e marca de estado (captura `NAV-1`).
- [ ] Clicar com o mouse numa pasta troca a etapa: Vigas, Lajes, Pilares, Fundações, Escadas vão para 5 Dimensionamento na aba do elemento; Espacial para 4 Análise; edifício e pavimento para 2 Modelo.
- [ ] O centro tem a aba **Início** (não fecha): mostra o item escolhido, só para ver. Clique simples não abre nada; duplo clique na vista ou o botão "Abrir no modelador / Abrir no editor" abre uma aba nova ao lado ("em construção"), e abrir de novo o mesmo item volta à aba existente (captura `D2E-1`).
- [ ] No Início aparecem Itens da pasta e, na barra de estado, Edifício / Pavimento / Item; numa aba de editor aparecem Propriedades, linha de comando, X/Y/Z e capturas. Fechar a aba volta ao Início.
- [ ] Em ≡ Arquivo › Preferências › Geral, "Fundo escuro nas vistas" deixa a vista principal escura.
- [ ] Em todas as etapas a última aba é **Ver**. Painéis, Restaurar layout padrão ficam em Ver › Janelas.
- [ ] **≡ Arquivo** tem Novo projeto, Abrir projeto, Salvar projeto e Preferências.
- [ ] **Processar** (ou `F5`) primeiro confere a consistência; sem erros, abre a janela do plano (item 14). Nenhuma tela mostra resultado de engenharia.
- [ ] Arraste e feche painéis, feche e reabra o programa: o layout volta. Ver › Restaurar layout padrão desfaz.

**0. Início** (captura `INICIO-1`)
- [ ] Sem projeto aberto, o Início mostra os edifícios recentes em miniaturas; duplo clique abre o projeto com o edifício selecionado.

**1A. Dados do edifício** (capturas `C3`, `EDIF-2`, `EDIF-3`)
- [ ] Projeto › Dados › Novo edifício: primeiro a escolha do template e de Edifício ou Template de edifício; só então os Dados do edifício.
- [ ] Projeto novo (Ctrl+N): ao concluir, abre "Dados do edifício" com o corte esquemático à esquerda e as abas Gerais, Modelo, Pavimentos, Materiais, Cobrimentos, Vento e Critérios.
- [ ] Uso só da lista; Norma 2023 + Emenda 2026 ou 2014; Fundação blocos ou sapatas muda o desenho do corte; Modelo IV ou VI.
- [ ] Na aba Pavimentos, selecionar um pavimento hachura em cinza claro as ocorrências dele no corte; as colunas de fck em branco usam o fck do edifício.
- [ ] Cobrimentos mostra a norma por elemento, inclusive em contato com o solo e com a água; substituir exige justificativa.
- [ ] Critérios lista os valores do edifício (cópia do padrão). Salvar como template e Criar com base em template preenchem a janela. Projeto › Dados › Novo edifício cria outro edifício (Ctrl+Z desfaz).
- [ ] Em Ocorrências aparecem os avisos de auditoria (uso, vento).

**2. Projeto** (capturas `C2` a `C8`)
- [ ] Arquivo › Novo projeto: o assistente pede obra, unidades (TQS por padrão: tf, tf·m) e norma **NBR 6118:2023 + Emenda 2026**.
- [ ] Etapa 1 › Projeto: Edifício e Pavimentos (Tipo ×8 encadeia as cotas), Materiais (Eci/Ecs com a origem de cada valor), Seções (prévia e propriedades), Durabilidade e Incêndio.
- [ ] Pendências aparecem em Ocorrências; Ctrl+Z desfaz cada janela aplicada; salvar e abrir de novo devolve tudo.

**3. Critérios** (capturas `C7`, `D2B-4`)
- [ ] Etapa 1 › Critérios › Central de critérios: valor efetivo, padrão, faixa, item da norma, de onde vem.
- [ ] Sobrescreva γc por edifício: o aviso embaixo diz o que é invalidado **e as etapas** (Dimensionamento).
- [ ] Etapa 4 › Estabilidade: o ⚙ no canto do grupo abre a Central só com os critérios daquele grupo. O filtro "Alterados do padrão" mostra só os sobrescritos.

**4. Seleção, aba contextual e barra de opções** (captura `D2B-3`)
- [ ] Selecione um pavimento na árvore: aparece **Modificar | Pavimento** à direita, em verde; limpar a seleção volta à aba anterior.
- [ ] "Pavimento de trabalho" muda o seletor **Pavimento** da barra azul; trocar de etapa mantém pavimento e seleção.
- [ ] Etapa 2 › Viga (ou `V` com o foco na planta): a faixa de opções mostra Seção, DFS (cm), Referência e Carga linear (**tf/m** no perfil TQS). Enter aceita, Esc cancela; ao voltar, os valores aceitos estão lá. Laje sem h recusa o Enter e diz qual campo falta.

**5. Busca** (captura `D2B-5`)
- [ ] `Ctrl+F` e digite "viga": resultados agrupados (Comandos com caminho e atalho, Critérios). Enter executa o primeiro.
- [ ] Digite o nome de um pavimento ou de uma seção: escolher seleciona na árvore. "15.5.3" acha o limite de γz.

**6. Funcionalidades** (captura `D2B-6`)
- [ ] Etapa 1 › Projeto › Funcionalidades: concreto armado travado. Desligue Protensão: a aba Protensão some do Dimensionamento.
- [ ] Busque "cabos": o resultado diz "Protensão desligada: escolha para ativar"; escolher pergunta se liga; Ctrl+Z desliga de novo.
- [ ] Desligue Incêndio: o botão Incêndio some e a Durabilidade deixa de mostrar o TRRF.

**7. Preferências, camadas e cargas** (capturas `D1`, `D2`, `D2C`)
- [ ] Arquivo › Preferências: perfil de unidades, pastas, recuperação automática, atalhos (conflito é recusado).
- [ ] Etapa 1 › Bibliotecas › Camadas CAD: importe os seus `LAYERST.DAT` de formas e de armaduras (59 e 10 regras).
- [ ] Etapa 1 › Bibliotecas › Tabela de cargas: importe o `NBR-6120-2018.DAT`; deve mostrar 22 tabelas, 78 categorias, 534 cargas, valores em tf/m² no perfil TQS e a origem da carga selecionada. Confira alguns valores com a norma (DUVIDAS D-09).

**8. Corte esquemático e modelador pelo pavimento** (capturas `edificio`, `aba_modelo`, `parametros_visualizacao`, `padroes_titulo`)
- [ ] O corte dos Dados do edifício tem ático e cobertura mais estreitos e térreo e fundação mais largos, como o seu DXF; muda com o número de pavimentos (D.2I).
- [ ] Duplo clique num pavimento da árvore abre o modelador numa aba e ativa a etapa Modelo; a aba Modelo tem Pavimentos, Planta, Elementos, Configurações e Consistência (D.2J).
- [ ] Configurações › Parâmetros de visualização e Padrões de título abrem as janelas; Consistência lista erros que impedem o processamento.

**9. Pilar e viga no painel Propriedades** (capturas `propriedades_pilar`, `propriedades_pilar_plantas`, `propriedades_viga`)
- [ ] Colocar um pilar ou uma viga mostra os dados no painel Propriedades em grupos recolhíveis: seção e inserção, trabalha em, nasce e morre por planta com seção por lance, vínculos e molas, detalhar, cobrimento e fck diferenciados; na viga, mesa colaborante, divisores de inércia, transição, temperatura, independe de laje (D.2K).
- [ ] Valor fora da faixa fica vermelho e o Aplicar desliga, com o motivo.

**10. Abas de lançamento, aba Ver e Ferramentas** (capturas `aba_pilares`, `aba_vigas`, `aba_cargas`, `lancadores`, `aba_ver`, `tema_escuro`, `menu_ferramentas`)
- [ ] Na etapa Modelo, as abas Pilares, Vigas, Lajes, Fundações e Cargas têm os comandos pedidos (em construção); Cargas tem os tipos de cobertura e o catálogo de reservatórios como dados (D.2L).
- [ ] Ver: ligar e desligar painéis, Tema claro/escuro, vistas lado a lado (planta + 3D ou planta + elevação), modelos de vista (D.2M).
- [ ] Menu Ferramentas: compactar e restaurar modelo, editores de folhas, listagens, carimbos, notas e blocos (em construção) (D.2N).

**11. Área de trabalho maximizada** (capturas `colocar_pilar`, `area_maxima`, `ribbon_minimizado`)
- [ ] Ao iniciar Pilar ou Viga aparece a aba verde **Modificar | Colocar pilar/viga**; Modificar (Esc) encerra.
- [ ] Duplo clique numa aba (ou `Ctrl+F1`) recolhe o ribbon; `F11` deixa só a área de trabalho; Ocorrências, Processamento e Comandos ficam num botão com a contagem na barra de estado (D.2R).

**12. Anotações, compatibilização, emissão e memorial** (capturas `anotacoes`, `compatibilizacao`, `pasta_compatibilizacao`, `lista_emissao`, `criar_folha`, `pasta_desenhos`, `criterios_pranchas`)
- [ ] Na árvore do edifício aparecem Anotações, Compatibilização, Memorial e Lista de emissão; as pastas mostram quantas anotações estão abertas.
- [ ] Documentação › Anotar › Anotações: nova anotação com categoria, status, autor, data e planta; Compatibilização filtra por disciplina (EST×HID, EST×ARQ, EST×ELE…).
- [ ] Criar folha numa pasta Desenhos sugere o título (conteúdo + planta); a folha entra na lista como "Em edição".
- [ ] Lista de emissão: filtrar por status, trocar status, Emitir escolhidas (R00, depois R01…); folha já emitida não volta a "Em edição" à mão.
- [ ] Critérios de pranchas abre a janela no estilo "Pranchas e RA" (valores iniciais do Estructo, DUVIDAS D-14). Memorial abre uma aba em construção.

**13. Tipos especiais e etapas 9 e 10** (capturas `novo_edificio`, `etapa_geotecnia`, `etapa_protensao`)
- [ ] O uso aceita "Muro de arrimo / contenções" e "Somente protensão de vigas isoladas".
- [ ] `Ctrl+9` abre **Geotecnia** (Sondagens, Contenções) e `Ctrl+0` abre **Protensão** (Vigas protendidas), sempre visíveis.

**14. Vento e Processamento** (capturas `vento`, `processamento`, `processamento_pavimento`)
- [ ] Dados do edifício › Vento: clique no mapa no local da obra; aparecem as duas isopletas vizinhas e a sugestão (a maior). O V0 só muda com "Usar a sugestão". S1, categoria, classe e S3 informados; nenhuma força calculada.
- [ ] `F5`: janela Processamento com os grupos do global e os atalhos Somente esforços, Esforços e armaduras e Tudo; a tabela diz o que rodaria e por quê.
- [ ] Modelo › Processar o pavimento: abre em "Só o pavimento" com a planta de trabalho; sem global (ou com o modelo alterado depois dele) fica **Bloqueado** e diz que o global é obrigatório (PRC-03, DUVIDAS D-16).
- [ ] Depois do global, «Só o pavimento» com Lajes, Vigas e Pilares: só os detalhes dessa planta são refeitos (e os dos pilares que passam por ela); os das outras ficam como estão, e os Relatórios continuam os do edifício inteiro (G.9).
- [ ] "Processar" só registra o plano no painel Processamento.

**O que ainda falta em relação ao Conceito A** (entra nas próximas fases, não bloqueia este aceite)
- Vistas reais: planta desenhada, 3D sincronizado, indicador XYZ, seleção nas vistas e lançamento por clique (ADR do renderer, G02). Hoje as vistas são o fundo com o aviso "em construção".
- Lajes, fundações e escadas no painel Propriedades (pilar e viga já estão); menu do botão direito; atalhos de duas letras; barra de acesso rápido; linha de comando ligada à busca.
- Estados ⚠/✖/✓ por etapa na barra de etapas e execução do Processar, que dependem do cálculo e da invalidação por dependência (G01, G05).
- Perfis de área de trabalho por etapa (3.12); idiomas além do pt-BR.
- Ações e combinações, modelo analítico, resultados, armaduras e o conteúdo das pranchas das outras telas do Conceito A.

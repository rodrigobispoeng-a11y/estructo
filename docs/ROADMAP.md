# Roadmap do Estructo

Fila de trabalho dos agentes. Regra: pegar o **primeiro** `[ ]`, fazer só ele, marcar `[x]` com
teste verde e registrar em `PROGRESSO.md`. Itens grandes podem ser quebrados aqui mesmo antes de
começar. Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO:` e só são marcados `[x]` depois da
resposta do Eng. Rodrigo, registrada em PROGRESSO.

Ordem escolhida pelo Eng. Rodrigo em 05/11/2026: **interface primeiro** (janelas, botões, layout,
janelas de entrada de dados e configurações); inventário, protocolo TQS e análise depois.
Enquanto não houver cálculo, nenhuma tela mostra resultado de engenharia: só entrada de dados.
Referência: `docs/PLANEJAMENTO.md` seções 3 (Conceito A), 4.2 (cadastro), 7.2 (critérios) e 16.

## Fase A — Base do repositório
- [x] A.1 Esqueleto: pacotes `estructo/` (domínio, sem Qt) e `estructo_ui/` (telas PySide6), `tests/` com teste de fumaça, `pytest.ini`, `requirements.txt` e `requirements-dev.txt` com versões fixas (PySide6, pytest, pytest-qt), `.gitignore` (inclui `.venv/`, `logs/`, `baselines/`, `privado/`), `app.py` que abre uma janela vazia, CI no GitHub Actions em `windows-latest` rodando a suíte com Qt em modo `offscreen`
- [x] A.2 Atalho de teste para o Eng. Rodrigo (`Abrir Estructo.cmd` + `iniciar.ps1`): cria o `.venv` na primeira vez; faz `git pull`; reinstala dependências só se `requirements*.txt` mudou; roda a suíte rápida e avisa se falhar; abre o app. Opção `-Versao <tag>` para voltar a uma versão aceita. Documentar em `docs/TESTAR.md`
- [x] A.3 [validação] Decisões que a interface precisa: ADR-0001 unidades canônicas (proposta do PLANEJAMENTO 8.2: SI kN·m na análise, mm na armadura, radianos internos; unidades de apresentação configuráveis) e ADR-0002 toolkit de interface (PySide6, LGPL, Qt 6; o renderer 3D continua para o ADR do G02). Registro de licenças em `docs/inventario/LICENCAS.md`

## Fase B — Shell Conceito A (PLANEJAMENTO 3.1 a 3.3)
- [x] B.1 Tokens visuais em `estructo_ui/tema/` (cores, tipografia, espaçamentos, ícones) a partir de `design/conceitos/` (faixa azul-marinho, painéis claros, verde-petróleo para seleção, âmbar aviso, vermelho erro) e folha de estilo Qt. Página de amostra com todos os componentes; captura em `docs/capturas/B1.png`
- [x] B.2 Janela principal: barra superior (projeto ativo, salvar, desfazer/refazer, pesquisa de comandos), ribbon com as abas na ordem do PLANEJAMENTO (Projeto, Modelagem, Vigas, Pilares, Lajes, Fundações, Protensão, Análise, Detalhamento, BIM), árvore à esquerda, área central com abas de vista (vazias, identificadas "em construção"), inspector à direita, área inferior (Ocorrências, Processamento, Comandos), barra de estado (unidades, coordenadas, contexto). Comparar com `design/conceitos/estructo-modelagem-clara-v01.png`
- [x] B.3 Painéis acopláveis e redimensionáveis, layout salvo por usuário, comando "Restaurar layout padrão"; troca de aba do ribbon preserva seleção e contexto
- [x] B.4 Sistema de comandos: registro central de comandos (nome, ícone, atalho, aba do ribbon), pesquisa de comandos na barra superior, atalhos configuráveis, desfazer/refazer por comando com `QUndoStack` (arrastar contínuo = um desfazer)
- [x] B.5 Componentes de entrada reutilizáveis: campo numérico com unidade de apresentação e conversão na borda, validação com estado inválido visível (texto + ícone, não só cor), aplicar/cancelar inequívocos, valores mistos em seleção múltipla, campo de escolha, tabela editável. Testes com pytest-qt
- [x] B.6 Inspector genérico: mostra as propriedades do objeto selecionado a partir de uma descrição declarativa (sem tela feita à mão por objeto); seleção sincronizada árvore ↔ inspector

## Fase C — Janelas de entrada de dados (PLANEJAMENTO 4.2)
Cada janela grava no modelo de domínio de `estructo/` (dataclasses validadas, sem Qt), com teste do modelo e teste da tela.
- [x] C.1 Modelo de domínio mínimo: Obra, Projeto, Edifício, Pavimento, Material, Seção, Critério, com IDs persistentes, validação e revisão; salvar/abrir em arquivo **provisório** (JSON identificado como formato provisório até o ADR de persistência do G01)
- [x] C.2 Assistente "Novo projeto" curto (ENT-01): identificação, local, autores, unidades de apresentação, norte, origem e referencial altimétrico; o projeto pode ser salvo incompleto, identificado como tal
- [x] C.3 Edifício e pavimentos (ENT-02, ENT-03): corpos, juntas, tabela de pavimentos com cotas, alturas, tipo e ocorrências; alterar um tipo mostra quais instâncias mudam
- [x] C.4 Materiais (ENT-04): concreto e aço com resistências, módulos, densidades; cada valor com origem (norma/item ou usuário) e domínio válido
- [x] C.5 Seções (ENT-05): forma paramétrica (retangular, T, L, circular) com prévia desenhada e propriedades calculadas (área, inércias, torção); overrides identificados. Propriedades geométricas com teste de oráculo manual
- [x] C.6 Durabilidade e incêndio (ENT-09, ENT-10): classe de agressividade por região, cobrimento nominal com item da norma, TRRF
- [x] C.7 Critérios como objeto (PLANEJAMENTO 7.2): tela com valor efetivo, padrão, faixa, unidade, referência normativa (só o item), escopo (escritório → edifício → pavimento → elemento) e de onde vem cada valor; edição de normas por projeto (NBR 6118:2026 padrão, perfil 2014 marcado "só validação")
- [x] C.8 Bibliotecas do escritório: salvar/importar conjuntos de materiais e critérios; comparação antes/depois ao aplicar uma biblioteca ao projeto

## Fase D — Configurações do programa
- [x] D.0 Renomear o perfil normativo "NBR 6118:2026" para "NBR 6118:2023 + Emenda 2026" no código (`estructo/modelo`, `criterios.py`, `normas/*`, janela de critérios) e nos testes, com leitura dos projetos provisórios já salvos com o nome antigo (teste de compatibilidade). Decisão do Eng. Rodrigo em 05/11/2026 (DUVIDAS D-10)
- [x] D.1 Janela de configurações: unidades de apresentação (com perfil "TQS" pronto, conforme `docs/inventario/TQSW.md` 2.3), idioma dos rótulos, tema (claro padrão), atalhos, pastas padrão, recuperação automática
- [x] D.2 Tabelas de conversão de camadas para exportação CAD: importar os arquivos `LAYERST.DAT` (formas e armaduras, formato no PLANEJAMENTO 13.5), mostrar a tabela, uma por tipo de desenho. A de armaduras se aplica à prancha de plotagem (níveis 1–14), não ao desenho de elemento (níveis 200–255): ver `docs/desenho/PADRAO-DESENHO-ARMACAO.md` seção 3. Teste com arquivo sintético no mesmo formato (o real fica fora do repositório)
- [x] D.2A [validação] Acesso às ferramentas: o Eng. Rodrigo aprova, ajusta ou recusa o ADR-0003 e as dez decisões da seção 8 de `docs/interface/ACESSO-FERRAMENTAS.md` (barra de etapas, ribbon por etapa, aba contextual, barra de opções, inspector tipo × instância, Central de critérios com ⚙ por grupo, Processar com plano, busca universal e atalhos, funcionalidades por projeto). Documento e ADR já escritos em 05/11/2026; falta só a decisão
- [x] D.2B Reorganizar o shell conforme o ADR-0003 aprovado. Quebrar em sub-itens ao começar (sugestão: registro de comandos com etapa/contexto/critérios/palavras; barra de etapas com estado; ribbon por etapa com aba Ver fixa; aba contextual; barra de opções; ⚙ abrindo a Central filtrada; busca universal com elementos e critérios; teste dos limites de crescimento da seção 5). Sem resultado de engenharia: comandos sem cálculo continuam "em construção"
  - [x] D.2B.1 Registro com etapa: declaração das 8 etapas, das abas de cada etapa (aba Ver comum) e dos grupos em ordem fixa (ACESSO-FERRAMENTAS 3.3 e 3.4); `Comando` ganha etapa, contexto, critérios e palavras; ids atuais mantidos; teste dos limites da seção 5 e de que todo comando aparece na busca
  - [x] D.2B.2 Barra de etapas vertical (Ctrl+1 a Ctrl+8) trocando o ribbon; estado de cada etapa (atual; ⚠/✖/✓ ficam para quando houver cálculo); barra superior com seletor de pavimento e botão Processar (F5, "em construção")
  - [x] D.2B.3 Aba contextual `Modificar | <tipo>` e barra de opções do comando ativo: mecanismo com teste (seleção na árvore de pavimento, material e seção; Esc cancela); comandos de elementos continuam "em construção"
  - [x] D.2B.4 Lançador ⚙ por grupo abrindo a Central de critérios filtrada no assunto; filtro "alterados do padrão"; cada critério declara as etapas que invalida
  - [x] D.2B.5 Busca universal agrupada (comandos com caminho e atalho, critérios, pavimentos, materiais e seções; Ctrl+F)
  - [x] D.2B.6 Funcionalidades por projeto (concreto armado sempre; protensão e as demais desligáveis) escondendo abas e comandos; busca oferece "ativar funcionalidade"
- [x] D.2C Biblioteca de cargas: importador do formato `NBR-6120-2018.DAT` do TQS em `estructo/` (sem Qt) e janela de consulta/escolha com busca, origem gravada em cada carga, apresentação em kN ou tf. Teste com arquivo sintético e teste opcional com o real (fora do Git). Especificação em `docs/cargas/TABELA-CARGAS.md`
- [x] D.2D Tela inicial revista (pedido do Eng. Rodrigo em 07/11/2026, ADR-0003 rev. 1): etapas numa faixa horizontal no topo; lateral Edifícios com árvore (edifício › pavimento › formas, pilares, vigas, lajes) e, ao lado, a coluna Itens da pasta (miniatura + nome por linha, como no TQS); centro com vista principal única do item escolhido; clique abre o modelador ou o editor gráfico ("em construção")
- [x] D.2E Ajustes do estudo Estructo × TQS (adotados pelo Eng. Rodrigo em 07/11/2026, ADR-0003 rev. 2): editor em aba ao lado de "Início"; Início só para ver (duplo clique ou "Abrir no …" abre); pasta da árvore troca a etapa; árvore como no TQS (Espacial, Pilares, Fundações no edifício; Vigas, Lajes, Escadas no pavimento); coluna com produtos da pasta em seções, busca, caminho e estado; Propriedades e barra de desenho só no editor; fundo escuro opcional
- [x] D.2F Dados do edifício (pedidos do Eng. Rodrigo em 07/11/2026): janela em abas como no TQS (Gerais, Modelo, Pavimentos, Materiais, Cobrimentos, Critérios) com corte esquemático à esquerda (pavimento em edição hachurado, fundação por blocos ou sapatas); uso em lista fechada; norma por edifício; modelo IV ou VI; fck do edifício e por planta; CAA e cobrimentos com solo e água; critérios próprios copiados do padrão; templates de edifício; Novo edifício; auditoria (uso × garagem, vento); etapas sem número na faixa
- [x] D.2G Unidades do projeto por categorias, em tf ou SI, com casas decimais (pedido de 07/11/2026, como as Unidades de projeto do TQS); árvore: pastas do pavimento (Elementos especiais, Reservatórios, Plantas, Listagens, Desenhos, Dados, Critérios) e do edifício (Contenções, Piscinas)
- [x] D.2H Início com edifícios recentes (miniaturas; duplo clique abre o projeto com o edifício selecionado) e Novo edifício começando pela escolha de template e do que criar (edifício ou template), como no Revit (pedidos de 07/11/2026)
- [x] D.2I Corte esquemático fiel ao modelo DXF do Eng. Rodrigo (COR-01): pavimentos do topo (ático e cobertura) mais estreitos, térreo e fundação mais largos na base, adaptado ao número de pavimentos; mesma figura nos Dados do edifício e, depois, nas folhas de fôrmas e locação (DOC-07)
- [x] D.2J Modelador pelo pavimento (MOD-01, MOD-03, MOD-04): duplo clique no pavimento abre o modelador e ativa a etapa Modelo; aba Modelo com os grupos Pavimentos, Planta (referência externa e ligar/desligar, copiar planta entre pavimentos, transformação global), Elementos (renumerar, modos de captura, filtro de seleção por tipo), Configurações (parâmetros de visualização), Consistência (abre a lista da auditoria) e Visualização; Processar bloqueado enquanto houver erro, com a lista do que impede
- [x] D.2K Propriedades de pilar e viga no inspector (MOD-02, MOD-10, MOD-11): campos do domínio sem cálculo (seção e inserção, trabalha em, nasce/morre por planta e seções por lance, vínculos e molas, detalhar, cobrimento e fck diferenciados, mesa colaborante, divisores de inércia, transição, temperatura, independe de laje, adaptação plástica…), com validação e teste do modelo; escopo "todas as plantas com a mesma seção" ou "só a atual"
- [x] D.2L Abas de lançamento do modelador (MOD-11 a MOD-16): Pilares, Vigas, Lajes, Fundações e Cargas com os comandos pedidos registrados ("em construção"), tipos de cobertura do plano de cobertura e catálogo de reservatórios como dados (sem distribuição de carga)
- [x] D.2M Aba Ver no estilo da aba Vista do Revit (VIS-01 a VIS-03, MOD-05, MOD-06): Interface do usuário (ligar/desligar painéis), Tema claro/escuro (escuro com laterais azul-aço e fundo azul quase preto), Vistas lado a lado (planta + 3D ou planta + elevação), parâmetros de visualização com modelos de vista (modelagem, fôrmas, verificação) e estilo por janela; Vista 3D em janela separada e Chamada de detalhe como "em construção"
- [x] D.2N Menu superior Ferramentas (FER-01): compactar e restaurar modelo, editores de folhas, listagens, carimbos, notas e blocos de detalhes típicos ("em construção" até os gates correspondentes)
- [x] D.2R Área de trabalho maximizada (pedido de 07/11/2026, prints do Revit e do TQS como referência): aba "Modificar | Colocar pilar/viga/laje" ao iniciar um comando de criação, com Modificar (Esc) para encerrar; ribbon minimizável (duplo clique na aba ou Ctrl+F1); Área de trabalho máxima (F11); Ocorrências, Processamento e Comandos recolhidos num botão com a contagem na barra de estado; laterais do modelador com ≈ 13 % da tela; rótulos grandes do ribbon em duas linhas
- [x] D.2O Áreas novas do edifício (ANO-01, ANO-04, MEM-01, DOC-02, DOC-05, DOC-13, TIP-01 a TIP-03): pasta Anotações com modelo de dados (categoria, descrição, data, autor, status) e lista; Compatibilização por disciplina (EST×HID, EST×ARQ, EST×ELE…); Memorial (casca); Lista de emissão com status (em edição, aguardando emissão, emitida, atualizar); Criar folha na pasta do pavimento; janela de critérios de distribuição de pranchas (folha, selo, margens, espaçamentos, caderno, ordenação, relação e resumo do aço); tipos de edifício Muro de arrimo/contenções e Somente protensão de vigas isoladas; etapas Geotecnia e Protensão (casca)
  - [x] D.2O.1 Anotações e Compatibilização (ANO-01, ANO-04): modelo de dados por edifício, arquivo, validação, pastas na árvore com as abertas no rótulo, janela de lista e ficha, Documentação › Anotar › Anotações e BIM › Coordenação › Compatibilização
  - [x] D.2O.2 Memorial (casca, MEM-01), Lista de emissão com status (DOC-02) e Criar folha na pasta do pavimento (DOC-13)
  - [x] D.2O.3 Janela de critérios de distribuição de pranchas (DOC-05), sem o algoritmo de distribuição
  - [x] D.2O.4 Tipos de edifício Muro de arrimo/contenções e Somente protensão de vigas isoladas (TIP-01); etapas Geotecnia e Protensão em casca (TIP-02, TIP-03)
- [x] D.2Q Aba Vento nos Dados do edifício (pedido de 07/11/2026): V0 com mapa de isopletas lido de DXF (DXF digitalizado pelo escritório do Eng. Rodrigo em `estructo/normas/dados/isopletas-nbr6123.dxf`, DUVIDAS D-13), clique no mapa mostra as isopletas vizinhas e sugere a maior; S1, S2 (categoria e classe) e S3 informados; sem cálculo de forças (G05)
- [x] D.2P Janela de Processamento global por grupos (PRC-01) e de processamento do pavimento, mostrando o plano (o que está desatualizado e o que rodaria) sem calcular; regra de PRC-03 (forma alterada obriga processamento global) testada no modelo
- [x] D.2S Pedidos de 09/11/2026 nos Dados do edifício (PAV-01 a PAV-03, COR-02 a COR-04, MOD-23, VEN-01): nome do pavimento pelo tipo e numeração 0, 1, 2…; subsolo, mezanino e ático em posição válida; corte com térreo, garagem e subsolo largos e só ático, barrilete e reservatório reduzidos; sigla de três letras; texto dos Modelos IV e VI; isopletas que cercam o ponto; fck da planta por lista; fundação Não definido (padrão) e Radier
- [x] D.2T Pedido de 09/11/2026 na aba Vento (VEN-02): tabela de casos de vento com ângulo, Ca digitado e cota inicial, excentricidade em todos os casos e casos nas plantas; o Calcular Ca fica em construção até o G05
- [x] D.3 [validação] Aceite da interface: roteiro de teste em `docs/TESTAR.md` (o que clicar e conferir), capturas de todas as janelas, lista do que ainda falta em relação ao Conceito A. Tag `ui-a-aceito`

## Fase E — Inventário, protocolo TQS e decisões de base (restante do G00)
- [x] E.1 Inventário dos projetos da família, um arquivo por projeto em `docs/inventario/` (origem e versão conferidas, módulos, unidades, sinais, testes rodados, dependências, cópias divergentes, segredos apenas apontados, veredito). Quebrar em sub-itens por projeto: FNSvigas (com protensão), CalcPunc (com `importacao_tqs/` e `exportar_tqs.py`), Nokkentved, SapCalc, FundaCalc e BlocoCalc, MuroCalc e ProCalc. BlocoCalc e ProCalc desconsiderados pelo Eng. Rodrigo em 08/11/2026
  - [x] E.1a FNSvigas/VigaCalc, com protensão (`docs/inventario/FNSvigas.md`)
  - [x] E.1b CalcPunc, com `importacao_tqs/` e `exportar_tqs.py`
  - [x] E.1c Nokkentved: está dentro do FundaCalc (`blocos/`), tratado no E.1e por decisão do Eng. Rodrigo em 08/11/2026
  - [x] E.1d SapCalc
  - [x] E.1e FundaCalc (com as cópias em `fundacalc/apps/`); BlocoCalc desconsiderado
  - [x] E.1f MuroCalc
  - [x] E.1g ProCalc: desconsiderado pelo Eng. Rodrigo em 08/11/2026
- [x] E.2 Matriz consolidada de reaproveitamento em `docs/inventario/README.md`
- [x] E.3 Hardware de referência: `tools/sistema.py` grava `docs/hardware/<maquina>.md` (rodado no Predator Helios 300 em 08/11/2026: `docs/hardware/predator-helios-300.md`)
- [x] E.4 [validação] Lista de dispositivos alterados da NBR 6118 entre a 2014 e a 2023 com a emenda de 2026 (`docs/normas/delta-6118-2014-2026.md`), só itens, tema e efeito, sem texto da norma. Ponto de partida: diferenças entre os perfis 2014 e 2023 da instalação do TQS (`docs/inventario/TQSW.md` 2.1)
- [x] E.5 Protocolo TQS (`docs/validacao/PROTOCOLO-TQS.md`) e esquema do manifesto de caso em código (`estructo/validacao/manifesto.py`) com testes em manifestos fictícios
- [x] E.6 Mapa dos parâmetros de calibração do TQS (`docs/validacao/parametros-calibracao.md`), partindo da árvore de critérios e dos arquivos de casos e combinações da instalação (`docs/inventario/TQSW.md` 2.2 e 2.7)
- [x] E.7 [validação] Proposta de tolerâncias por grandeza (`docs/validacao/TOLERANCIAS.md`)
- [x] E.8 [validação] Roteiros dos casos CT-C1 a CT-C5 e CT-01 a CT-04 para o Eng. Rodrigo modelar no TQS V22. Avaliar antes os edifícios de exemplo do TQS em `C:\TQSW\USUARIO\TESTE` como casos prontos (`docs/inventario/TQSW.md` 2.9)
- [x] E.9 Extratores das listagens do TQS em `estructo/tqs/`, com testes em listagens sintéticas: primeiro extrator, reações de pilares do `GREANA01.LST` (vindo do CalcPunc), com casas impressas e fator tf→kN do caso
- [ ] E.9b Extratores das demais listagens (pórtico espacial: esforços, deslocamentos, γz; grelha: esforços e flechas) a partir das listagens reais do CT-17 (`MODELO-PADRÃO-ESTRUCTO`), anonimizadas em sintéticas. Depende de o Eng. Rodrigo processar o modelo no TQS V22 (em 08/11/2026 a pasta ainda não tinha listagens)
- [x] E.10 [validação] Aceite do G00 e proposta detalhada do G01 e do G02 neste ROADMAP. Tag `g00-aceito`. Material em `docs/gates/G00-ACEITE.md`; fases H a K abaixo; ADR-0004 a ADR-0006 propostos

## Fase H — G01: elementos, comandos, desfazer e arquivo de projeto (proposta de 08/11/2026)
Pedido do Eng. Rodrigo em 08/11/2026: começar o modelador gráfico, o 3D e a geração da grelha e do
pórtico. Ordem aprovada pelo Eng. Rodrigo em 08/11/2026 (aceite do E.10): H (G01) → I (G02) → J (G05A) → K (G05, sem esforços).
- [x] H.1 Elementos físicos com ID e revisão (contrato PhysicalElement, PLANEJAMENTO 8.1 e 8.2): pilar e viga revistos, laje (contorno poligonal, furos, espessura, rebaixo) e abertura; relações por ID (viga apoiada em pilar ou viga, laje contornada por vigas); validação com testes
- [x] H.2 Comandos de domínio transacionais (criar, alterar, apagar, mover, copiar) que devolvem uma diferença (criados, alterados com antes e depois, apagados); rollback quando a validação recusa; desfazer e refazer no domínio, ligados ao `QUndoStack` na borda
- [x] H.3 Pavimento tipo: um elemento do tipo vale em todas as ocorrências; editar uma ocorrência isolada cria uma exceção visível (PLANEJAMENTO 5.1)
- [x] H.4 Revisões e snapshots imutáveis (PLANEJAMENTO 8.3): cada comando confirmado avança a revisão; um snapshot congelado da revisão r não muda quando o modelo vai a r+1; teste de que um resultado de r42 é identificado como r42 com o modelo em r43
- [x] H.4b Diferenças alimentando a invalidação: é o item G.1 (PRC-03, PRC-04), feito aqui; forma alterada marca processamento e pranchas como desatualizados, com teste de invalidação
- [x] H.4c [validação] Especificação do modelo analítico desde o G01 (PLANEJAMENTO 16): é o K.1, adiantado para cá
- [x] H.5 Arquivo de projeto pelo ADR-0004 (depois de aprovado): gravar e abrir, gravação atômica, recuperação depois de queda, migração do JSON provisório mantendo os IDs, medição no edifício sintético de 10 pavimentos; compactar e restaurar modelo (G.15, FER-01)
- [x] H.6 [validação] Aceite do G01 (ACEITO pelo Eng. Rodrigo em 09/11/2026): roteiro em `docs/TESTAR.md`

## Fase I — G02: renderer 3D e vista 3D do modelo
- [x] I.1 Interface `Cena3D` (aplicar diferença, selecionar, cortar, câmera) com renderer nulo para os testes do CI; geometria dos sólidos por extrusão em `estructo/geometria/` (ADR-0006) com oráculo manual de área, volume e centroide
- [x] I.2 [validação] Ensaio VTK × QWebEngine com three.js (ADR-0005): conjuntos de 1 mil, 10 mil e 100 mil elementos, percurso repetível, métricas da 14.4, rodado no Predator; relatório `docs/hardware/ensaio-renderer.md`; o Eng. Rodrigo aprova o ADR-0005
- [x] I.3 Vista 3D no shell com o renderer escolhido: atualização por diferença, três modos (pavimento isolado, vizinhos esmaecidos, edifício), órbita, pan, zoom ao cursor, enquadrar, cubo de orientação, vistas ortogonais
  - [x] I.3a Base sem tela: triangulação com furos (`estructo/geometria/triangulacao.py`), modos e vistas padrão na `Cena3D` (D-26), malha dos prismas e `RendererVTK` com lotes por pavimento e tipo, estados, seleção, corte e câmera
  - [x] I.3b Widget da vista 3D (órbita, pan, zoom ao cursor, enquadrar, cubo de orientação, vistas ortogonais, troca de modo) e ligação no shell (tela inicial e janela 3D do modelador) com atualização por diferença; captura
- [x] I.4 Seleção por buffer de IDs (inclusive barra fina entre muitas e depois de um corte), seleção cruzada com árvore e inspector, ocultar, isolar, transparência, plano e caixa de corte
  - [x] I.4a Base sem tela: escolha por buffer de IDs no `RendererVTK` (raio de 5 px, respeita corte, modo e ocultar), ocultar, isolar, mostrar tudo e transparência na `Cena3D` (D-27), caixa de corte (seis planos)
  - [x] I.4b Na tela: clique e Ctrl+clique no 3D, seleção cruzada com árvore e inspector, comandos ocultar, isolar, mostrar tudo e transparência, plano e caixa de corte manipuláveis; captura
- [x] I.5 Teste de desempenho: latência edição→3D por elemento, por pavimento e por desfazer, e latência de seleção depois de corte, medidas e registradas, com limite provisório (O2)
- [x] I.6 [validação] Aceite do G02 (ACEITO pelo Eng. Rodrigo em 09/11/2026) (G.2 entra aqui na parte de janela própria, cor e transparência)
  - [x] I.6a Vista 3D em janela própria (segue seleção, diferenças e projeto) e cor por elemento por vista (G.2/VIS-05, parte do G02); transparência já na I.4
  - [x] I.6c Seção cortada preenchida (VIS-06, pedido de 09/11/2026): no plano e na caixa de corte, cada elemento cortado mostra a seção cheia, com cor de preenchimento, hachura, cor da hachura e espaçamento configuráveis; cálculo da seção com teste de área
  - [x] I.6d Caixa Estilos de visualização (VIS-07): cor e transparência por tipo (valem para todo o modelo, inclusive os elementos novos), para os selecionados e para todos; estilo do corte; gravado no projeto
  - [x] I.6b [validação] Documento de aceite do G02 e roteiro de conferência no PC (`docs/gates/G02-ACEITE.md`, `docs/TESTAR.md` seção I.6); VALIDADO em 09/11/2026

## Fase J — G05A: modelador de pavimento com 3D simultâneo
- [x] J.1 Planta de lançamento em `QGraphicsView` (ADR-0006): pavimento ativo e vizinhos esmaecidos, eixos e grade, zoom e pan, snaps (ponto, interseção, perpendicular, ortogonal, distância digitada)
- [x] J.1d Barra de controle da vista no rodapé da planta (PLA-11 e PLA-12, pedidos de 09/11/2026, como a do Revit): escala da vista 1:N (a do desenho impresso: só muda o tamanho de textos, títulos e símbolos, não o zoom; corrigido no J.1f); vizinhos, grade, hachuras, enquadrar, Ortogonal (F10) e Sistema local com ângulo qualquer (PLA-15). Hachura cinza-claro em vigas com desnível e pilares com variação de seção, no modelo de vista (resposta à D-30)
- [x] J.1e Vazio na planta (PLA-17, pedido de 09/11/2026): painel fechado pelos eixos das vigas e sem laje lançada ganha o X azul de canto a canto, como no TQS (hipótese D-31)
- [x] J.1f Escala da vista é a do desenho (PLA-18, Eng. Rodrigo em 09/11/2026): 1:N só dimensiona textos, títulos e símbolos (altura no papel × N); não é zoom; padrão 1:50 (hipótese D-32); a folha poderá trocar a escala da vista quando existir
- [x] J.1g Título da viga acima da face superior, em qualquer escala, e grip para mover o título (PLA-19 e PLA-20, pedido de 09/11/2026): deslocamento gravado na viga (`deslocamento_titulo`), com desfazer; Ctrl + clique no grip volta à posição automática. Grips de títulos de pilar e laje ficam para depois
- [ ] J.1c Corte rebatido na planta (PLA-10, pedido de 09/11/2026): o usuário indica o alinhamento (dois pontos com snap), a seção vertical dos elementos do pavimento (`geometria.secao_corte`) aparece rebatida sobre a planta, cheia, com o título do corte (letra) e as marcas nas pontas; fica gravada no projeto, por planta; tipos com profundidade, de todo o edifício e renderizado ficam para depois
- [ ] J.2 Lançar pilares (clique, seção, ângulo, ponto de inserção) e vigas (polilinha entre apoios, seção), com prévia fantasma no 3D. Inclui a janela de inserção por elemento (pedido de 09/11/2026, MOD-17, `docs/interface/PEDIDOS-09-11-2026.md`; posta na J.2 pelo Eng. Rodrigo em 09/11/2026): inserir pilar, viga e laje abre a janela de geometria e configurações básicas sem seção cadastrada antes, a seção usada entra sozinha na janela de Seções do projeto (sem duplicar), os últimos valores ficam lembrados por tipo, sapata e bloco com aviso "em construção" até as fundações. F2 cicla o vértice de inserção do pilar e a linha de inserção da viga (eixo, face superior, face inferior) e F4 gira o pilar 90° anti-horário, na barra de opções e com a prévia na planta (MOD-18 a MOD-20); U desfaz o último clique do comando ativo, como o vértice final da viga, sem sair do comando (MOD-22)
- [ ] J.2c Apoios de viga definidos pelo usuário (resposta à D-30 de 09/11/2026): em cada encontro de vigas (T, canto em L sem pilar, cruzamento de vigas retas) o usuário diz qual viga apoia em qual; a planta mostra o símbolo (barra ao longo da que recebe) e o modelo analítico usa a escolha; a dedução pela geometria fica só como proposta inicial
- [ ] J.2d Mover elemento (PLA-16, pedido de 09/11/2026): seleciona o elemento e tecla F4 ou M+Enter, ponto base e destino com snaps, ortogonal e sistema local, distância digitada; ação do modelo (desfazer). F4 por contexto: na inserção de pilar gira 90° (MOD-19)
- [ ] J.3 Lançar lajes: contorno detectado pelas vigas ou desenhado, furos e rebaixos
- [ ] J.3b Furo em viga (PLA-09, pedido de 09/11/2026): elemento hospedado na viga, janela "Dados de furos em vigas" (largura ou diâmetro, identificação, referência topo/eixo/base, rebaixo e altura, retangular ou circular, linha de chamada) e símbolo na planta com o título "Furo 20×20 H25"
- [ ] J.4 Editar pelos comandos da D.2L: mover, copiar, girar, espelhar, esticar, apagar, propriedades no inspector
- [ ] J.5 Planta, elevação e 3D lado a lado em tempo real (G.3, MOD-05)
- [ ] J.6 Consistência do lançamento: pilar sem apoio, viga sem apoio, laje aberta, nós quase coincidentes, como marcadores clicáveis na planta e no 3D (5.1, MOD-04)
- [ ] J.7 [validação] Aceite do G05A: cenário da 5.3 (20 pilares, 30 vigas, lajes com furo e rebaixo, 10 pavimentos, edição no tipo e numa ocorrência, desfazer tudo) sem divergência entre planta, 3D, árvore, inspector e tabelas e dentro das latências

## Fase K — G05: modelo analítico, pórtico espacial e grelhas (sem esforços)
Nenhuma tela mostra esforço, deslocamento ou reação antes do ADR do solver (G04) e da comparação com o TQS.
- [x] K.1 [validação] (feito no H.4c) Especificação do modelo analítico (contrato AnalysisSnapshot, PLANEJAMENTO 6.2): nós, barras, seções analíticas, eixos locais e sinais, offsets e trechos rígidos, vínculos, diafragma, origem de cada barra no elemento físico; parâmetros do mapa de calibração (E.6) que o gerador precisa
- [ ] K.2 Gerador do pórtico espacial (Modelo IV): pilares e vigas em barras, nós nas interseções, trechos rígidos, flexibilização viga–pilar, MULAXI e divisor de torção como critérios, apoios na fundação; teste de conectividade com oráculo manual num pórtico pequeno
- [ ] K.3 Gerador da grelha do pavimento: barras de laje com o espaçamento do critério (D-18), vigas como barras da grelha, apoio nos pilares pela hipótese do critério, largura tributária; teste com oráculo manual numa laje retangular
- [ ] K.4 Cargas para os geradores: peso próprio, cargas de laje da biblioteca NBR 6120, carga linear em viga; conversão para a grelha preservando resultante e momento; somatórios por caso e por pavimento (TOLERANCIAS item 3), marcados na tela como "não comparado com o TQS" até o K.7
- [ ] K.5 Vista analítica no 3D: sólido desligado, barras, nós, vínculos, eixos locais e cargas, com o aviso "não comparado com o TQS" até o K.7
- [ ] K.6 Checagem sem solver: nós soltos, barras sem ligação, grupos desconexos, vínculos redundantes
- [ ] K.7 Comparar a geometria analítica e os somatórios com o TQS (VAL-01 e VAL-02) nos CT-C, quando o E.9b tiver as listagens
- [ ] K.8 [validação] Aceite parcial do G05 (gerador e ações; vento fica para depois do G04). Exceção à regra de gate completo, a decidir pelo Eng. Rodrigo (G00-ACEITE seção 4)

## Fase F — Padrão de desenho de armação (preparação do G10A/G11A)
Especificação em `docs/desenho/PADRAO-DESENHO-ARMACAO.md` (05/11/2026). Sem código de desenho antes do ADR do motor vetorial 2D; esta fase prepara dados e testes.
- [ ] F.1 [validação] O Eng. Rodrigo confere a especificação e responde DUVIDAS D-05 a D-08 (D-05, D-06 e D-07 respondidas em 08/11/2026; perdas no peso, `RD=`, escala do pilar pela referência Eberick)
- [x] F.2 Catálogo de categorias semânticas e estilos de texto (mm de papel) em arquivo de configuração do Estructo, com os valores da seção 3.2 e 4.1 como padrão e teste de carga
- [x] F.3 Formatador da chamada de barra e da tabela de ferros/resumo de aço (texto puro, sem desenho), com oráculo manual (massa linear NBR 7480) e casos do exemplo reescritos como dados sintéticos
- [ ] F.5 Arquivo único de conversão nível → cor ou pena impressa e camada do DXF, usado na geração da planta de fôrmas e na emissão de PDF e DXF (D-05 respondida em 08/11/2026): formato, valores padrão a partir dos níveis da seção 3.2, leitura com validação e teste; importação opcional do `LAYERST.DAT` para montar o arquivo do escritório
- [ ] F.4 Pedir ao Eng. Rodrigo os DXFs de exemplo no repositório privado `estructo-baselines` para os testes de importação de camadas (G04T)

## Fase G — Pedidos de 07/11/2026 que dependem de motor
Especificação em `docs/interface/PEDIDOS-07-11-2026.md`. Cada item entra no gate indicado (PLANEJAMENTO 16) e é quebrado em sub-itens quando o gate abrir; nenhum antes dos ADRs correspondentes.
- [x] G.1 (G01, feito no H.4b) Diferenças por edição alimentando a invalidação: forma alterada marca todas as pranchas como desatualizadas e obriga processamento global, verificação e detalhamento (PRC-03, PRC-04); teste de invalidação
- [ ] G.2 (G02/G14V) Vista 3D em janela própria no estilo Trimble Connect: transparência, cor, corte em qualquer direção, anotação com captura gravada na pasta Anotações (VIS-05, ANO-01)
- [ ] G.3 (G05A) Elevação e 3D atualizados em tempo real nas vistas lado a lado (MOD-05); edição gráfica de pilares, vigas e lajes com os comandos da D.2L
- [ ] G.4 (G05) Plano de cobertura distribuindo carga por área de influência em vigas e pilares de apoio (MOD-15) e catálogo de reservatórios lançando carga com origem (MOD-16); teste com oráculo manual
- [ ] G.5 (G03/G11A) Pranchas como no Revit: vista arrastada para a folha, carimbo com campos de projeto e de folha, numeração "folha n de N" e nomenclatura dos critérios; chamada de detalhe; quantitativos de fôrmas e concreto em tabelas paramétricas (DOC-01, DOC-06, DOC-09, VIS-04)
- [ ] G.6 (G11A) Emitir pranchas de armadura: modelo de prancha por tipo de elemento com notas e detalhes típicos, agrupamento escolhido, distribuição automática em A0–A4 pelos critérios da D.2O, catálogo de blocos de detalhes típicos e corte esquemático no espaço reservado (DOC-03 a DOC-05, DOC-07, DOC-08)
- [ ] G.7 (G11A) Revisões e lista de emissão: "Emissão inicial da prancha" com data, estado "Atualizar" depois de mudança, nova linha de revisão com descrição obrigatória ou gerada dos elementos alterados, marca de revisão na planta de fôrmas (DOC-02, DOC-10)
- [ ] G.8 (G11) Duplo clique no elemento da folha abre a edição; reconciliação que mantém os detalhes de armadura editados que o novo processamento não alterou (DOC-11, PRC-04, PLANEJAMENTO 11.3)
- [ ] G.9 (G10A/G11) Processar e detalhar um pavimento isolado com os esforços do processamento global (PRC-02)
- [ ] G.10 (G14V/G11A) Prancha de cortes e perspectivas a partir do 3D com estilo por tipo de elemento, arestas, linhas ocultas e transparência (DOC-12)
- [ ] G.11 (G11A) Relatório de compatibilização exportado das anotações escolhidas e relatórios por disciplina (ANO-03, ANO-04); anotações entram na auditoria final (ANO-02, PLANEJAMENTO 7.5)
- [ ] G.12 (G10) Memorial de cálculo gerado do modelo e editável, com dados, capturas e informações do projeto (MEM-01, PLANEJAMENTO 7.4)
- [ ] G.13 (15.2) Aba BIM com sobreposição e manipulação de plantas e IFC de várias disciplinas (BIM-01)
- [ ] G.14 (G13) Geotecnia (sondagens, muros de arrimo pelo MuroCalc, cortinas de estacas) e Protensão de vigas isoladas (VigaCalc/FNSvigas), depois do inventário E.1 (TIP-02, TIP-03)
- [x] G.15 (G01, feito no H.5) Compactar e restaurar modelo, depois do ADR de persistência (FER-01)
- [x] G.15a (pedido de 09/11/2026, FER-02) Seletor do conteúdo ao compactar: Backup, Envio para conferência e Completo; listagens e desenhos entram nas categorias quando o G08/G11 definir os arquivos
- [x] G.15b (pedido de 09/11/2026, FER-03) Ferramentas vira a etapa 11 da ribbon (Modelo, Editores, Modelos de desenho) e sai da barra superior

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
- [x] J.1c Corte rebatido na planta (PLA-10, pedido de 09/11/2026): o usuário indica o alinhamento (dois pontos com snap), a seção vertical dos elementos do pavimento (`corte_rebatido`, prismas retos) aparece rebatida sobre a planta, cheia, com o título do corte (letra) e as marcas nas pontas; fica gravada no projeto, por planta; tipos com profundidade, de todo o edifício e renderizado ficam para depois. Feitos (PLA-22 a PLA-25): corte junto das vigas (laje só 50 cm além das faces, com interrupção), corte do pavimento inteiro abaixo da planta, corte do edifício (linha e letra em todas as plantas) e a caixa de escopo com a profundidade da vista; apagar por enquanto só com Ctrl+Z
- [x] J.1h Corte da planta, edição (PLA-10, PLA-24, PLA-25): o corte (linha, letra, seção ou caixa) é escolhido pelo clique e fica na cor da seleção; Delete apaga (cortes do pavimento e do edifício numa ação só, Ctrl+Z desfaz); o corte escolhido mostra grips nas pontas (com os snaps) e no lado de trás da caixa de escopo (profundidade; passando para o outro lado a vista vira)
- [x] J.1p Corte do pavimento inteiro, vista além do plano (PLA-10, PLA-25, pedidos de 09/11/2026 20h02): vigas e pilares entre o plano e a profundidade em vista, contorno fino; pilares segmentados (trecho acima do nível e abaixo do fundo das vigas, com o símbolo de interrupção, D-39); a cota do nível de cada laje cortada (linha tracejada, triângulo e valor)
- [x] J.1q Corte da planta, demais recursos (PLA-10): renderizado e plano no 3D (botão direito no corte, Mostrar no 3D: região do corte com a seção hachurada, câmera de frente, hipótese D-40); a geração do corte do edifício inteiro entra com as folhas
- [x] J.1i Selecionar e caixa de seleção (PLA-36, 09/11/2026): botão Selecionar, Esc volta a ele; caixa janela (esquerda → direita, 100 % dentro) e cruzamento (direita → esquerda); edição conjunta de vários do mesmo tipo
- [x] J.1j Grip em todos os títulos (PLA-37): pilares, lajes e fundações como já nas vigas; linha de chamada com seta quando o título sai de perto do elemento
- [x] J.1o Renumerar pelo CG (PLA-45): pilares, lajes e fundações da esquerda para a direita e de cima para baixo; vigas horizontais de cima para baixo e da esquerda para a direita, depois verticais da esquerda para a direita e de baixo para cima; números sempre únicos; ação do modelo (desfazer)
- [x] J.1m Órbita do 3D com Z vertical (VIS-08): azimute em torno do Z pelo alvo, elevação limitada, sem rolagem
- [x] J.1n Encontros recortados na vista 3D (VIS-09: pilar > viga > laje, só na vista), aba do tipo ao selecionar (PLA-43), vistas ortogonais só pelo eixo de orientação (PLA-44)
- [x] J.1k Menu do botão direito sobre a seleção (PLA-38): Propriedades, Mover, Copiar, Apagar, Copiar propriedades, Aplicar propriedades (mesmo tipo); durante um comando o botão direito confirma; inclui o Ponto fixo do pilar (PLA-42): botão direito no vértice, o vértice vira o canto de inserção sem mover o pilar, com marca na planta; um por pilar
- [x] J.1l Agrupar botões (PLA-40): barra da vista 3D com Vistas em lista, Ortogonal/Perspectiva num botão, grupo de visibilidade; mesma revisão nas barras da planta e no ribbon
- [x] J.2 Lançar pilar e viga com cliques na planta (PLA-39, PLA-46, MOD-18 a MOD-20, MOD-22): comando Pilar ou Viga liga o lançamento na planta com as opções da barra (seção, ângulo, inserção; DFS, referência, captura); pilar a cada clique, com prévia no cursor; F2 cicla o ponto de inserção do pilar ou o alinhamento da viga, F4 gira o pilar 90°; viga por vértices, botão direito ou Enter conclui, mais de dois pontos fazem uma viga poligonal única, U desfaz o último vértice; captura magnética da viga no vértice do pilar ou no meio da face (hipóteses D-36)
- [x] J.2g Janela de inserção por elemento (MOD-17, posta na J.2 pelo Eng. Rodrigo em 09/11/2026): inserir pilar, viga e laje abre a janela de geometria e configurações básicas sem seção cadastrada antes, a seção usada entra sozinha na janela de Seções do projeto (sem duplicar), os últimos valores ficam lembrados por tipo, sapata e bloco com aviso "em construção" até as fundações; prévia fantasma no 3D; F2/F4 também na barra de opções. Texto original do J.2: J.2 Lançar pilares (PLA-34, PLA-35, PLA-39 e PLA-46 — captura magnética da viga no vértice do pilar ou no meio da face, pelo critério; — viga: clique inicial e final, botão direito ou Enter conclui, mais pontos fazem uma viga contínua poligonal única; Pilar ou Viga → seção no painel lateral → F2 alterna o ponto de inserção, na viga o alinhamento → cliques posicionam) (clique, seção, ângulo, ponto de inserção) e vigas (polilinha entre apoios, seção), com prévia fantasma no 3D. Inclui a janela de inserção por elemento (pedido de 09/11/2026, MOD-17, `docs/interface/PEDIDOS-09-11-2026.md`; posta na J.2 pelo Eng. Rodrigo em 09/11/2026): inserir pilar, viga e laje abre a janela de geometria e configurações básicas sem seção cadastrada antes, a seção usada entra sozinha na janela de Seções do projeto (sem duplicar), os últimos valores ficam lembrados por tipo, sapata e bloco com aviso "em construção" até as fundações. F2 cicla o vértice de inserção do pilar e a linha de inserção da viga (eixo, face superior, face inferior) e F4 gira o pilar 90° anti-horário, na barra de opções e com a prévia na planta (MOD-18 a MOD-20); U desfaz o último clique do comando ativo, como o vértice final da viga, sem sair do comando (MOD-22)
- [x] J.2c Apoios de viga definidos pelo usuário (resposta à D-30 de 09/11/2026): em cada encontro de vigas (T, canto em L sem pilar, cruzamento de vigas retas) o usuário diz qual viga apoia em qual; a planta mostra o símbolo (barra ao longo da que recebe) e o modelo analítico usa a escolha; a dedução pela geometria fica só como proposta inicial
- [x] J.2d Mover elemento (PLA-16, pedido de 09/11/2026): seleciona o elemento e tecla F4 ou M+Enter, ponto base e destino com snaps, ortogonal e sistema local, distância digitada; ação do modelo (desfazer). F4 por contexto: na inserção de pilar gira 90° (MOD-19). Copiar e colar (PLA-41): Ctrl+Shift+C com ponto base digitado (x;y) ou clicado, Ctrl+V com prévia no mouse ou na coordenada digitada
- [x] J.2e Lançar laje pelo vazio (PLA-27, pedido de 09/11/2026): clique no X do vazio e confirmação (botão direito ou Enter); o título com a altura segue o cursor e o terceiro clique fixa a posição, só dentro do contorno (nunca sobre shaft ou vazio); o título define a laje: apagar o título apaga a laje
- [x] J.2f Fechamento de bordo (PLA-27): linha que fecha o contorno de laje onde não há viga (borda livre); entra no arranjo dos vazios como a viga; sem contorno fechado não há laje
- [x] J.3 Lançar lajes: contorno detectado pelas vigas (J.2e) ou desenhado por cliques (fora de vazio; Enter fecha), aberturas desenhadas e hospedadas na laje (Lajes › Criar › Abertura), tipo, h e rebaixo no painel Propriedades; laje desenhada que entra noutra é recusada
- [x] J.3a Edição por grips de vértice e conexão automática da viga (pedidos de 09/11/2026 22h18 e 22h19): pilar ou viga escolhido mostra grips nos vértices; arrastar o vértice do pilar o torna poligonal (D-42), o da viga move a extremidade; a ponta final da viga lançada perto de uma viga perpendicular vai para o eixo dela (D-43)
- [x] J.3c Laje sem contorno fechado (pedido de 09/11/2026 22h21): apagar uma viga do contorno deixa só o título da laje, em vermelho; a geometria some na planta e no 3D até outra viga ou um fechamento de bordo fechar o contorno (D-44)
- [x] J.3d Teclas auxiliares e leitura junto ao ponteiro (pedidos de 09/11/2026 22h27 e 22h32): durante um comando, M pede dois cliques e usa o ponto médio; A ou F pedem um ponto de referência de onde contam a distância e o @dx;dy digitados; linha tracejada do ponto de referência (ou base) ao cursor com DIST, DX, DY e ANG junto ao ponteiro
- [x] J.3e Espelhar e Linha (pedidos de 09/11/2026 22h34 a 22h37): Espelhar a seleção pelo eixo de dois pontos (ortogonal e snaps valem), com prévia do espelho e a pergunta se apaga os originais; Linha (atalho L, Laje passa a LA) desenha linhas de construção que dão snap e somem no zoom ou no fim do próximo comando
- [x] J.3f Converter elementos (pedido de 09/11/2026 22h45): janela com Copiar (matriz em X e Y com número de cópias; distância 0 = sem cópia), Mover, Matriz polar, Girar e Reflexão sobre a seleção da planta (D-45); Z para outros pavimentos, alinhamento e adaptação depois
- [x] J.3g Aba Desenho, formas (pedidos de 09/11/2026 22h38 e 22h42; aba nova e limite de 8 abas por decisão do Eng. Rodrigo): Linha (vinda do grupo Eixos), Polilinha, Retângulo, Polígono regular (número de lados perguntado), Círculo, Arco por três pontos e Elipse, temporários como a Linha (dão snap nas pontas, no centro e nos quadrantes; somem no zoom ou no fim do próximo comando)
- [x] J.3h Anotações gravadas na aba Desenho (pedidos de 09/11/2026 22h39 a 22h52): Texto; símbolo de nível (planta e vista); símbolo de inclinação (seta por dois pontos, texto editável em cima e "i = x%" embaixo); caixa de nota com cor de fundo translúcida configurável
- [x] J.3i Malha de eixos (pedido de 09/11/2026 22h42): eixos como elementos do pavimento, criados em malha (espaçamentos em X e Y), com os comandos Eixos, Inserir eixo e Editar eixos
- [x] J.3b Furo em viga (PLA-09, pedido de 09/11/2026): elemento hospedado na viga, janela "Dados de furos em vigas" (largura ou diâmetro, identificação, referência topo/eixo/base, rebaixo e altura, retangular ou circular, linha de chamada) e símbolo na planta com o título "Furo 20×20 H25"
- [x] J.4 Editar pelos comandos da D.2L: mover, copiar, girar, espelhar, esticar, apagar, propriedades no inspector
- [x] J.5 Planta, elevação e 3D lado a lado em tempo real (G.3, MOD-05)
- [x] J.6 Consistência do lançamento: pilar sem apoio, viga sem apoio, laje aberta, nós quase coincidentes, como marcadores clicáveis na planta e no 3D (5.1, MOD-04)
- [x] J.7 [validação] Aceite do G05A: cenário da 5.3 (20 pilares, 30 vigas, lajes com furo e rebaixo, 10 pavimentos, edição no tipo e numa ocorrência, desfazer tudo) sem divergência entre planta, 3D, árvore, inspector e tabelas e dentro das latências. VALIDADO por Eng. Rodrigo em 10/11/2026 (rodada 6 no Predator), com as pendências J.8 a J.10
- [x] J.8 Pendência do G05A: "desfazer tudo" volta também a replicação (hoje o Ctrl+Z do modelo para na replicação, que fica na pilha das configurações; MOD-21)
- [x] J.9 Pendência do G05A: interface para editar um elemento só numa ocorrência do tipo (exceção), hoje só pelo comando de domínio
- [x] J.10 Pendência do G05A: tabelas de elementos (pilares, vigas, lajes) ligadas ao modelo, conferidas contra planta, 3D, árvore e inspector no ensaio do aceite
- [x] J.11 Pedidos de tela de 11/11/2026 (00h00 a 00h24): pilar que nasce branco opaco e centro do pilar em ponto cheio; título do furo em viga embaixo, em três linhas, 2 mm, sem chamada; leitura de distância do tamanho do painel e sem quadro; dois cliques no vazio da planta trocam as janelas (planta e 3D, padrão; + elevação; só a planta); controles da vista 3D na barra flutuante em botões de grupo com lista; Ctrl+P visualização de plotagem com tabela de penas (D-62); barra de comando com nome e dica de cada comando; Mover com a seleção presa ao mouse e F + Enter para dois pontos; U desfaz o último ponto; Enter ou botão direito concluem viga, bordo, abertura, Linha e Polilinha; todo comando concluído volta ao Selecionar; ícones pequenos de captura, ortogonal e grade; lista suspensa na linha de comando com o acelerador primeiro
- [x] J.12 Cotas (pedidos de 11/11/2026 00h28 a 00h32): botão Cota linear com lista suspensa (alinhada, contínua, angular, comprimento de arco, raio, diâmetro); cota paramétrica amarrada aos vértices de pilar e viga, que acompanha mudança de seção e movimento; janela Estilo de cota (símbolo, tamanhos, fonte, cores, unidade e precisão, com amostra); texto e símbolos em mm de papel na escala da vista (D-63)
- [x] J.13 Escalar objeto (pedido de 11/11/2026 00h33): só textos, desenhos, cotas e elementos gráficos; elementos estruturais ficam de fora
- [x] J.14 Esquema de plotagem (pedido de 11/11/2026 00h57, respostas de 01h06). Cada parte de cada objeto tem nível (cor de 1 a 255), hachura (cor e transparência), estilo de linha e espessura, em três estados:
  - modelador;
  - verificação (Ctrl+Shift+V);
  - fôrmas (Ctrl+P, sem edição).

  O arquivo .LAYER converte tela → impresso. Há um padrão do programa, e cada edifício guarda o seu arquivo no modelo, que sobrepõe o padrão e pode ser exportado e importado. Uma janela de configuração edita os três estados. Um segundo arquivo configura o DWG (nome da layer, cor, propriedades); no início ele segue as layers da fôrma. Substitui a tabela de penas da D-62.
  - [x] J.14a Formato .LAYER, padrão do programa, sobreposição por edifício no modelo, exportar e importar (D-64)
  - [x] J.14b Estados na vista: modelador pelo esquema, verificação (Ctrl+Shift+V, com nós, eixos e apoios) e fôrmas (Ctrl+P) pela conversão nível → pena impressa
  - [x] J.14c Janela de configuração do esquema (três estados, conversão, exportar e importar)
  - [x] J.14d Arquivo de configuração do DWG (nome da layer, cor, propriedades), iniciado pelas layers da fôrma
- [x] J.15 Ajustes da planta (pedidos de 11/11/2026 01h45 a 01h56):
  - [x] J.15a Eixo da viga sempre no centroide da seção (não na linha de inserção pela face)
  - [x] J.15b Símbolos de apoio menores, como no TQS: só círculo na ponta livre; triângulo inscrito no círculo na ponta
    apoiada em pilar; cruz no cruzamento viga–viga definido; asterisco quando não está definido qual viga apoia em qual
  - [x] J.15c Título e dimensão do pilar mais perto do vértice inferior direito da poligonal
  - [x] J.15d Prioridade da captura do clique: pilar > viga > fundação > laje > cotas > outros
  - [x] J.15d2 Eixo da viga em traço longo-traço e título/dimensão da viga junto da face (pedidos de 02h39 e 02h40)
  - [x] J.15e Viga ligada a pilar ou a viga: a geometria se ajusta até o apoio, sem vazio (também viga inclinada)
  - [x] J.15f Coordenada x;y + Enter relativa ao ponto de referência no Mover e na criação de qualquer elemento (viga,
    pilar, linha, polilinha, texto...)
  - J.15g Cota: grips de posição; cadeado fechado (paramétrica, a linha de cota presa a um vértice) ou aberto
    (comum) ao lado do texto, por cota, a cadeia com a mesma propriedade; a posição final pode alinhar pela linha da
    cota vizinha ou por qualquer linha ou objeto; ao passar o mouse sobre uma linha qualquer, um snap "sobre a linha"
    corre por ela e o clique define o alinhamento final da cota (pedido de 01h58)
    - [x] J.15g1 Cadeado ao lado do texto (fechado = paramétrica, aberto = comum; o clique alterna: solta as âncoras
      ou amarra os pontos que estão em vértices); só no modelador e na verificação
    - [x] J.15g2 Grips da cota escolhida (pontos medidos e posição da linha); na paramétrica, o ponto medido só cai num
      vértice
    - [x] J.15g3 Alinhamento da posição final: snap "sobre a linha" que corre por qualquer linha, cota vizinha ou
      objeto; o clique define a linha da cota
    - [x] J.15g4 Cota pequena: quando o texto não cabe entre as linhas de chamada, ele vai para fora, ao lado de uma
      ponta, com a linha de cota prolongada até ele (pedido de 11/11/2026 00h07, imagem com a cota "5")
  - [x] J.15h Inverter o sentido da viga gira 180° o título e a dimensão (texto lido do outro lado), pedido de 02h01
  - [x] J.15i Dividir viga: corta a viga em duas no ponto clicado; o apoio entre as duas fica indefinido (asterisco) até
    o usuário definir qual apoia em qual, pedido de 02h03; a parte nova recebe o próximo título de viga disponível
    (02h03)
  - [x] J.15j Unir vigas: une as vigas em uma só e elimina a de maior numeração (pedido de 02h04)
  - [x] J.15k Ajustar face: move a face da viga para o alinhamento da face do elemento clicado; a face escolhida é a mais
    próxima do clique dentro do elemento (pedido de 02h07)
  - [x] J.15l Pré-seleção: passar o mouse sobre um elemento estrutural o destaca (viga preenchida em claro; no pilar, um
    retângulo claro menor dentro dele); afastando o mouse, o destaque some (pedidos de 02h08 a 02h09). Correção de 02h13:
    elementos de desenho (linhas, textos, cotas) não têm pré-seleção; só clique ou caixa de seleção
    Referência TQS V22 ("Brilho de seleção", imagem de 02h22): comando de edição por acelerador (ex.: F4 Mover) com
    elemento sob o cursor aceita esse elemento na hora e processa; sem elemento achado, ou em qualquer outra seleção,
    os selecionáveis brilham quando o cursor passa perto. Só pilares, vigas e lajes recebem brilho (os demais se
    selecionam normalmente). Em vigas e pilares, a parte que brilha indica a alteração possível (ponta, face, trecho)
    O brilho usa a mesma escolha do clique (`elemento_em`, J.15d): o que brilha é exatamente o que o clique seleciona
    (Rodrigo, 02h55). Sobe na fila: vem logo depois do J.15d
    Feito: brilho no Selecionar para pilar, viga e laje. Ficam para depois: J.15l2 acelerador com elemento sob o
    cursor aceita na hora (F4 Mover etc.) [x] feito em 11/11; J.15l3 brilho da parte (ponta, face, trecho) nos comandos de viga e pilar
    que escolhem elemento (Viga × viga, Ajustar face, Dividir), junto com esses comandos [x] feito em 11/11
  - [x] J.15m Grips do texto: inferior esquerdo = ponto de inserção (arrastar move o texto, sem F4 ou M); inferior direito
    = rotação; superior direito = escala livre na tela; um valor digitado ao puxar a escala vira multiplicador (2x, 4x)
    (pedido de 02h13). Conferido no EAG V22 em 11/11 02h44: os três grips do texto ficam nesses cantos; o inferior
    direito gira o texto em volta da inserção com o ângulo na tela; o superior direito mostra a caixa do texto
    esticando até o cursor
  - [x] J.15n Grips da linha: os das extremidades movem cada ponta; o grip central move a linha inteira, só clicando e
    arrastando (pedido de 02h14). Conferido no EAG V22 em 11/11 02h43: selecionada, a linha mostra 3 grips
    (pontas e meio); no EAG o grip funciona por clique e clique (meio: "ponto final ou F, F2..F7", a linha inteira
    acompanha; ponta: "Aponte a nova posição", com elástico e cotas dinâmicas DIST/DX/DY/ANG e arco do ângulo).
    No Estructo: arrastar como Rodrigo pediu, e o clique-clique também funciona; as cotas dinâmicas entram junto
  - [x] J.15o Comando Viga × viga (grupo Ligações): clicar perto da extremidade da viga 1 (a pré-seleção mostra a ponta
    escolhida) + Enter, depois a da viga 2 + Enter; as duas mantêm o alinhamento e as pontas escolhidas se estendem ou
    se cortam até o cruzamento dos eixos, com nó coincidente (canto em L, como o fillet de raio zero) (pedido de 02h20)
    Referência TQS V22 (Modelador, capítulo Vigas, comando "Viga x viga", docs.tqs.com.br id=3778): só as
    coordenadas dos nós das pontas mudam (a excentricidade fica); a outra viga pode ser ponta ou trecho intermediário;
    a ponta só é ajustada se estiver até uma distância máxima da interseção (50 cm no TQS, critério de desenho de
    fôrmas): entra como critério do edifício com o mesmo padrão
  - [x] J.15p Título da laje sobre abertura, shaft ou furo é erro (pedido de 11/11/2026 01h09): o título é o ponto de
    inserção que faz a laje existir; na posição sobre o vazio o h= da prévia fica vermelho e a laje não fecha; título já
    lançado ali (abertura desenhada por cima, título movido) fica vermelho, regra C-08
  - [x] J.16 Pedidos de 11/11/2026 18h25–18h45 (D-73): mover eixo leva os eixos criados juntos; mover cota de cadeia
    travada leva a linha da cadeia; Medir por D + Enter e Shift+F9; Ir para o Corte no botão direito do corte; caixa
    de seleção nos desenhos; brilho do título em retângulo pontilhado; grips de mover e girar no texto do furo; escala
    do título com a metade da altura dele; caixa flutuante do texto (dois cliques); coordenada digitada leva o
    elemento solto; botão Vista 3D em janela separada; viga entre dois pilares (Shift + Enter); propriedades
    flutuantes no centro; seção repetida no próximo lançamento e botões Dados do pilar, da viga e da laje
  - [x] J.17 Respostas de 11/11/2026 19h00–19h38: borda do pilar por cima da hachura; traços a 45° no pilar que nasce;
    viga mais larga que o pilar mantém a face da ponta no ponto definido; sem prioridade de clique (D-65); cota perdida
    volta a ter âncora no vértice novo (D-63); títulos dos Predefinidos, Gravar padrão no programa e Redefinir padrão
    do aplicativo (D-72); arrastar o selecionado com o botão esquerdo (Mover); grip brilha sob o mouse, anda com o
    ortogonal, distância digitada na direção do mouse e F para a referência
  - [x] J.18 Pedidos de 11/11/2026 19h14–19h49: Copiar planta (janela com os grupos, para a planta imediatamente
    acima, mesmas coordenadas); filtro de seleção vale na caixa, no clique e no brilho; brilho ciano só no pilar; brilho
    em aberturas, shafts e furos de viga; anotação livre no modo fôrmas (só a modelagem é restrita); barra flutuante do
    3D só com ferramentas da vista; hachura de desenho (retângulo ou polígono, padrão, cor e transparência, só nas
    fôrmas); botões de filtro rápido (só pilares, vigas, lajes, fundações)
  - [x] J.18b Fontes de CAD (pedido de 11/11/2026 20h19): Romans, Simplex, Romans_IV25, Technic e TechnicBold nos
    textos, nas cotas e nos estilos de anotação (D-75)
  - [x] J.19 Snaps no padrão AutoCAD (pedido de 11/11/2026 19h22): Extremidade, Meio, Centro, Centro geométrico, Nó,
    Quadrante, Interseção, Extensão, Inserção, Perpendicular, Tangente, Mais próximo, Interseção aparente, Paralelo,
    com a caixa de configuração
  - [x] J.19b Pedidos de 11/11/2026 20h52: Copiar planta sem pilares (o pilar continua pelo nasce/morre); botão de
    acesso rápido "Só cargas" no grupo Elementos
  - [x] J.19c Transformação global (pedido de 11/11/2026 20h52, decisão das 20h58): coordenada interna e origem
    compartilhada (X, Y e rotação no Projeto); janela com X/Y/rotação, Zerar e "Ponto conhecido…" (clique na planta e
    coordenadas na arquitetura); barra de estado na coordenada interna ou na compartilhada (#x;y também). Nível pelo
    absoluto do editor do edifício. A importação/exportação IFC e DXF (N.6, G.13) usará `coordenadas.Referencial` (D-79)
  - [x] J.19d Mover/girar o modelo inteiro (todos os pavimentos, pilares, eixos e anotações) por comando de domínio
    com desfazer, para trazer um modelo lançado fora do lugar até a referência (complemento do J.19c)
  - [x] J.18d Fontes padrão (pedidos de 11/11/2026 21h22 e 21h31): OpenGost Type A nos textos (vai com o programa,
    SIL OFL), Romans nas cotas, SHX de desenho técnico na lista; GOST 2.304 só pela pasta do usuário (D-80)
  - [x] J.20 Detalhes típicos (pedido de 11/11/2026 20h22): botão no modo plotagem para inserir detalhes típicos de
    uma biblioteca em categorias próprias; detalhes criados com as ferramentas do Estructo (cotas, textos e títulos
    acompanham a escala) e cadastro pela importação de DXF
  - [x] J.20d Importar uma pasta inteira de DXFs (categoria por subpasta, repetidos de fora), áreas cheias (SOLID)
    e símbolos Ø, ° e ± nos textos, para a biblioteca de detalhes do escritório (pedido de 12/11/2026, D-93).

## Fase K — G05: modelo analítico, pórtico espacial e grelhas (sem esforços)
Nenhuma tela mostra esforço, deslocamento ou reação antes do ADR do solver (G04) e da comparação com o TQS.
- [x] K.1 [validação] (feito no H.4c) Especificação do modelo analítico (contrato AnalysisSnapshot, PLANEJAMENTO 6.2): nós, barras, seções analíticas, eixos locais e sinais, offsets e trechos rígidos, vínculos, diafragma, origem de cada barra no elemento físico; parâmetros do mapa de calibração (E.6) que o gerador precisa
- [x] K.2 Gerador do pórtico espacial (Modelo IV): pilares e vigas em barras, nós nas interseções, trechos rígidos, flexibilização viga–pilar, MULAXI e divisor de torção como critérios, apoios na fundação; teste de conectividade com oráculo manual num pórtico pequeno
- [x] K.2b Seção T das vigas no pórtico (P11, mesa colaborante pelo item 14.6.2.2, barra no centroide da seção T) e diafragma pelas vigas (P16, Q3 (b)); hipóteses em DUVIDAS D-53
- [x] K.2c Pilar poligonal no pórtico e na grelha (contorno do lance, propriedades nos eixos locais, J aproximado) e canto em L de vigas desenhado face a face, sem pilar (elo rígido); hipóteses em DUVIDAS D-54
- [x] K.3 Gerador da grelha do pavimento: barras de laje com o espaçamento do critério (D-18), vigas como barras da grelha, apoio nos pilares pela hipótese do critério, largura tributária; teste com oráculo manual numa laje retangular
- [x] K.3b Plastificação das barras de laje sobre as vigas na grelha (G12), trecho do eixo à face, D-55
- [x] K.3c Grelha: barra de laje sem laje ao lado (testa de viga no canto em L) sai, mola em Z do apoio da laje no pilar (G11) no contrato, aviso de laje rebaixada, D-56
- [x] K.4a Cargas no domínio: `CargaAplicada` por área na laje e linear na viga (permanente ou variável, com a origem da biblioteca NBR 6120), gravação, exceção por ocorrência, validação; peso próprio (γ do critério) e somatório por caso e por ocorrência de planta (TOLERANCIAS item 3), D-57
- [x] K.4b Peso próprio contado uma vez só onde laje, viga e pilar se sobrepõem (decisão de 10/11/2026, D-57) e peso dos lances de pilar no somatório por pavimento, D-58
- [x] K.4b2 Cargas nos geradores: peso próprio e cargas lançadas nas barras do pórtico e da grelha, conversão para a grelha preservando resultante e momento, balanço contra o somatório do K.4a/K.4b
- [x] K.4c Cargas na tela: lançamento na laje e na viga (barra de opções e biblioteca), somatórios por caso e por pavimento, marcados "não comparado com o TQS" até o K.7
- [x] K.4d Carga linear na laje (parede sobre laje; CAR-02, MOD-14): polilinha em planta com natureza e valor em kN/m,
  validação (dentro da laje ou na borda, fora dos furos), gravação, exceção por ocorrência, transformações; somatório
  (valor × comprimento) e entrega à grelha perto da linha preservando resultante e momentos, a parede sobre a viga indo
  à viga; tabela de paredes na janela de cargas da laje; D-111 (12/11/2026; a importação do DIP na laje pelo LDF fica
  com a frente de Análise, K.7)
- [x] K.2d Pendências do gerador do pórtico, parte 1: canto em L oblíquo desenhado até a face (tolerância b/(2·sen α)) e diafragma por restrição mestre–escravo (Q3 (a), alternativa declarada, critério), D-61
- [x] K.2e1 Pilar circular (pedido de 11/11/2026 22h07, "continue no K.2e"): diâmetro = b do lance; contorno em
  planta por polígono de 48 lados com a área do círculo (D-81); seção analítica exata (A, I = π·d⁴/64, J = π·d⁴/32);
  título "Ø40"; painel com a Forma Circular saindo do poligonal
- [x] K.2e2 Corpos separados pelas juntas: decisão do Eng. Rodrigo (11/11/2026 22h12) "um edifício por corpo"; cada
  edifício gera o seu pórtico e as suas grelhas; corpos e juntas dentro do edifício só avisam; a tabela sai dos Dados
  do edifício (fica nos arquivos que já a usavam) (D-82)
- [x] K.2e3 Pilar Em L e Em U pelas abas (decisão do Eng. Rodrigo, 11/11/2026 22h25, "abas independentes"): cada aba
  com comprimento e espessura, canto do L; contorno, seção (pelo polígono, J pela soma dos retângulos), título L60/40 e
  U80/50, painel (D-83)
- [x] K.2e5a Pilar poligonal com lado inclinado: J por integração numérica (Prandtl, elementos finitos na seção), fonte "integracao_numerica" (D-180)
- [ ] K.2e5b Pilar Perfil pelo catálogo de perfis (falta o catálogo: fonte, nomes e dimensões; D-180)
- [x] J.21 Medir no 3D com captura (pedido de 11/11/2026 22h28): snaps de vértice, face e perpendicular, priorizando
  medidas ortogonais; clique em vértice → outro vértice, perpendicular a uma face ou ponto qualquer; clique em face →
  perpendicular à outra face nas três direções ortogonais ou ponto qualquer
- [x] J.22 Desfazer por pavimento (pedido de 11/11/2026 22h31): nas abas de modelagem, Desfazer só desfaz as ações feitas
  no pavimento ativo; ao voltar a outro pavimento, Desfazer retoma a pilha daquele pavimento
- [x] J.23 Salvamento automático incremental (pedido de 11/11/2026 22h32): salvar sozinho a cada intervalo definido nas
  configurações gerais do programa; ao sair do modelador com alterações, caixa pedindo para salvar ou cancelar (22h33)
- [x] J.24 Mais funções na barra flutuante do 3D (pedido de 11/11/2026 22h35): as mais usadas (enquadrar, isolar, ocultar,
  mostrar tudo, transparência, vistas superior e isométrica, estilo de visualização); a barra se expande ao passar o
  mouse e recolhe sozinha ao afastá-lo (22h36)
- [x] J.25 Botões com opções extras (seta, como Cota linear no ribbon) expandem ao passar o mouse e recolhem ao afastá-lo
  (pedido de 11/11/2026 22h37)
- [x] J.26 Padrão de títulos com o primeiro número (pedido de 11/11/2026 22h42): V1, V101, V201…, P101, PC526; a
  renumeração e o próximo título seguem a sequência a partir do primeiro número definido; com elementos selecionados,
  Renumerar mexe só neles, senão no pavimento ou no modelo (22h46)
- [x] K.2e4 Mecanismo por rótulas (seção 10, com o solver, G04): o solver recusa e diz onde, com os GL sem rigidez (diagonal nula ou modos nulos da matriz escalada) traduzidos para nó, GL e elemento de origem (`MecanismoLocalizado`)
- [x] K.3d1 Malha da laje sobre a face do pilar dentro da laje (o cruzamento usa o nó do apoio G11; achado do K.6) e
  testes do toco G12 em viga inclinada e no nó da mola G7 (D-91)
- [x] K.3d2 Laje sobre pilar sem viga com o G11 desligado: nó no centroide, barras rígidas (G14) ou plastificação (G13) dentro do pilar (D-94)
- [x] K.3d4 Folga entre a ponta da laje e a face da viga como critério (`grelha_folga_laje_viga`, padrão 2 cm), na grelha e na vizinha da mesa T do pórtico
- [x] K.3d3a Estrutura do catálogo de fôrmas de laje nervurada e treliçada e seção T da nervura, sem fôrmas de fabricante até o Eng. Rodrigo mandar a lista (D-95)
- [x] K.3d3b Leitura dos catálogos de lajes do TQS da instalação do usuário (FABNER.DAT e ENCHTRE.DAT), com conferência da inércia (D-96)
- [x] K.3d5 Revisar G13 com G14 (os dois ligados no padrão do TQS; divisor próprio do G13), conferindo num .GRE de laje lisa com pilar no meio (D-97).
  Feito em 30/11/2026 pela R4 da ponte (D-1070): pilar sem viga no meio da laje lisa maciça vai ao nó no centroide com
  barras rígidas (G14) e ponta plastificada de 0,01 m com I/40 (G13) na face, como o .GRE do Piso 1 do
  EST-TESTE-VALIDACAO; momento dos P7–P9 no lance 1 de 4–6× para a ordem do TQS
  - [x] K.3d5b Malha que para na face do pilar sem viga como o TQS (sem a linha extra pelo centroide nem a linha que
    corre sobre a face). Feito em 30/11/2026 (D-1071): negativos dos P7–P9 a até 3 % do .GRE em todas as linhas
  - [x] K.3d5b2 [validação] Revalidar as faixas L.7c1 (no TQS a faixa vizinha do pilar é a mais armada), a punção
    L.7c2 (ϕ 16 nos P7–P9) e M1–M3 do CalcPunc na grelha nova, e o arranjo dos textos das faixas estreitas (D-1071).
    Aprovado pelo Eng. Rodrigo em 30/11/2026: aceitar o comportamento do TQS e até três cruzamentos dos textos
  - [ ] K.3d5d Refino final (depois de todas as validações): homogeneizar as faixas de negativo junto dos pilares sem
    viga e reorganizar os textos das faixas estreitas, sem sobreposição (decisão do Eng. Rodrigo, 30/11/2026)
  - [x] K.3d5c O mesmo na nervurada com capitel (Piso 2 da R4). Feito em 30/11/2026 (D-1072): nó no centroide do pilar
    dentro do capitel e peso próprio pelo volume de cada barra (vazios tirados das barras em volta); momentos dos P7–P9
    no pórtico de 8–11 para 0,2–3 kN·m (TQS 0,1–4)
  - [x] K.3d5c2 [validação] L.10n4 na grelha nova (m− do capitel 155,7 kN·m/m não cabe com barras de laje) (D-1072).
    Aprovado pelo Eng. Rodrigo em 30/11/2026: aceitar o comportamento do TQS
  - [x] K.3d5e Linha do pilar dentro do capitel só na parte maciça da nervurada, como o .GRE (D-1073). Feito em
    30/11/2026: o P3 e o P13 deixam de receber barra de laje no Piso 2 (lance 2 topo do P3 de 5,3 para 0,2 kN·m, TQS 1,0)
  - [x] K.3d5f Viga de borda T ao lado da nervurada (mesa = capa): feita pela frente de estabilidade no #868 (D-1056);
    conferida junto com a K.3d5c e a K.3d5e em 30/11/2026 (L.10n4, L.10n5 e os testes da grelha passam)
  - [x] K.3d5g Linha sobre a face do pilar de borda apoia nele, como o .GRE do Piso 1 (D-1074). Feito em 30/11/2026:
    lance 1 do P3 e do P13 de 0,65 para 1,1 do |M| do TQS (topo 9,6 e 9,5 contra 8,6 e 8,5)
  - [x] K.3d5h FZ dos pilares internos do Piso 2 da R4 6 a 10 % abaixo do TQS (D-1072). Feito em 30/11/2026 (D-1076):
    a causa é a carga, não a rigidez. O TQS reparte as cargas de área pela largura das seções, que em volta do capitel
    se sobrepõem (erro conhecido do TQS, Eng. Rodrigo). Critério de validação `grelha_carga_capitel_tqs` (0 no projeto):
    G do P7/P8/P9 72,5/66,6/69,2 kN contra 75,4/63,8/70,9 do TQS (antes 64,3/59,4/61,2)
  - [x] K.3d5i Pilares de canto e de borda do Piso 2 da R4 com FZ acima do TQS (G: P1 7,2 contra 6,0; P2 21,0 contra
    17,3). Feito em 30/11/2026 (D-1077): a mola G11 do pilar de borda na nervurada usava a faixa maciça entre a face da
    viga e o primeiro cruzamento (b = 0,60, 6 a 8 vezes mais rígida); o TQS usa a alma da nervura (b = 0,095). G do
    P2/P7/P9 20,0/76,5/73,4 kN (TQS 17,3/75,4/70,9; antes 21,0/72,5/69,2, critério do capitel ligado)
  - [x] K.3d5j O TQS parte em duas (b 0,0475 cada) as nervuras alinhadas com a borda do furo e do shaft (y = 2,0 e 2,6,
    x = 17,5, de ponta a ponta) e elas levam só 20 % da carga de G e 54 % do PP: 22 kN de G a menos no piso. Feito em
    30/11/2026 (D-1077, «Copiar o TQS por critério»): dentro do critério de validação `grelha_carga_capitel_tqs`, só
    G e Q. G (TQS / agora): P2 17,3/17,8; P3 14,3/14,8; P4 16,2/17,6; P7 75,4/73,2; P9 70,9/68,1; P10 19,9/20,0
  - [x] K.3d5k V3 sobre o pilar-parede P6 com cortante no apoio de 6–7 kN contra 43–44 kN do TQS (R4e). Feito em
    30/11/2026 (D-1078): trecho rígido da viga dentro do pilar até a face menos 0,3·h (NBR 6118, 14.6.2.1), como as
    barras de seção 1 do .GRE (4,15–5,85 m); critério `grelha_trecho_rigido_vigas` (0 no padrão até a K.3d5k2).
    G no apoio da V3 (G7 do P6) 9,7 → 15,1 kN (TQS 18,5); molas G11 da parede 12,7 → 9,2 kN (TQS 4,6)
    - [x] K.3d5k2a a punção desconta o cortante da viga que chega pelo elo rígido do apoio (30/11/2026)
    - [x] K.3d5k2 ligar `grelha_trecho_rigido_vigas` por padrão. Feito em 30/11/2026 (D-1078): o diagrama da viga fica
      sem estações dentro do trecho rígido (o TQS mede o vão entre as pontas, DEPEV); a comparação com o TQS lê o vão e
      a reação entre as pontas (antes, Vk no eixo do pilar interpolado no buraco: 6–12 kN × 36–44). V3 do Piso 2:
      negativo no P6 2 ø12,5 (TQS SRAS 2 ø12,5), positivo 2 ø10 (TQS 2 ø10)
  - [x] K.3d5l linha de borda da nervurada sobre a face do P6 (x = 0,10): apoios G11 a mais nos cantos da parede
    (y = 4,0 e 6,0; o TQS põe a linha de borda em x = 0,111 e não tem esses apoios); sem eles o G7 do P6 vai a 17,8 kN
    (TQS 18,5). Junto com a faixa de borda única do TQS (`grelha_nervurada_faixa_borda`, #881, D-1058): a posição das
    nervuras para o detalhamento tem de sair das fôrmas, não da grelha. Resolvida pela K.3d5m2 (30/11/2026, sem código
    novo): com a faixa de borda a linha fica em x = 0,13 (TQS 0,111) e os apoios dos cantos somem. G do P6 (kN, TQS /
    Estructo, com os critérios da R4): G7 18,5 / 19,1; G11 em y = 4,4, 5,0 e 5,6: 1,38 / 1,29, 1,86 / 1,93, 1,39 / 1,36
  - [x] K.3d5m o detalhamento da nervurada põe as barras nos eixos das nervuras das fôrmas: as linhas da grelha entre
    a face e a nervura de fora (faixa de borda da D-1058) vão para a nervura de borda. Feito em 30/11/2026 (D-1079)
  - [x] K.3d5m2 ligar `grelha_nervurada_faixa_borda` por padrão: os 14 testes escritos para as linhas no intereixo
    ficam com o critério 0, sem mudar oráculo. Feito em 30/11/2026 (D-1079)
  - [x] K.3d5n Malha da grelha no capitel como o TQS (achado A1 do fechamento do CT-D4, `docs/validacao/casos/CT-D4-FECHAMENTO.md`): malha global de 0,30 recortada pelo capitel, em critério; medir de novo os achados A2 e A5 depois. Feito em 06/12/2026 no critério `grelha_capitel_malha_tqs` (padrão 0 até a
    rodada no TQS, D-1082)
- [x] K.3d6a Comprimento máximo das barras da grelha (critério `grelha_barra_maxima`, 1 m do CRITGRE): barra mais longa dividida em partes iguais, vigas e lajes (D-97)
- [ ] K.3d6b Demais regras de discretização do TQS (D-97): barra de laje mínima 30 cm (no .GRE não é corte de barra), 5 cm ao contorno, barra de laje em apoio elástico até 1,5 × espessura, fechamento de bordo livre articulado, precisão de nós 2 mm
  - [x] K.3d6b1 Origem da malha (G5), distância mínima de 5 cm ao contorno e à face paralela de viga e precisão de nós de 2 mm, como critérios (`grelha_origem_x`, `grelha_origem_y`, `grelha_distancia_contorno`, `grelha_precisao_nos`); conferido com a grelha do Tipo do Mod-Padrão no TQS (D-192)
  - [ ] K.3d6b2 Barra de laje mínima 30 cm, barra em apoio elástico até 1,5 × espessura e fechamento de bordo livre articulado (largura relativa 0,05)
- [x] K.3d7a Inércia T das vigas na grelha (critério `grelha_secao_t`, mesa do pórtico, torção da alma; CRITGRE, D-97)
- [ ] K.3d7b Engaste parcial de vigas 0,9 (G10, CRITGRE, D-97): falta saber em que ligação o TQS aplica o fator
- [x] K.3d8a Laje nervurada com fôrma, capa e vazios (`Laje.nervura`), peso próprio pelos vazios, importação do NERV e VNERV do LDF (D-99)
- [x] K.3d8b Grelha das nervuradas pelas nervuras: linhas no meio das nervuras a cada intereixo, seção T da nervura (escalada pela largura tributária, divisor de torção das nervuras 100) onde há vazio ao lado, retângulo no trecho maciço (D-99)
- [x] K.3d8c1 Capitéis da nervurada (`NervuraLaje.capiteis`, CAPITEL do LDF): barras com o meio no capitel com a flexão dividida por 1,6 e a torção por 6 (critérios, NERVURA.DAT; D-99)
- [ ] K.3d8c2 Nervuradas, o resto do NERVURA.DAT: trecho maciço discretizado em 4 nervuras (no .GRE do Mod-Padrão o capitel tem linhas a meio intereixo), treliçada (divisor 200) e fôrma unidirecional (D-97, D-99)
- [ ] K.3d Demais pendências da grelha (declaradas como aviso no snapshot): lajes nervuradas e treliçadas (geometria por catálogo de formas, como o TQS: decisão do Eng. Rodrigo em 12/11/2026), laje com rebaixo fora do plano, transferência grelha → pórtico (ANA-02, com as cargas do K.4; depende das reações da grelha, logo do solver G04)
- [x] K.5 Vista analítica no 3D: sólido desligado, barras, nós, vínculos, eixos locais e cargas, com o aviso "não comparado com o TQS" até o K.7; janela própria com a grelha de cada planta como no TQS e os controles sem resultado (pedidos de 11/11/2026 23h36 e 23h38; D-92)
- [x] K.5c Pórtico com a volumetria transparente por padrão (cinza escuro, 85 %) e nomes dos elementos nas barras, com controle por tipo (pedidos de 12/11/2026 00h07 e 00h08)
- [ ] K.5b Esforços na vista analítica (pedido de 11/11/2026 23h38, depois do solver G04): diagramas e escala de cores por direção (Fx, Fy, Fz, Mx, My, Mz), isocurvas, discretização, gradiente com mínimo e máximo, valores na barra, deformada
- [x] K.6 Checagem sem solver: nós soltos, barras sem ligação, grupos desconexos, vínculos redundantes; também
  referências quebradas, barra curta, nós sobrepostos, nó rotulado em todas as barras e diafragma contraditório (D-90)
- [x] K.7a Leitor do LDF do TQS (planta de fôrmas: nós, vigas, pilares, lajes, nervuras, capitéis e cargas) para montar o Mod-Padrão, edifício de validação pedido pelo Eng. Rodrigo em 12/11/2026 (D-98)
- [x] K.7b Montar o Mod-Padrão no Estructo a partir dos LDF (`tools/importar_ldf.py`; o .estr fica na pasta privada)
- [ ] K.7c Comparar a grelha e os somatórios do Mod-Padrão com as listagens FOR000nM do TQS. Achados do K.7b para conferir: K2-BARRA-CURTA nas vigas que terminam na face do pilar corrigido em 12/11/2026 (eixo sobre a face não conta como dentro do pilar); trecho rígido nulo em 24 ligações (pilares de 14 cm: 0,3·h passa da face, aviso legítimo); contagem de nós e barras da grelha do Tipo diferente da FOR0003M; somatórios: Cobertura e Caixa d'água perto de 1:1 em permanente e acidental, Fundação e Tipo com 2 a 3 vezes no TQS (pergunta aberta ao Eng. Rodrigo sobre o conteúdo dessas grelhas); diferenças esperadas no Tipo: escadas L8001/L8002, patamar L9 e viga VE1 (PAX), que ficaram fora (a parede DIP da L4 entra desde 12/11/2026 como carga linear do K.4d); a nervurada da Cobertura ainda sem malha (K.3d8)
- [ ] K.7 Comparar a geometria analítica e os somatórios com o TQS (VAL-01 e VAL-02) nos CT-C, quando o E.9b tiver as listagens
- [x] K.9a (D-112 respondida: como no TQS) Nível auxiliar da planta, como o PAX do TQS: níveis por pavimento (número e cota relativa), laje e viga apontam o nível; arquivo, validação, planta e 3D; pórtico com nó no pilar na cota do nível; grelha por nível; importação do LDF deixa de descartar o PAX. Mexe em elementos.py, arquivo.py, portico.py, grelha.py e importar_ldf.py: depois do K.3d8 (dividido em K.9a1 a K.9a3; fecha com eles)
  - [x] K.9a1 Domínio: `NivelAuxiliar` (número, desnível positivo para baixo) em `Pavimento.niveis_auxiliares`, `nivel_auxiliar` na laje e na viga (também por ocorrência), arquivo, validação, sólidos 3D na cota do nível, propriedade "Nível" no painel e coluna na aba Pavimentos dos Dados do edifício
  - [x] K.9a2 Pórtico com nó no pilar na cota do nível e grelha por nível auxiliar (sem mudar os elementos do nível 0)
  - [x] K.9a3 Importação do PAX do LDF (desnível do nível pelas cotas dos lances que chegam ao patamar, ou informado) e marca do nível na planta
- [x] K.9b (D-113 e D-114 respondidas; depois do K.9a) Escada (lance) como elemento próprio: planta, cota inicial e final, degraus, espessura e cargas; 3D; somatório com peso próprio do lance inclinado e dos degraus (oráculo à mão); carga nos apoios, com aviso (D-114); na grelha como barras inclinadas depois do "fora do plano" do K.3d; detalhamento no G10A (dividido em K.9b1 a K.9b3; fecha com eles)
  - [x] K.9b1 Domínio: `Escada` (linha de subida, largura, espessura, espelho, piso, desníveis do pé e do topo, cargas) em `Pavimento.escadas`; arquivo, validação (espelhos fecham o desnível), comandos, sólidos 3D por degrau e somatório (peso próprio do lance inclinado e dos degraus, cargas em projeção horizontal) com oráculo à mão
  - [x] K.9b2 Carga nos apoios (D-114): reações do lance biapoiado às vigas ou lajes do pé e do topo, no pórtico e na grelha, com aviso; importação do LANCE do LDF
  - [x] K.9b3 Tela: ferramenta Escada na planta (dois cliques), desenho em planta (degraus, seta de subida), propriedades no painel e captura
- [x] K.9b4 (pedido de 12/11/2026 09h37, D-116) Degraus acabados: espelho e piso do degrau acabado, camadas sobre os degraus, no piso de partida e no de chegada; primeiro e último espelho de concreto ajustados pelas camadas; painel, planta, 3D e somatório revistos (oráculo à mão); captura
- [x] K.9b5 (pedido de 12/11/2026 09h38, D-116) Tipo da escada: lisa, plissada, espinha de peixe e em balanço, com explicação de cada tipo no painel (o desenho esquemático passou para o K.9b6); 3D e peso próprio de cada tipo (oráculo à mão); cargas nos apoios: lisa e plissada nas pontas, espinha de peixe pelas pontas da longarina, em balanço como carga linear e torção na viga lateral (resposta de 12/11/2026 09h41), com aviso; captura
- [x] K.9b7 (pedido de 13/11/2026 12h22) 3D da escada de fundo liso: um poliedro só com o perfil dos degraus em cima e o fundo liso paralelo à linha dos cantos internos, a h/cos α dela (antes, prismas por degrau com o fundo em serra); volume do sólido igual ao da D-115; capturas antes e depois
- [x] K.9b8 (pedido de 13/11/2026 12h33) 3D da viga inclinada da espinha de peixe e do balanço com fundo reto, um sólido só (antes, um trecho em degrau por degrau); volume igual ao de `volume_da_viga`; plissada conferida (a dobra é o próprio tipo); capturas antes e depois
- [ ] K.10d (pedido de 13/11/2026 12h34) Escada em balanço: a viga que suporta os degraus é uma viga inclinada lançada entre dois pilares e entra no modelo como viga (pórtico e grelha, com a frente de Análise); lançada de outro jeito, erro de consistência de viga solta no espaço, o mesmo da viga sem pilar
  - [x] K.10d1 Contrato da viga inclinada para a Análise: `escadas.viga_inclinada` (vértices no topo da seção, b e h efetivos, pilares do Início e do Fim, cargas por trecho e por caso, parte excêntrica e braço); None sem os dois pilares (C-10)
  - [x] K.10d2 (frente de Análise, S.8a) A barra no pórtico e na grelha, e a escada em balanço fora de `analitico.escadas.pontas`
- [x] K.9b6 (resto do pedido de 12/11/2026 09h38) Desenho esquemático de cada tipo de escada no painel (corte da lisa, plissada, espinha de peixe e balanço), e campos da viga só ativos na espinha e no balanço; captura
- [ ] K.10 (pedido de 13/11/2026 12h02) Escada: níveis onde nasce e morre vinculados aos pavimentos e elementos de
  apoio (viga, pilar, laje ou muro). A entrada dos apoios no modelo de análise é da frente de Análise: viga e muro por
  elos rígidos (a ligação «Articulada» libera a rotação em torno da aresta), laje como apoio linear na grelha, pilar
  pontual
  - [x] K.10a Níveis: `Escada.nivel_inicio` e `Escada.nivel_fim` (`NivelVinculado`, P.6c7d) com `desnivel_inicio` e
    `desnivel_fim` derivados e vivos; validação (nasce abaixo de onde morre); grupo Níveis no painel
  - [x] K.10b Apoios: `Escada.apoios` (`ApoioEscada`: elemento, tipo, extremo Início/Fim/Patamar, ligação
    Articulada/Engastada); validação (o elemento existe, o tipo bate, sem duplicata); apagar o apoio deixa aviso, sem
    cascata; tabela «Apoios…» no painel com a lista dos elementos das plantas da escada
  - [x] K.10c Escolha do elemento de apoio pela planta (clicar no elemento a partir da tabela de apoios; hoje é uma
    lista); levar os apoios nas cópias (copiar planta, copiar, espelhar) quando o apoio também é copiado
  - [x] K.10f (pedidos de 13/11/2026 à tarde) Regras de apoio por tipo: «Bloco» entra nos tipos de apoio; C-09 espinha
    de peixe sem viga, pilar ou bloco no início e no fim («não está apoiada»); C-10 balanço sem pilar no início e no
    fim (viga «solta no espaço», como a C-04); C-11 lisa ou plissada nascendo em laje fora do modelo VI. Erros graves
    que não recusam o comando
  - [x] K.10g (pedidos de 13/11/2026 16h4x) Degraus com ou sem espelho (padrão sem espelho na espinha de peixe e no
    balanço: placas soltas sobre a viga); no balanço, posição dos degraus em relação à viga e altura da viga ajustada à
    geometria dos degraus (aumenta e avisa quando não comporta); 3D e capturas
  - [x] K.10h (pedido de 13/11/2026 ~14h) Fluxo de lançamento: diálogo com o pavimento (ou nível auxiliar) onde nasce e
    onde morre; clique no elemento de apoio do início (trava o ponto, como na viga); botão direito troca a planta para
    a de chegada; clique no apoio do fim. Níveis auxiliares no `NivelVinculado`
  - [x] K.10e (pedido de 13/11/2026 16h42) Botão direito na escada: «Abrir em 3D», janela 3D destacada com caixa de
    corte só com a escada e os elementos de apoio
  - [x] K.10j (pedido de 13/11/2026 14h22 Cuiabá) Degraus pelo conforto no lançamento: critérios de Blondel, espelho e
    piso (categoria Escadas); o número de espelhos que atende às faixas com os dois pontos fixos; fora, aviso
  - [x] K.10k (pedido de 13/11/2026 14h30 Cuiabá) Espinha de peixe sem espelho: triângulo de concreto entre o fundo
    de cada placa e o topo da viga (catetos piso e espelho, na largura da viga), no 3D e no volume. A armadura mínima
    de ligação fica para o detalhamento (K.10k2)
  - [ ] K.10k2 Detalhamento da espinha de peixe: armadura mínima de ligação da placa com a viga pelo triângulo
  - [x] K.10l (pedido de 13/11/2026 14h32 Cuiabá) Pisada sempre múltipla de 5 cm; o espelho pode ser quebrado; a
    sobra da linha de subida vai para a primeira ou a última pisada (ajuste)
  - [x] K.10m (pedido de 13/11/2026 14h40 Cuiabá) Viga inclinada da escada (espinha e balanço): desnível manual do
    topo no início e no fim, para pequenos ajustes da geometria
  - [x] K.10o (pedido de 13/11/2026 14h44 Cuiabá) Espessuras de todas as escadas no painel: degrau (espinha e balanço),
    dobra (plissada) e lisa, do vértice pisada/espelho à face inferior, na perpendicular; padrão 12 cm
  - [x] K.10n (pedido de 13/11/2026 14h41–14h42 Cuiabá) Patamar dentro do lance, no editor de geometria da escada: o
    usuário indica a altura do patamar, o comprimento e a espessura da laje (lisa e plissada)
  - [x] K.10n2 Patamar no lance da espinha de peixe e do balanço (viga com trecho horizontal sob o patamar)
  - [x] K.10i (revisão do lote K.10) A janela Dados do edifício valida os elementos com nível vinculado antes do OK
    (hoje mudar a cota pode deixar um muro com H ≤ h sem recusa; a validação acusa depois)
- [ ] K.9d (pedido de 12/11/2026 09h26; depois do G04 e do "fora do plano" do K.3d) Escadas especiais por MEF: lance em balanço com viga central, escada em L/U com patamar e helicoidal, modeladas em cascas (degraus como sólidos ou nervuras), com deslocamentos e esforços de casca (N11, M11...) na vista analítica: escala por faixas, valor no cursor, eixos locais, deformada com ampliação e marcadores com rótulo (a apresentação junta-se ao K.5b). Nenhum resultado na tela antes do oráculo independente (escada helicoidal com solução analítica de livro, balanço e L conferidos à mão). Referência visual (imagens de terceiros, fora do repositório) em `estructo/privado/REF-ESCADAS` da pasta do projeto
- [ ] K.8 [validação] Aceite parcial do G05 (gerador e ações; vento fica para depois do G04). Exceção à regra de gate completo, a decidir pelo Eng. Rodrigo (G00-ACEITE seção 4)

## Fase S — G04: kernel linear de barras espaciais (PLANEJAMENTO, tabela de gates)

- [x] S.1 [validação] ADR-0009 backend do solver (aprovado pelo Eng. Rodrigo em 12/11/2026 11h42: elemento e montagem próprios, scipy BSD
  para a solução, PyNite MIT só nos testes; protótipo em `tools/ensaio_solver`; D-181)
- [x] S.2a Núcleo do solver em `estructo/analitico/solver/` (elemento de 12 GL, regra do v_ref do ADR-0009, offsets
  rígidos, liberações por condensação, carga distribuída, apoios, molas por GL, GL inativos, Cholesky em banda com
  RCM e SuperLU, mecanismo como erro) com os casos de barra do CT-01 e CT-02
- [x] S.2b1 Leitura do `AnalysisSnapshot` em `solver/snapshot.py` (Ecs e Gc pela NBR 6118 8.2.8 e 8.2.9,
  modificadores do conjunto do caso, eixos locais pela vista, offsets, liberações, vínculos e molas numéricas, GL
  inativos, cargas do caso; flexão restrita da viga T na grelha; tabela de capacidades que bloqueia o resto; D-183)
- [x] S.2b2a Elo rígido e diafragma como ligações mestre–escravo no núcleo (eliminação u = T·u_r, sem penalidade) e no
  adaptador (corpo rígido dos elos com raiz no nó apoiado; mestre do diafragma só com UX, UY e RZ)
- [x] S.2b2b-1 v_ref do pilar e do elo vertical no gerador como referência do z local (ADR-0009, seção D; D-92), uma
  regra só em `vista.eixos_locais`
- [x] S.2b2b-2 Vínculo do pilar como modelo do apoio na grelha (articulado contínuo e independente, elástico contínuo
  com as molas do pilar; elástico independente e folga bloqueiam; D-185)
- [x] S.2b2b-3 Seção com Iyz no pórtico: eixos principais no núcleo e esforços de volta aos eixos locais (liberação só
  em y ou z, ou modificadores diferentes, bloqueiam)
- [x] S.2b2b-4 Molas G7 e do centroide com G11 desligado pela fórmula medida no Mod-Padrão (hipótese medida, D-183);
  mola acoplada no núcleo
- [x] S.2b2b G11 em barra inclinada e G7 inclinada fora da regra medida (a mola P1 foi feita no S.3f; elástico
  independente e base do pórtico no S.3d): a ponte mediu no TQS V26 a G7 de 0° a 90° (0°, 5°, 33,44°, 45°, 60°, 90°;
  pilar 50 × 20): a regra das cordas (D-794) bate a 0,01 % em todos, e sai o aviso K3-G7-EXTRAPOLADA (teste à mão a
  60°, cordas pelos lados vizinhos). G11 em barra inclinada não ocorre: a malha das lajes só sai em X e Y (G5 sem
  ângulo); o bloqueio K3-G11-INCLINADA fica para quando a malha girar
- [x] S.2c CT-03 e CT-04 (pórticos, diafragma, liberações, apoio elástico) e PyNite (MIT) como segundo cálculo
- [x] S.3a Carga concentrada na barra: `CargaConcentrada` no contrato (esquema 3) e forças nodais equivalentes no núcleo
  (funções de forma exatas), base da transferência
- [x] S.3b Grelha resolvida e transferência das ações das lajes ao pórtico (ANA-02): `analitico.transferencia`, cargas
  concentradas nas vigas e nos pilares do pórtico, com balanço de força e momento (D-184)
- [x] S.3c-1 Mola G11 ligado pela fórmula medida no Mod-Padrão (hipótese medida, D-186): Tipo e Reserv resolvem;
  reações do Reserv por pilar comparadas com o .Lst (pasta privada)
- [x] S.3c-2 Mola G7 de viga inclinada em pilar retangular pela regra medida na V5 curva (D-183): Cobertura resolve
- [x] S.3c-3 Molas G7 na planta em que o pilar nasce (lance fictício de 1,0 m do .GRE da Fundação, D-183): as quatro
  grelhas do Mod-Padrão resolvem
- [x] S.3d Resultados do CT-D1 (rodadas D1-0, D1-1, D1-2): Leqv = mín(LEPMOL·bw; Lapo) no G7 (D-183); G11 com
  d = mín(corda; 1,5·h) e uma mola por face quando o limite age (D-186); pórtico com E = 1,1·Ecs (D-261); pilar
  poligonal com J = 1·10⁻⁵ (D-180); base do pórtico pelos critérios e pelo pilar (aba Pórtico), molas P18 em kN, e
  elástico independente com G7 por viga, elástico contínuo com o G11 da laje (D-185, D-18); Tipo repetido com a
  mola da repetição típica (D1-4)
- [x] S.3e Carga parcial na viga (D-184): trecho da carga lançada na viga, distribuída no trecho exato no pórtico e
  na grelha (contrato, solver, cargas, tela)
- [x] S.3f Flexibilização P1 no pórtico (D-183, D1-1): trecho de 0,10 m na ponta da viga com
  I = 0,75·Leqv·Capo³/12·Σ(1/L)/REDMOL·(E_grelha/E_pórtico), Leqv com o LEPMOV
- [x] S.3h Pilar poligonal sem regra medida (L, U girado, viga inclinada num pilar que não é retângulo) no global: mola
  G7 da grelha e trecho P1 do pórtico pelo retângulo Capo × Lapo das cordas no apoio (hipótese D-375, a conferir no
  CT-D6 com o GREFOR.LST e o .POR do TQS)
- [x] S.3g Opções de modelo da análise nos critérios (regra do Eng. Rodrigo de 13/11/2026): molas da base do
  pórtico, trecho P1, J do pilar poligonal, G11 (fator da espessura e divisores)
- [x] S.4a Combinações e envoltórias da análise (G06, D-215; pedido do coordenador de 13/11/2026): fatores pelo gerador
  dos blocos (mesmos nomes), combinação só com permanentes (NBR 8681 5.1.3.1), γg favorável e ψ0/ψ1/ψ2 nos critérios,
  superposição por snapshot e conjunto, esforços nas estações da barra (esq/dir na carga concentrada), envoltória com
  vetor concomitante, `EsforcoPilar` (base, topo, nó interno) e ação na fundação dos blocos; ELS das vigas pela grelha
  do pavimento (decisão do Eng. Rodrigo de 13/11/2026)
- [x] S.4b Deslocamento nas estações da barra (pedido da frente de vigas de 13/11/2026, para a flecha da viga pela grelha; a D-287 é da frente de vigas, no PR dela): pontas do trecho deformável pelo
  offset, Hermite cúbica com os giros mais a parcela das cargas no vão com as pontas presas (Roark, biengastada);
  recusa momento concentrado, trecho P1 e seção com Iyz
- [x] S.4c ELS não linear na grelha (rigidez fissurada, como o TQS), com o `els.py` das vigas (Branson, 17.3.2.1.1):
  combinação de serviço como caso único, Branson por barra e iteração secante; armadura informada ou taxa mínima dos
  critérios (D-189); conferir no CT-D4 com a grelha não linear do TQS
- [x] S.4d Ponto físico da estação com offsets (pedido da frente de vigas para o V.1c, pórtico com a viga ligada ao
  pilar fora do eixo): `combinacoes.ponto_da_estacao`, no trecho deformável entre (nó + offset) das pontas
- [ ] S.5 Lajes treliçadas e PavPlus na grelha (pedido do Eng. Rodrigo de 13/11/2026: tipos muito usados no escritório),
  modelo analítico como o TQS, consumindo o piso do CT-D4 com esses tipos (V26.8.42; números só na pasta privada):
  - [x] S.5a1 Malha da treliçada unidirecional: uma linha por vigota no intereixo da fôrma (a primeira a meio intereixo
    do contorno), T da vigota com a capa e torção / 200 (critério), transversal só pela capa no espaçamento do critério
    (D-190); peso próprio continua o de maciça (conservador) até o CT-D4
  - S.5a Treliçada unidirecional: linhas de vigota no intereixo do catálogo (K.3d3a, D-95), seção T da vigota com a capa,
    divisor de torção (200, NERVURA.DAT, K.3d8c2), direção transversal só pela capa ou por nervura de travamento,
    apoio da vigota na viga e no pilar, peso próprio pelo enchimento; conferir malha, inércias e flechas no CT-D4
  - S.5b Treliçada bidirecional (vigotas nas duas direções), se o CT-D4 trouxer
  - [x] S.5c1 PavPlus na grelha pela regra da nervurada (K.3d8b) com a fôrma Impacto 10+10: seção T (750 cm², CG a
    13,2 cm, maciça equivalente de 15,0 cm), consumo (14,1 cm, 352 kg/m²) conferidos com a tabela do fabricante e faixa maciça em
    volta do pilar pela malha, sem código novo (`tests/test_grelha_pavplus_s5c.py`); divisor de torção e malha do
    TQS para a PavPlus conferir no CT-D4 (S.5d); tipo de laje próprio no modelador espera a D-268 (P.11b)
  - S.5c PavPlus: lançada no TQS como laje nervurada com catálogo de fôrmas próprio (Eng. Rodrigo, 13/11/2026); é
    laje lisa nervurada protendida (frente TQS, PR #330): fôrma Impacto 10+10 = 20 cm, cubetas 61 × 61, maciço em volta
    do pilar; oráculo do fabricante: inércia de maciça de 15 cm (1,72·10⁻⁴ m⁴ por nervura de 0,61 m) e peso próprio de
    352 kg/m². Na grelha segue a nervurada (K.3d8b) com as fôrmas desse catálogo; conferir no CT-D4. A protensão da
    laje entra com a Fase W/G13 (avisar a frente de vigas e protensão)
  - [x] S.5d1 Parte 3 do edifício de teste do CT-D4 (`tools/edificio_teste_tqs.py --parte3`): no Piso 3, treliçada
    unidirecional com vigotas em x (L1) e em y (L2) e PavPlus Impacto 10+10 (L5); grelha do Piso 3 resolve, linhas de
    vigota e equilíbrio conferidos à mão (`tests/test_edificio_teste_tqs_parte3.py`); a rodada no TQS é da frente PONTE
  - [x] S.5d1r Edifício de teste com as medidas que faltavam do roteiro do CT-D4 (`--roteiro`, fechamento do CT-D4,
    05/12/2026): capitéis de 2,20, 1,60 e 2,20 deslocado no Piso 2 (D-99), furo junto do P8 no Piso 1 (punção, roteiro
    5.7), furo que corta nervuras, shaft nos três pisos e furo na treliçada (blocos recortados no furo, também na ida);
    medidas e desconto de carga conferidos à mão (`tests/test_edificio_teste_tqs_roteiro.py`); a rodada no TQS é da
    frente PONTE (EST-CT-D4-ROTEIRO)
  - S.5d Comparação com o TQS no piso do CT-D4 (esforços e flechas das vigotas, reações nas vigas)
    (30/11, rodada parcial da PONTE: PavPlus L5 com M+ 0,94/0,97, M− 1,02/1,05 e flecha 0,93, inércia da nervura
    igual; maciças 0,96 a 1,07; total de carga nas vigas igual, mas o TQS leva mais carga direto aos nós de pilar e as
    vigas ficam entre 0,88 e 1,36; viga ao lado da PavPlus em T pela capa confirma a D-1056 (inércia 1,06 do TQS com
    a mesa, 0,68 sem). A treliçada foi lançada pela API com as fôrmas na segunda rodada: ver S.5d3)
  - [x] S.5d2 Carga da laje direto no pilar (achado da S.5d): o TQS mantém a linha da malha a 2,5 cm da face da viga e
    ela chega ao pilar; a distância mínima ao contorno deixa de valer na face paralela de viga (critério
    `grelha_distancia_face_viga`, padrão 0; D-192). Malha das maciças do Piso 3 igual à do TQS; carga direto nos nós
    de pilar de 0,18 para 0,56 do TQS. Resta a linha de borda da nervurada (a do Estructo fica 1,43 vez mais longe da viga que a do TQS)
  - [x] S.5d3 Treliçada como o TQS (rodada com a treliçada EPS lançada pela API, 30/11; D-190 respondida): só as
    vigotas, sem transversal interna; ponta da vigota sobre a viga e na face do pilar com barra de 0,01 m e flexão
    ÷ 200; alma retangular da largura de cima; torção ÷ 100; `--blocos-trelicada` no edifício de teste (sem os blocos o
    PP é o de maciça). Piso 3: flecha 0,90/0,93, M− da vigota de 4,0/6,0 para cerca de 1,05/1,6, M+ da vigota interna
    por volta de 0,95. Resta a faixa maciça de borda e as barras transversais de borda do TQS
  - [x] S.5d4 Faixa maciça de borda da treliçada como o TQS (D-1057): sem vigota por fora da fileira da ponta; a borda
    vira linha(s) retangulares largura × espessura (n = ⌈w/(intereixo/2)⌉), torção da vigota, ponta com o divisor
    próprio; vigota vizinha com a T do intereixo; `--blocos-trelicada` com a arrumação do gerador da ponte. Piso 3:
    malha da treliçada igual à do TQS; carga nos nós de pilar 0,70 (G); M+ 0,96; flecha 0,89/0,91. Restam as barras
    transversais de borda e a linha de borda da nervurada
  - [x] S.5d5 Bordas pelas sondas S5d-borda do TQS (D-1058): treliçada com a transversal de borda na sobra ao longo
    da vigota (altura = espessura − 0,03, hipótese; carga da largura dela) e f da faixa de borda revisto para 0,4
    (D-1057); nervurada com a faixa de borda numa linha só (b = w), atrás do critério `grelha_nervurada_faixa_borda`
    (padrão 0 até o detalhamento da nervurada deixar de usar as linhas da grelha como nervuras)
- [x] S.6 Desaprumo e γz (pedido do coordenador e da frente de pilares de 13/11/2026; preparo do G09): desaprumo como
  ação horizontal carga a carga (θa da 11.3.3.4.1, um caso por direção, conjunto ELU_horizontal), γz por combinação
  (15.5.3, não aplicável com diagnóstico), esforços dos pilares com a 2ª ordem global (1 em nós fixos, 0,95·γz até 1,3,
  15.7.2) e campo no `EsforcoPilar`; ELU soma ELU_vertical e ELU_horizontal como o Modelo IV (D-191)
- [x] S.7 Muro de arrimo integrado ao pórtico (decisão do Eng. Rodrigo de 13/11/2026: contenção de subsolo e garagem
  entra no modelo global; opção por muro no modelador, D-193). Integrado: recebe vigas, pilares e lajes apoiados e entra
  no pórtico e na grelha. Não integrado: dimensionado isolado (motor do MuroCalc), sem afetar o pórtico. A interface e o
  campo do domínio são combinados com a frente do editor (P.6c).
  - [x] S.7z [validação] ADR-0012 elemento de casca plana (MITC4 + membrana com drilling, código próprio), aprovado pelo
    Eng. Rodrigo em 13/11/2026; base do S.7b e do K.9d
  - [x] S.7b0 Elemento `casca.Casca` no núcleo do solver (`estructo/analitico/solver/casca.py`): MITC4, membrana com
    modos incompatíveis e drilling por penalidade, pressão nos nós, esforços por metro; oráculos de remendo (MacNeal e
    Harder, também com ω ≠ 0), placas de Timoshenko apoiada e engastada (e em malha distorcida), placa em balanço sob
    empuxo triangular (flecha, my e qy), viga-parede no plano, telhado de Scordelis-Lo, 6 modos de corpo rígido no
    elemento distorcido e o comportamento do drilling com barra no plano
  - [x] S.7b1 Cascas no contrato do snapshot (`cascas`, `cargas_de_superficie`, conjunto de rigidez), resultados por
    combinação e mecanismo localizado com GL de casca; checagem K.6 com as cascas; esquema 8
  - [x] S.7a Contrato com o editor: campo `Muro.integrado` (padrão sim, D-270 do editor), o que o modelador
    mostra e como a vista analítica desenha o muro integrado e o isolado (`vista.Painel`: cascas do muro integrado
    translúcidas com a malha, camada "Cascas do muro", seta da carga de superfície do caso no centro da casca em
    kN/m²; apoio do muro não integrado com símbolo próprio, `apoio_muro`; o campo e o modelador são do P.6c)
  - [x] S.7b2 Malha do muro em cascas (`analitico/muro_casca.py`): fuste na superfície média, base (sapata) sobre
    apoio de Winkler distribuído na casca (kh, kv; matriz consistente; esquema 9), engaste só como opção; kv de Bowles
    (D-195); oráculos: rotação da base M/(kv·I), tensão no solo de Das, viga engastada e apoiada sob empuxo, peso no
    muro em L
  - [x] S.7b3 Muro integrado no gerador do pórtico: critérios `muros_malha_tamanho`, `muros_kv`, `muros_kh_relativo`
    e `muros_base_engastada` (escopo até o elemento), kv de Bowles pela tensão admissível do muro (recusa sem ela),
    nós pela posição (o nó do muro sobre o de pilar ou viga é o mesmo), modificadores dos conjuntos (D-196), peso
    próprio das cascas (sem repetir o trecho do fuste dentro da base; dente com aviso), balanço com cargas de superfície,
    conectividade com as cascas
  - [x] S.7b4 Travamento do topo pela laje (diafragma da planta nos nós do topo do muro, D-193 item 5; com o P16,
    diafragma só nas plantas com muro travado, D-197)
  - [x] S.7b Fuste no pórtico em casca (ADR-0012, D-193); barra que chega ao muro no plano dele (viga engastada,
    pilar nascendo no muro) ligada por elos rígidos aos nós da parede na altura da seção, porque o drilling não
    engasta (nota do S.7b0 no ADR-0012); base realista como o MuroCalc: sapata
    sobre molas verticais sem tração e mola horizontal no fundo, estacas por molas; engaste só como opção explícita;
    oráculo: parede em balanço e parede apoiada no topo com solução de livro, tensão no solo pela fórmula de Das
    (feito em S.7b0 a S.7b4; a falta de tração do solo é verificada no S.7f pela base rígida com contato parcial,
    decisão de molas lineares de 13/11/2026; o muro do modelo não tem estacas, a cortina de estacas é o P.6h)
  - [x] S.7c Empuxo como caso permanente próprio definido no editor do edifício, como o vento (D-193, item 4; tela
    combinada com o editor); pressões no fuste por Rankine ou Coulomb do motor do MuroCalc, sobrecarga q e nível
    d'água; a laje apoiada trava o topo (item 5); γ pelos critérios de combinação; oráculo à mão
  - [x] S.7d Elementos apoiados no muro: viga sobre o muro (apoio contínuo ao longo do topo), pilar nascendo no muro
    (nó do fuste), laje apoiada no bordo (na grelha, o muro como apoio linear rígido em z ou como viga equivalente,
    D-193) e transferência das reações da grelha ao pórtico
  - [x] S.7e Esforços do muro integrado por faixa (N, M, V por metro) para o dimensionamento e o detalhamento do P.6c;
    muro não integrado recebe as reações das peças apoiadas como cargas do cálculo isolado, com aviso
    - [x] S.7e1 `analitico.esforcos_muro`: N, M e V por metro no centro de cada casca do fuste (seção horizontal) e
      da base (seção vertical, da ponta ao talão), por trecho da linha e por caso ou combinação, e a envoltória por
      trecho e fileira; oráculo: estática do fuste em balanço (sobrecarga, empuxo, peso) e da base rígida (Das)
    - [x] S.7e2 Muro não integrado: as reações das peças apoiadas nele como cargas do cálculo isolado, com aviso
      (`S7-MURO-ISOLADO`; apoio rígido só em Z no pórtico e na grelha, hipótese D-360;
      `esforcos_muro.cargas_no_muro_isolado` e `Transferencia.cargas_muros`)
  - [x] S.7g Etapas construtivas do muro (D-193, item 5): por muro e por etapa, se a laje trava o topo (padrão sim)
    e o que muda na etapa (aterro, sobrecarga, NA, situação), no padrão das fases do MuroCalc; etapa sem travamento é
    calculada com o muro em balanço no seu próprio modelo, e o dimensionamento e a estabilidade usam a envoltória das
    etapas (exemplo: cortina de estacas em balanço antes da laje); campo e tela combinados com o editor
    (`etapas_muro`: modelo próprio por etapa anterior, só o muro, em balanço ou com o topo preso pela laje do pórtico
    global, hipótese D-361; malha com as fileiras de todas as etapas; campo `EtapaMuro` do P.6c7b)
  - [x] S.7f Estabilidade do muro integrado por trecho e combinação, com as reações do modelo global: tombamento,
    deslizamento e tensões no solo (motor do MuroCalc trazido para `estructo/`, fatores da NBR 11682 nos critérios);
    oráculo: exemplo resolvido de livro usado pelo MuroCalc
    (`estabilidade_muro`: reações das molas da base por trecho e combinação característica, verificações do motor do
    P.6c8a; tombamento sem travamento remetido ao cálculo isolado; hipótese D-362)
  - [x] S.7h Aterro com os campos do muro do P.6c8c (D-364): terrapleno inclinado β, camadas, drenagem (sem drenagem
    eficaz o aterro satura, D-279) e passivo do solo à frente, pelo motor do MuroCalc (`empuxo_muro.perfil`,
    `estabilidade_muro.faixa_da_base` e `passivo`); 5 testes com oráculo à mão
- [x] S.10 Análise modal da grelha (pedido da frente de vigas de 15/11/2026, vibração do 23.3, D-292): `nucleo.modos`
  (K·φ = ω²·M·φ, massa consistente das cargas, m = |Fz|/g), `snapshot.modos_snapshot` e
  `modal.modos_da_combinacao` (massa da combinação frequente, 11.8.3.1); hipóteses na D-365
  - [x] S.10a Inércia fissurada na vibração (D-365, decisão do Eng. Rodrigo de 15/11/2026): `modal.modos_fissurados`
    (rigidez de Branson do S.4c na mesma combinação da massa)
- [x] S.9 Avisos da Análise na Central de avisos e erros (P.13, regra do Eng. Rodrigo de 13/11/2026):
  `analitico.central.avisos_de_analise` converte os diagnósticos do gerador, da checagem e do solver (ANA- + código de
  origem); erro grave só para a consistência do modelo (`GRAVES`, mecanismo), o resto do erro é erro, aviso é aviso;
  inscrita em `avisos.FRENTES_COM_RESULTADO`
- [x] S.8a Escada em balanço com viga inclinada entre pilares no pórtico e na grelha (K.10d, pedido do Eng. Rodrigo de
  13/11/2026 12h34): `escadas.viga_inclinada` do editor (eixo pelo topo, pilares das pontas, carga e torção por metro)
  ligada como barra inclinada; a escada sai do `pontas()`
- [x] S.13 Pilar que nasce em viga (pilar de transição), achado da rodada FRONTEIRA da ponte TQS × Estructo (29/11/2026:
  P7 na V2 do Piso 1, Mk+ 66,2 kN·m no Estructo contra 180,1 no TQS)
  - [x] S.13a A carga do pilar entra na grelha da planta em que ele nasce (D-995): acúmulo das reações das grelhas de
    cima mais o peso dos lances, com a viga indeformável, como a «carga estimada nas vigas de transição» do TQS
    (`analitico.pilares_nascendo`, `vigas.processamento.grelha_carregada`); não vai ao pórtico pela transferência (lá o
    pilar é barra). FRONTEIRA: V2 do Piso 1, Mk+ 180,8 kN·m pela grelha (TQS 180,1 pórtico, 164,6 grelha)
  - [x] S.13b Pórtico com a viga de transição enrijecida (MULETR do TQS = 10, critério `portico_transicao_multiplicador`)
    num segundo pórtico das cargas verticais (`pilares_do_modelo.PorticoResolvido.enrijecido`, D-996); os pilares que
    nascem em viga dimensionam pela envoltória dos dois. FRONTEIRA: Nd máx do P7 5,84 → 16,54 tf
  - [x] S.13b2 Vigas pela envoltória do pórtico elástico e do enrijecido (`processamento.esforco_do_portico`, diagramas
    «(transição enrijecida)»). FRONTEIRA, V2 do Piso 1: Md+ 92,3 (elástico) e 236,0 kN·m (enrijecido)
  - [x] S.13d Molas viga–pilar (P1) no FRONTEIRA: as inércias batem com o .POR do TQS; a diferença era a topologia
    (D-997). S.13d2: a ligação P1 vira uma barra única entre o nó do pilar e o nó da viga, com a viga contínua, como o
    TQS (decisão do Eng. Rodrigo, 29/11/2026). FRONTEIRA: N do P7 0,85 × 0,71 tf (elástico) e 8,37 × 7,98 tf (enrijecido)
  - [x] S.13c Carga do pilar na grelha pela normal do pórtico enrijecido, como o TQS (7,97 tf), no lugar da descida pelas
    grelhas (10,2 tf; conservadora), depois do S.13b: `pilares_nascendo.normais_do_portico` (N na base do primeiro
    lance, caso a caso), critério `grelha_transicao_normal_portico` (D-1055; 0 volta à descida), `resolver_grelha(...,
    portico=)` e o global refaz a planta com o pórtico pronto; sem pórtico, descida com o aviso K4-NASCENDO-DESCIDA.
    FRONTEIRA, P7 na V2 do Piso 1: 8,38 tf (TQS 7,97; descida 9,25)
- [ ] S.11 Vento e estabilidade global (pedido do Eng. Rodrigo de 27/11/2026 20h09 Cuiabá: «Vamos seguir nessa frente»;
  oráculos: NBR 6123:2023, IBRACON vol. 2 cap. B12 Exemplo 1, listagens do TQS V22 do Mod-Padrão em privado)
  - [x] S.11a Forças estáticas de vento por piso (`cargas/forcas_vento.py`: S2 pela 5.3.3 com as Tabelas 1 a 3, Vk, q,
    Fa = q·Ca·Ae, excentricidade da 6.1.4) e vento e desaprumo como casos do pórtico (`analitico/vento.py`: cargas
    nodais nos topos dos lances de pilar de cada piso, resultante no centro da fachada ± e, 8 casos ±e, tipo vento nas
    combinações, γz com vento); critério `analise_acoes_horizontais` desligado até a comparação (D-366, D-367, D-368)
  - [x] S.11b Comparar com o TQS V22 no Mod-Padrão (PORALF.LST: CHor, M1, M2, γz, FAVt por caso e combinação; forças
    do FOR0001.POR), registrar as diferenças (edição 1988 × 2023, S2 abaixo de 5 m) e ligar o critério com o ok do
    Eng. Rodrigo
    (28/11: forças batem com o Mod-Padrão atual, 0,6 % no momento de tombamento; rigidez 1,8× pela ligação viga–pilar,
    D-188, e o Eng. Rodrigo decidiu não mudar ainda; critério segue desligado; 30/11: cargas verticais por piso contra o TQS V26, PP 0,90, G 0,99, Q 0,96,
    D-1059: falta a escada no modelo, a Cobertura tem cubetas a mais e o TQS dobra a carga do reservatório; 30/11 21h30: com a escada
    e as cubetas, cargas 1,00; γz dentro de 0,01 do TQS com as bases das fachadas
    como no .POR, D-1090; aceite do Eng. Rodrigo em 30/11/2026, com o S.11h)
  - [x] S.11c Parâmetro α (15.5.2) e relatório de estabilidade global por caso e combinação (como o PORALF: CTot, M1,
    M2, γz, FAVt, α), com a árvore de explicação (PLANEJAMENTO 6.5); oráculo IBRACON 12.7.5 e 12.7.6
    - [x] S.11c1 α e relatório por caso de vento no domínio (`analitico/estabilidade.py`: ΔB da barra unitária, (EI)eq,
      α1 pelo critério `alfa1_contraventamento`, CTot/CHor/M1/M2/γz do caso simples; D-369)
    - [x] S.11c2 Relatório na tela, com as combinações (γz e FAVt) e a árvore de explicação (janela «Estabilidade
      global» da aba Análise › Estabilidade, `estructo_ui/janelas/estabilidade_global.py`; `estabilidade.do_edificio`,
      `relatorio_combinacoes` e `explicar_*`; FAVt pelas hipóteses da D-370, critérios `favt_deslocamento_*`)
    - [x] S.11c3 Oráculo do γz pelo exemplo resolvido do IBRACON (vol. 2, 12.7.6), para fechar o S.11c
      (`estabilidade.gama_z_por_pisos` com as direções X e Y do livro, e o γz do pórtico igual ao tabular por piso)
  - [x] S.11d Deslocamentos horizontais no ELS (13.3: H/1700 no topo, h/850 entre pisos, 30 % do vento; IBRACON 12.7.7)
    (`estabilidade.deslocamentos_els` e `verificar_deslocamentos`, critério `els_fator_modulo`, D-371; tabela e explicação
    na janela «Estabilidade global»)
  - [ ] S.11e P-Δ (G09): análise de 2ª ordem para γz acima de 1,3 e como alternativa ao 0,95·γz (RM2M1 do TQS);
    ADR-0015 (dois passos com rigidez geométrica, aprovado em 28/11/2026)
    - [x] S.11e1 P-Δ por combinação e RM2M1 no relatório (`nucleo.rigidez_geometrica`, `analitico/p_delta.py`,
      `estabilidade.com_p_delta`, critério `p_delta_aplicar`, coluna RM2M1 na janela; oráculo do balanço à mão; D-372)
    - [x] S.11e2 Esforços do P-Δ no dimensionamento dos pilares no lugar do 0,95·γz (`p_delta.segunda_ordem`, critério
      `p_delta_aplicar` no `pilares_do_modelo.dimensionar`; binário N·Δ nas estações; oráculos à mão do balanço e do
      pórtico de viga rígida; D-373)
    - [x] S.11e4 2ª ordem global (0,95·γz ou P-Δ) também nas ações na fundação de ELU (`acoes_na_fundacao`, sapatas e
      blocos, D-374) e nas lâminas dos pilares-parede (mesmo caminho das estações da S.11e2)
    - [x] S.11e3a Edifício de validação da ponte (EST-TESTE-VALIDACAO, TQS V26): γz dos casos de vento e diagnóstico do
      1,33; regra de 30 % entre vento e desaprumo (11.3.3.4.1, critério `desaprumo_regra_30`, D-376) e H com o
      pavimento repetido no topo
    - [x] S.11e3b Vento × desaprumo só nos pares que se somam (regra de 30 % ligada): os de sentido oposto anulavam o
      M1 e o γz passava de 2,4 no edifício de extremos da ponte (D-376)
    - [x] S.11f Vento e desaprumo LIGADOS no padrão (`analise_acoes_horizontais` = 1, D-368, ok do Eng. Rodrigo em
      29/11/2026); característica das fundações soma os conjuntos do Modelo IV (D-374)
    - [x] S.11g Ligação viga–pilar com a rigidez da torção da ligação do TQS (`portico_p1_fator_torcao` = 1,4, D-188)
    - [x] S.11h Mola de giro na base do pilar no pórtico (RX e RY; critério `portico_mola_base_rotacao`, padrão 0 =
      restrito como o TQS, e `Pilar.mola_base_rotacao`), pedida pelo Eng. Rodrigo no aceite do S.11b (30/11/2026)
    - [x] S.11e3 Comparação do RM2M1 do P-Δ com o PORALF (R2 e ESBELTO-15 da ponte, vento ligado, D-188): RM2M1 dentro
      da faixa do TQS nas duas direções; a definição da D-372 fica confirmada pela paridade; D-373 já respondida
    - [x] S.11e3c Esforços do P-Δ na base contra o TQS com a D-188 (R2 da ponte): γz a cerca de 1 % e amplificação do
      P-Δ na faixa do TQS; o cortante total na base saía 5 % abaixo e a causa provável é a meia faixa de vento abaixo
      do 1º piso, que ficava fora do pórtico: agora vai ao pé dos lances e entra na reação (D-366); paridade do
      cortante a confirmar na próxima rodada da ponte
    - [x] S.11e3d Linha interna de pilares mais rígida que no TQS (momento e cortante na base): o pilar sem viga no
      piso de laje lisa ficava solto no plano; agora a laje o prende por faixas, como o pórtico do TQS (critério
      `portico_faixa_laje_pilar_solto`, D-1050). Com os pilares do edifício do TQS em C30 como o modelo (D-1051), o γz fica a menos de 0,5 %
    - [x] S.11e3e MZ na base que o TQS não tem: divisor da torção dos pilares como o TQS (critério
      `portico_divisor_torcao_pilares` = 100, D-1052 respondida pelo Eng. Rodrigo em 30/11)
    - [x] S.11e3f Cortante dos pilares internos (laje lisa) com P-Δ acima do TQS, com o momento P-Δ perto (R2 em C30):
      o TQS usa a matriz geométrica consistente; agora é o padrão (critério `p_delta_matriz_consistente`, D-1053
      respondida pelo Eng. Rodrigo em 30/11)
    - [x] S.11e3g Resíduo do cortante P-Δ dos pilares internos da R2: normais do passo 1 contra as do TQS. O TQS usa a
      área dos pilares × max(MULAXI, MULETR) nas verticais e um segundo pórtico (VTN) com × MULAXI, com envoltória
      (critério `portico_vtn`, D-1054 respondida pelo Eng. Rodrigo em 30/11)
    - [x] S.11e3g2 Envoltória do VTN nas cargas das fundações (sapatas, blocos e o mapa de tensões na base), com as
      combinações marcadas «(VTN)»; recalques ficam no pórtico principal (caso 1 do TQS)
    - [ ] S.11e3h Momento e deslocamento lateral dos pilares de borda só com as cargas verticais (P6 da R2) acima do
      TQS, que não dependem da área (MULAXI). Investigado em 30/11: não vem da transferência da grelha (o TQS também
      leva os momentos da laje ao pilar), nem da inércia lateral das vigas; o piso 1 do Estructo gira e anda em Y no
      peso próprio, o do TQS não. Efeito pequeno no pilar-parede; parado até haver caso em que pese
- [x] S.12 Igualar ao TQS o que a rodada R1 da ponte (edifício-exemplo 3D, TQS V26) mostrou diferente
  - [x] S.12a Área das cargas distribuídas da laje entre as faces das vigas e dos pilares do mesmo nível, como o AREA
    do LDF (critério `cargas_area_laje`, D-378)
  - [x] S.12b Vigas dimensionadas pelos esforços do pórtico espacial, como o TQS (`frameBeamsTrnsf`); flechas pela
    grelha (critério `vigas_esforcos`, D-379)
  - [x] S.12d Plastificação das lajes sobre as vigas só na ponta de 0,01 cm junto ao eixo, como o LAJEPLAN do TQS
    (critério `grelha_comprimento_plastificado`, D-377; rodada R2)
  - [x] S.12c Conferir de novo contra a R1 (Σ AREA por laje e Mk− das V5/V6 do Tipo; a frente PONTE repete o lado do
    Estructo depois do lote): com a main de 30/11 (vigas pelo pórtico) e a L3 maciça como na ida, V5 do Tipo vão 2 a
    −3,7 % (Mk− P6), +2,1 % (Mk+) e −2,5 % (Mk− P10) do TQS; Σ AREA explicada (TQS arredonda a carga a 0,01 tf/m² e não
    desconta furo); a R1 não trouxe a V6 (números em privado/R1-S12c/)
- [ ] S.3c Primeira comparação com o TQS (K.7c): grelha e pórtico do Mod-Padrão; faltam as cargas da Fundação (pilar sem lance abaixo) e a divergência de cargas do Tipo (≈ 3×, aguarda o Eng. Rodrigo)
  - 30/11/2026: a rodada R3 da ponte (Mod-Padrão copiado no TQS V26, vigas pela grelha) fecha o Tipo (Σ R máx das
    vigas 0,999; Mk ±7 %): os ≈ 3× vinham do .GRE do V22 com o Tipo repetido. Falta a Cobertura nervurada (Mk+ das
    vigas 0,62 e PP da grelha +16 % contra o V22): pedida à frente PONTE a listagem da grelha da Cobertura no V26
    (soma das reações por caso e PP por laje); números em privado/
  - [x] S.3c3 Cobertura nervurada do Mod-Padrão (V26, rodada da ponte): Σ reações e PP por laje batem (0,4 % e
    0,5 %); a diferença era a viga ao lado da nervurada, em T com a mesa da capa no TQS e retangular no Estructo
    (D-1056: mesa colaborante com a espessura da capa). Mk+ das vigas da Cobertura de 0,62 para 0,78 do TQS em soma
    (mediana 1,11). Fica para a comparação por barra: V5/V7 e V1/V4 no 1º vão e o divisor do maciço junto às vigas

## Fase M — Controle por IA via MCP (PLANEJAMENTO 10.1, D-08)
- [x] M.1 [validação] ADR do servidor MCP: SDK e licença, transporte local, níveis de permissão (Leitura, Proposta, Execução), mapeamento dos comandos de domínio e rastro na auditoria. VALIDADO por Eng. Rodrigo em 12/11/2026: "aprovo o ADR 008" (ADR-0008 aceito; D-160 a D-163 pelas hipóteses do ADR)
  (12/11/2026: ADR-0008 proposto, D-160 a D-163; AGUARDA VALIDAÇÃO do Eng. Rodrigo)
- [x] M.2 Servidor MCP de leitura e modelagem, sobre os comandos de domínio (depois do M.1)
  - [x] M.2a Sem tela: catálogo de comandos (`estructo/aplicacao/catalogo.py`, unidades da borda m, cm, graus, tf),
    sessão com os três níveis, propostas, proposta obsoleta e registro da IA no projeto (`estructo/mcp/sessao.py`),
    servidor por stdio (`python -m estructo.mcp`), `mcp` 2.3.0 registrado; testes com cliente em memória e stdio
  - [x] M.2b Borda Qt
    - [x] M.2b1 HTTP em 127.0.0.1 com token e arquivo de conexão do usuário, passagem para o thread da interface,
      `ComandoDominio` no `QUndoStack` do pavimento com a origem "IA: <cliente>" (Ctrl+Z desfaz), barra de estado com o
      nível e as propostas, painel Propostas da IA com o nível, aceitar e recusar; captura; latência por chamada medida
      (meta de 100 ms do ADR; no contêiner 48 ms leitura e 56 ms proposta, medir no Predator)
    - [x] M.2b2 Prévia fantasma da proposta selecionada na planta e no 3D, realce do que a IA criou ou mudou até a
      próxima ação do usuário; ligar e desligar também em Arquivo › Opções › IA (MCP), lembrando a escolha
      e recusa do pedido também durante arrasto ou menu aberto (hoje só com diálogo modal)
  - [x] M.2c Catálogo maior
    - [x] M.2c1 Envelopes `criar_pilar`, `criar_viga`, `criar_laje`, `criar_eixo` (unidades da borda, nome automático,
      o mesmo `criar` do lançamento e o crivo de consistência)
    - [x] M.2c2 Espelhar, matriz, dividir e unir vigas, os `COMANDOS` de volumetria e paramétricos
    - [x] M.2c3 Recursos `estructo://projeto/...` e pedido composto (uma ação só)
    - [x] M.2c4 `capturar_vista` e ponte `estructo-mcp-ponte`
- [x] M.2e Pilar em L, U, T e circular pela IA (`criar_pilar` com `forma` e `abas`, as formas do lançamento)
- [x] M.2f Viga com ligação automática das pontas pela IA (`criar_viga` com `ligar_pontas`, como no lançamento da tela)
- [x] M.2g Abertura (shaft ou furo em laje) e espessura/rebaixo da laje pela IA (`criar_abertura`, `alterar_laje`)
- [x] M.4c «Refazer pelo cálculo» de um detalhe pela IA (`refazer_detalhe`; folha emitida recusada, D-871)
- [x] M.2h Furo em viga pela IA (`criar_furo_viga`, o mesmo crivo da consistência)
- [x] M.2i Cargas pela IA em tf (`aplicar_carga` em laje e viga, `criar_carga_pontual`; a leitura mostra as cargas)
- [x] M.2j Cobertura e reservatório pela IA (`criar_cobertura` com o telhado da NBR 6120, `criar_reservatorio` do catálogo; leitura em tf)
- [x] M.2k Sapata e bloco sobre estacas sob pilares pela IA (`criar_sapata`, `criar_bloco`, o domínio do lançamento)
- [x] M.2l Muro de arrimo e escada pela IA (`criar_muro`, `criar_escada`, o mesmo lançamento da planta)
- [x] M.2m Sapata corrida, viga alavanca, bloco livre e cortina pela IA (`criar_sapata_corrida`, `criar_viga_alavanca`, `criar_bloco` Livre, `criar_cortina`)
- [ ] M.2d Sobras do M.2: envelope de `redefinir_detalhes` (ID do detalhe na biblioteca), latência medida no Predator
  (meta 100 ms do ADR)
  - [x] M.2d1 `capturar_tela` (PNG da janela, da planta do modelador ou do 3D como o engenheiro vê, pela borda Qt)
  - [x] M.2d2 `redefinir_detalhes` pelo ID do detalhe na biblioteca do escritório e `listar_detalhes_tipicos` (P.2c
    pela IA, envelope do ADR-0008)
  - [x] M.2d3 Latência medida no Predator (meta 100 ms do ADR)

- [ ] M.3 Processamento e resultados pela IA (PLANEJAMENTO 10.1, depois do G04; D-870)
  - [x] M.3a Sem tela: `processar` (global pelos motores validados, sem detalhamento, sem mexer no modelo) e
    `resultados_processamento` (resumo por elemento, desatualizado pelas assinaturas do plano); categoria
    Processamento no catálogo; com tela, recusado até o M.3b
  - [x] M.3b Com tela: `processar` pela janela de andamento (fora da linha da interface, Cancelar), resultados para a
    Central pelo mesmo caminho do Processar; cada ferramenta da IA na barra de estado e na «Atividade da IA» do painel
  - [x] M.3c Resultados por elemento: `tabela_resultados` (vigas, pilares, sapatas, blocos) e `resultado_elemento`,
    as mesmas linhas das telas «Resultados de …» (armadura, esforços de cálculo, verificações), forças em tf
- [ ] M.4 Documentação pela IA (liberada antes do G11A pelo Eng. Rodrigo em 28/11/2026, revendo a D-08): detalhar elementos,
  listar e emitir folhas (DXF e PDF)
  - [x] M.4a `listar_detalhes`, `listar_folhas` e `detalhar_elementos` (o «Detalhar elementos» pelo mesmo crivo, com
    a armação do último `processar` quando o modelo não mudou; folha emitida não é refeita, D-871)
  - [x] M.4b `emitir_folhas` (DXF e PDF, revisão nova): com tela, a janela Emitir abre com o pedido e o engenheiro
    emite; sem tela, só no nível Execução, em pasta nova ou vazia (D-872)

## Fase N — Objetos de volumetria (PLANEJAMENTO 15.4, pedido de 10/11/2026)
Sólidos 3D sem caráter estrutural, só de volumetria, para o IFC e a compatibilização. Fora da análise, das cargas, do
dimensionamento e dos quantitativos estruturais.
- [x] N.1 Domínio: `ObjetoVolumetria` (caixa, cilindro, cone, extrusão de contorno, revolução), com pavimento, cota de base, material de aparência, classe IFC e atributos; comandos de domínio criar, alterar e apagar com nome estável; arquivo de projeto; teste de volume e caixa envolvente com oráculo à mão
- [x] N.2 Interface: grupo Volumetria na aba Modelo (ou BIM), criação pela planta e pelo 3D com prévia, árvore, painel Propriedades, 3D e projeção tracejada na planta (Estilos da planta); captura
  (12/11/2026: feito pela planta, com prévia na planta e no 3D; a criação por clique no 3D veio no N.2b)
- [x] N.2b Criação dos sólidos de volumetria por clique no 3D (ponto na face com captura), com prévia no 3D
- [x] N.3 Transformar: mover, copiar, espelhar, girar e escalar sólidos de volumetria, com prévia, capturas e desfazer
- [x] N.2c Extrusão ao longo de caminho (varredura, PLANEJAMENTO 15.4): seção (u, v) andando por uma polilinha em
  planta, juntas em meia-esquadria, volume exato, malha, projeção, transformações, arquivo e painel; D-106 (12/11/2026:
  domínio e painel; o comando de clique do caminho na planta e no 3D vem com o N.4c, depois do P.1)
- [ ] N.4 Objetos paramétricos: composição de partes com parâmetros (seção, extrusão, chanfro), transformação e replicação; biblioteca do projeto e do escritório; inserção por ponto (dividido em N.4a a N.4d abaixo, com o N.4c em N.4c1 a N.4c3; fecha com eles; falta só a biblioteca dentro do projeto, que espera a resposta da D-105)
- [x] N.4a Domínio dos objetos paramétricos: definição com parâmetros e partes (caixa, cilindro, cone, revolução, seção
  retangular com chanfro, I, T e L extrudada na vertical), expressões seguras, replicação em até duas direções, inserção
  pelo comando `inserir_parametrico` (um desfazer, sólidos ligados por `grupo`), JSON; D-104
- [x] N.4b Biblioteca de objetos paramétricos do projeto (no arquivo) e do escritório (pasta configurável), com
  importar e exportar JSON e alguns objetos de exemplo (12/11/2026: arquivo da biblioteca, edição, importação e quatro
  exemplos; a biblioteca guardada dentro do projeto aguarda a D-105)
- [x] N.4d Varredura como parte dos objetos paramétricos: caminho em expressões, seção padrão (retangular, I, T, L) ou
  livre (u; v); JSON e biblioteca aceitam arquivos de antes; D-107 (12/11/2026)
- [x] N.4c Tela dos paramétricos: editor da definição, escolha na biblioteca e inserção por ponto na planta e no 3D com
  prévia; mover, girar e apagar o grupo junto (depois do P.1, que mexe na planta; fecha com o N.4c1 a N.4c3)
- [x] N.4c1 Extrusão ao longo de caminho por cliques na planta e no 3D (pontos do caminho e Enter, seção padrão
  20 × 20 cm que muda no painel), botão Caminho na aba Volumetria; D-108 (12/11/2026)
- [x] N.4c2 Inserir objeto paramétrico: escolher na biblioteca (exemplos e arquivo do escritório), valores dos
  parâmetros, ponto e ângulo na planta e no 3D com prévia, pelo `inserir_parametrico` (12/11/2026: botão Paramétrico
  na aba Volumetria, janela com importar; D-109)
- [x] N.4c3 Editor da definição (parâmetros e partes) e o grupo junto: selecionar, mover, girar e apagar
  (12/11/2026: editor na janela dos paramétricos com Novo, Editar e Apagar; Selecionar grupo e Desagrupar na aba
  Volumetria, e a cópia do grupo vira grupo novo; D-110)
- [ ] N.5 Operações booleanas (união, diferença, interseção), depois do ADR do kernel geométrico (G03)
- [ ] N.6 Exportação IFC dos objetos de volumetria (classe, andar, Pset de atributos, geometria exata), depois do ADR do perfil IFC (G03); validação com IfcOpenShell e visualizador independente

## Fase P — Editor gráfico e de armaduras (ADR-0007, PLANEJAMENTO 11.5, pedido de 12/11/2026)
Um núcleo 2D com aplicações, ferro inteligente como dado do modelo, 3D com interferências e o estilo de detalhamento
dos apps da família como referência de aceite. Só DXF até o ADR da biblioteca DWG (G03). Textos de ferro em Romans.
- [x] P.0 [validação] Aceite do ADR-0007 pelo Eng. Rodrigo (decisões 1 a 5 respondidas em 12/11/2026 00h30). VALIDADO por Eng. Rodrigo em 12/11/2026 (01h00)
- [x] P.1 Núcleo 2D separado da planta: documento de desenho (tipo, escala, níveis, objetos), vista, snaps, seleção,
  comandos genéricos, grips, desfazer, estilos e modo de plotagem num pacote próprio; a planta de fôrmas passa a ser a
  primeira aplicação, sem mudar comportamento (suíte da Fase J verde)
  - [x] P.1a Documento de desenho no domínio (`estructo/desenho/documento.py`: tipo que escolhe a tabela de camadas,
    escala, níveis com visibilidade e trava, objetos com primitiva ou anotação, gravação estrita, detalhe típico de ida
    e volta; D-134) e vista base do núcleo (`estructo_ui/desenho2d`: zoom no cursor, arrasto, Enquadrar, escala 1:N,
    fator das anotações, grade e eixos da origem), de que a planta passa a herdar
  - [x] P.1b Seleção no núcleo (`estructo_ui/desenho2d/selecao.py`): clique com raio, caixa de janela e de cruzamento
    (traço aberto conta como traço), pintura da caixa e do brilho; a planta escolhe o que cada item seleciona e mantém
    o filtro por tipo e as regras do brilho dos elementos
  - [x] P.1c Capturas no núcleo (`estructo_ui/desenho2d/captura.py`): snaps com linhas adquiridas, ortogonal, sistema
    local, entrada digitada (distância, x;y, #x;y, r<ângulo) na unidade da tela e com a coordenada compartilhada,
    leitura DIST/DX/DY/ANG; as referências e os casos de cada comando ficam na planta
  - [x] P.1d Comandos genéricos no núcleo (linha, mover, copiar, espelhar, rodar, escalar, estender), grips e linhas
    temporárias, com o desfazer sobre o documento
    - [x] P.1d1 Comandos do documento sem Qt (`estructo/desenho/comandos_documento.py`): criar, apagar, mover,
      copiar, espelhar, rodar, escalar, estender, mover vértice e trocar de nível, como diferenças com desfazer e
      refazer (`HistoricoDocumento`); só nível visível e não travado
    - [x] P.1d2 Grips (`estructo_ui/desenho2d/grips.py`: desenho, clique com folga, o mais perto no modelo, brilho) e
      linhas temporárias (`temporarias.py`: linhas e formas de construção com snap, somem no zoom) no núcleo da vista;
      a planta escolhe quais grips mostra e o que cada um move
    - [x] P.1d3 Vista do documento: desenha as primitivas e anotações do `DocumentoDesenho` por nível e executa os
      comandos da P.1d1 (com grips de vértice e linhas temporárias) pelo histórico do documento
      (`estructo_ui/desenho2d/documento_vista.py`; anotações em prévia simples até a P.1e)
  - [x] P.1e Anotações, cotas, hachuras, estilos e plotagem (penas) no núcleo; a planta como aplicação; medida de
    desempenho com 16 mil traços (condição de revisão do ADR-0007: até 100 ms por edição)
    - [x] P.1e1 Anotações no núcleo (`estructo_ui/desenho2d/anotacoes.py`): texto, nível, inclinação, nota, título,
      hachura, nuvem, chamada, tag e cotas com o mesmo desenho da planta; a vista do documento passa a usá-lo
    - [x] P.1e2 Estilos e plotagem (penas por nível) no núcleo (`estructo_ui/desenho2d/estilos.py`): esquema, três
      estados, cor ACI na tela e pena impressa nas fôrmas; a planta herda e a vista do documento desenha cada objeto
      com a pena do nível (Ctrl+P); níveis do documento de 1 a 255 (D-136)
    - [x] P.1e3 Medida de desempenho com 16 mil traços (até 100 ms por edição; condição de revisão do ADR-0007)
- [x] P.2 Editor de detalhes típicos: abrir um detalhe da biblioteca no editor, editar com as ferramentas da planta,
  salvar e redefinir os já inseridos (opcional, com prévia); separar uma folha inteira em vários detalhes
  - [x] P.2a Ferramentas de desenho e edição do documento (`estructo/desenho/ferramentas_documento.py`, sem Qt): Linha,
    Polilinha (C fecha), Retângulo, Círculo, Arco por 3 pontos, Texto, Mover, Copiar, Rodar, Espelhar e Escalar por
    cliques com snap; prévia elástica, U tira o ponto, Enter ou botão direito concluem, Esc cancela, volta ao Selecionar
  - [x] P.2b Janela do editor de detalhe: abre um detalhe da biblioteca no documento, barra de ferramentas, níveis e
    nível corrente, barra de comando com a dica; salvar de volta na biblioteca (com desfazer até salvar)
  - [x] P.2b2 Criar, renomear e apagar níveis no editor por comando de domínio com desfazer (D-137)
  - [x] P.2c Redefinir os detalhes já inseridos no projeto pelo comando de domínio (opcional, com prévia e desfazer)
  - [x] P.2d Separar uma folha DXF inteira em vários detalhes (agrupamento por proximidade, com prévia e nomes)
- [ ] P.3 Ferro inteligente (domínio com oráculo de comprimento e massa pela NBR 7480/6118): tipos reto, genérico,
  estribo retangular e genérico, grampo, corrido e variável; inserir, transformar linha em ferro, editar (janela e
  grips), faixas de distribuição associadas, renumerar com prévia, tabela de ferros e resumo de aço ligados e sempre
  atualizados, conferência contínua; textos de ferro em Romans
  - [x] P.3a Geometria da barra: pino mínimo (NBR 6118 9.4.2.3 e 9.4.6.1), raio no eixo, comprimento por convenção
    (eixo, medidas externas, simples), massa (NBR 7480) e conferência de pino e trechos curtos (D-139)
  - [x] P.3b Tipos paramétricos: reto, genérico, estribo retangular e genérico, grampo, ganchos nas pontas (D-145)
  - [x] P.3c Faixas de distribuição associadas (quantidade pelo espaçamento), corrido e variável (D-141); a ligação
    da faixa ao ferro desenhado vem com a P.3d
  - [x] P.3d Inserir e editar o ferro no editor (janela e grips), com comando de domínio e desfazer
    - [x] P.3d1 Ferro como objeto do documento e do detalhe típico: dado, validação, gravação, caixa, transformações
      e `editar_ferro` pelos comandos com desfazer; aparece pelo eixo na vista e no detalhe inserido (D-142)
    - [x] P.3d2 Desenho do ferro: dobras com o raio, ganchos, faixa com marcadores e o texto da faixa, chamada
    - [x] P.3d3 Inserir pelo editor: reto, estribo e grampo por cliques, genérico pela polilinha; janela do ferro
    - [x] P.3d4 Grips do ferro (vértices, comprimento do trecho reto, pontas da faixa)
  - [x] P.3e Transformar linha em ferro
  - [x] P.3f Renumerar com prévia
  - [x] P.3g Tabela de ferros e resumo de aço ligados e sempre atualizados; conferência contínua; textos em Romans
    - [x] P.3g1 Tabela, resumo e conferência tirados dos ferros do documento; desenho das tabelas em Romans (D-146)
    - [x] P.3g2 Tabela de ferros e resumo de aço como objetos do documento, refeitos a cada mudança dos ferros (D-147)
    - [x] P.3g3 Conferência contínua no editor: lista de avisos que seleciona os ferros apontados
  - [x] P.3h Editor de armaduras 2D no detalhe do elemento (Eng. Rodrigo, 15/11/2026: «primeiro quero ver como vai
    ficar o editor de armadura em 2D»): a janela do detalhe do projeto (pilar, bloco, sapata...) ganha as barras do
    editor de detalhe típico (níveis, desenho e edição, ferros, conferência ao lado), num módulo só
    (`estructo_ui/folha/edicao_documento.py`); OK grava objetos e níveis num comando que passa o detalhe a «editado»;
    Cancelar com mudança pergunta. Pendente: escala local das vistas ampliadas na conferência (D-390)
  - [x] P.3i Ferro em vista ampliada e croqui esquemático (D-390): `Ferro.ampliacao` (desenho / real; a conferência e
    as verificações da barra medem o eixo dividido por ela) e `Ferro.esquematico` (forma só de desenho, o C é o da
    aplicação e não se mede); o estribo rebatido e o grampo do pilar (1:25 em 1:50, modelo da 011) usam os dois
- [ ] P.4 [validação] Ferros em 3D e interferências (G03A): barra 3D com diâmetro envolvente e raio de dobra, seleção
  2D e 3D ligada, colisão C1 a C5 (PLANEJAMENTO 12), nó viga–pilar, engarrafamento proposto em pilares e vigas,
  resolução assistida; CT-20 a CT-23 com colisões plantadas e versão limpa
  - [x] P.4a Núcleo: barra 3D com a curva exata (retos e arcos de raio no eixo), cápsulas com flecha de corda
    declarada, distância exata entre segmentos, índice espacial (BVH) e interpenetração C1 com o diâmetro
    envolvente e as exceções pelo papel (estribo × longitudinal, emenda e feixe declarados) (D-150)
  - [x] P.4b Hospedeiro (prisma de contorno qualquer; faces externas com os furos dos vizinhos) e classes C2
    espaçamento (NBR 6118 18.3.2.2 e 18.4.2.2), C3 cobrimento (nominal grave, envolvente alerta) e C5 fora do
    concreto (D-151)
  - [x] P.4c C4 concretagem (vão para o vibrador na camada de cima das vigas) e nó viga–pilar (negativos cruzando
    sobre o pilar, descida de cada viga e perda em d, prioridade proposta) (D-152)
  - [x] P.4d Proposta de resolução por situação (deslocar, recuar, encurtar, descer negativos), aplicada como comando
    com desfazer e nova verificação; sessão do menu de avisos com filtro, recusar e lote explícito (a tela vai com a
    vista 3D no P.4e)
  - [ ] P.4e Barras na vista 3D VTK com seleção ligada ao 2D e "ir para colisão"
    - [x] P.4e1 Cena 3D das armaduras sem Qt (`colisao/cena.py`): tubo de cada barra pela curva exata, hospedeiro
      translúcido, marcador por aviso na cor da severidade, câmera e caixa de corte do "ir para colisão", ferros do
      documento postos num plano e a proposta aceita de volta como comando do documento
    - [x] P.4e2 Janela "Ferros em 3D" com o menu de avisos (filtro por classe e elemento, proposta, aceitar, recusar,
      desfazer, ir para colisão) e a seleção ligada ao editor do documento (botão no editor; a proposta aceita entra
      no desfazer do editor)
    - [ ] P.4e3 Colocação 3D por aplicação: cada vista do detalhe (elevação e seções da viga e do pilar, planta da
      laje, sapata, bloco, muro) no seu plano, com a repetição pela faixa, e o hospedeiro do elemento; abrir os ferros
      em 3D do elemento a partir da árvore e da planta; ainda do 12.4/12.5: antes/depois da proposta em 2D e 3D,
      filtro por pavimento, marcador do aviso na vista 2D e contagem por elemento no inspector
      - [x] P.4e3a Sapata (`colisao/colocacao.py`): as barras de cada posição no lugar real, com as camadas, as
        pernas e os estribos, o concreto e a malha amarrada como contato esperado; ligação ao 2D pela marca; a proposta
        de um desenho de aplicação é recusada (corrige-se nos dados, D-153). Cobrimento exato na ponta plana e na
        dobra (D-382)
      - [x] P.4e3b Viga alavanca com a sapata de divisa e a do P2 (`colocacao.barras_alavanca`), barra de canto
        assentada na dobra do estribo; o detector acusa os conflitos do detalhe da aplicação (D-383)
      - [x] P.4e3b2 Adotar as recomendações da D-383 na alavanca (pontas da viga, perna do topo, viga apoiada na malha)
      - [x] P.4e3b3 Bloco sobre estacas, comum e de uma estaca (`colocacao.barras_bloco`, pelo contrato dos Blocos:
        `aplicacao["dados"]` e `["pecas"]`); o detector acusa os conflitos do detalhe do bloco comum (D-384)
      - [x] P.4e3b4 Bloco comum: o 3D com a opção `folgas_3d` da frente Blocos (as recomendações da D-384, que aguarda
        resposta): distribuição, canto na dobra da pele, faixas nos vãos da malha; sobra o C2 das pernas no canto
      - [x] P.4e3c Muro de arrimo (fuste, base e dente, por trecho; `colocacao.barras_muro`); o detector acusa os
        conflitos do detalhe (D-386)
      - [x] P.4e3c2 Adotar as recomendações da D-386 no detalhe do muro, com o modo do MuroCalc preservado
      - [x] P.4e3c3 Verticais do muro no espaçamento do U de cima com meio passo (D-387)
      - [x] P.4e3d Pilar da prancha de pilares em 3D (`colocacao.barras_pilar`, dados da armação no documento):
        lances, arranque, estribos e grampos; o detector acusa as emendas no mesmo eixo (D-388)
      - [x] P.4e3d3 Pilar: o engarrafamento da armação (U.13e3b) no 3D, com os estribos a mais na dobra
      - [x] P.4e3d4 Pilar circular (U.13e3c1) no 3D: barras no círculo, estribo e concreto poligonais (D-388)
      - [x] P.4e3d5 Engarrafamento no 3D com o encosto do U.13e3b2a (contato declarado; conflito por fora, D-388)
      - [x] P.4e3d6 3D do encosto dentro do estribo (U.13e3b2d) e da bitola de canto diferente (U.13e3d)
      - [ ] P.4e3d2 Viga (elevação e seções) e laje (planta), quando os detalhes deles vierem da aplicação
        - [x] P.4e3d2a Viga CA no 3D pelo detalhe 2D (`colisao.viga_3d`, guardado no documento) e a passiva junto da
          protendida; ferro realista (`colisao.realista`: estribo com ganchos de 135° e defasagem, engarrafamento 1:6)
          também em sapata, alavanca e muro; janela com modos, cor real ou por bitola com legenda, ocultar e
          transparência, seções, elevação, caixa de vista e luz realista (D-550). Aguarda o ok visual
        - [x] P.4e3d2b Pilar e bloco com o estribo realista: ganchos de 135°, defasagem só no fim do lado que fecha,
          pino pela barra de canto, gancho no canto livre e abraço da barra que encosta na de canto (D-551, opção A).
          Aguarda o ok visual
        - [x] P.4e3d2c Lajes maciças (positiva e negativa) e estaca do FundaCalc no 3D realista (D-552). Aguarda o ok
          visual
        - [x] P.4e3d2d Lajes treliçadas (vigotas, adicional, tela) e nervuradas (barras por nervura, tela de mesa) no
          3D, com capa, nervuras e enchimentos (D-553). Aguarda o ok visual
        - [ ] P.4e3d2e Escada, cortina e grampos/dobradas/furos da viga
          - [x] P.4e3d2e1 Escada lisa no 3D (lance e apoios do corte A-A numa peça, armação da rotina D-541; D-554).
            Aguarda o ok visual
          - [x] P.4e3d2e2 Escadas plissada, espinha de peixe e em balanço (D-554 itens 8 a 15). Aguarda o ok visual
          - [x] P.4e3d2e3 Viga: grampos, barras dobradas e furos (D-554 itens 16 a 20)
          - [ ] P.4e3d2e4 Cortina (falta o detalhe de armadura da cortina no editor)
  - [x] P.4f Engarrafamento proposto nas emendas de pilares (`propostas._engarrafar`): a barra de baixo desvia 1:6
    para dentro e encosta na de cima, emenda por contato declarada (D-389)
  - [ ] P.4f2 Engarrafamento nas emendas e nós de vigas, quando o detalhe da viga vier da aplicação (P.4e3d2)
  - [ ] P.4g [validação] CT-20 e CT-22 com colisões plantadas e versão limpa: AGUARDA VALIDAÇÃO do G03A
- [x] P.5 DXF: exportação por níveis (F.5) com a identidade do ferro em XDATA e reabertura com os ferros; DXF de fora
  como desenho simples
  - [x] P.5a Exportar o documento por níveis (camada pela tabela de conversão ou N<nível>, cor = número), em cm, textos
    do ferro em Romans, identidade de cada objeto em XDATA e cabeçalho em XRECORD; botão no editor (D-148)
  - [x] P.5b Reabrir: objetos do Estructo pelo XDATA, o resto como desenho simples num nível por camada; a janela
    Detalhes típicos reabre o DXF do editor com os ferros
- [ ] P.6 Aplicações da família e por elemento, cada uma com o DXF do app como referência (dados sintéticos,
  tolerância aprovada antes): P.6a sapata e viga alavanca (SapataCalc), P.6b estaca e bloco (FundaCalc), P.6c muro
  de arrimo e cortina (MuroCalc), P.6d punção (CalcPunc), P.6e viga e protensão (VigaCalc), P.6f pilar (pranchas de
  pilares do escritório, D-231); formulário e desenho sobre os mesmos dados, verificação quando houver esforços (G04T/G10A)
  - [x] P.6a1 Sapata: dados da forma e arranjo das malhas; posições com as regras do SapataCalc (trechos para cima
    em cm, 2ª camada com perna menor de um ø, folga das dobras, espaçamento para baixo em 0,5 cm, avisos)
  - [x] P.6a2a Sapata no documento: planta com a barra representativa e a faixa, croquis como ferros (um por
    posição, faixa com a quantidade da aplicação), tabela e resumo sem perdas, notas e título (D-153)
  - [x] P.6a2b Cortes A-A e B-B (barras em U e em ponto, toco do pilar, magro), cotas da planta e dos cortes, marcas
    de corte; croquis no arranjo final (B-B à direita, A-A embaixo)
  - [x] P.6a3a Dados da aplicação no documento (`DocumentoDesenho.aplicacao`) e comando `sapata_desenho.refazer`
    (troca só os objetos gerados, escala e níveis junto, com desfazer)
  - [x] P.6a3b Janela da sapata: formulário que refaz o documento a cada campo, desfazer/refazer, salvar e abrir,
    exportar DXF; Armaduras › Editor › Sapata
  - [x] P.6a4a Faixas transversais sob os pilares (sapata associada): posição por pilar, validação e desenho
  - [x] P.6a4b Formulário com vários pilares, cada um com a sua faixa; contorno não retangular mantido
  - [x] P.6a4c Sapata associada: malha só fora das faixas (posições dadas) e malha no topo plano da plataforma
  - [x] P.6a4d1 Estribos da sapata (malha única nos pares de ramos do dimensionamento)
  - [x] P.6a4d2a Viga alavanca: posições da viga e da sapata de divisa (SapataCalc armacao_viga)
  - [x] P.6a4d2b Viga alavanca: documento de desenho (planta, viga, seção, sapata 1, sapata 2 e tabela)
  - [x] P.6a4d2c Viga alavanca: janela e entrada no ribbon
  - [x] P.6a5 [validação] Caso comparativo com o DXF do SapataCalc nas tolerâncias aceitas (D-149)
    - [x] P.6a5a Comparação automática DXF do Estructo × DXF do app (`comparar_dxf`) e caso S1 do SapataCalc
    - [x] P.6a5b Decisões da D-157 (croqui de cantos vivos pela face externa) e caso S1 nas tolerâncias aceitas
  - [x] P.6c0 [validação] Referência do MuroCalc (`docs/desenho/REFERENCIA-MUROCALC.md`, D-158). VALIDADO por Eng.
    Rodrigo em 13/11/2026 (23h11 de 12/11 em Cuiabá): opção A (por arranjo), com o muro como elemento do modelador no padrão do
    Estructo: lançado como uma viga, seção configurável, vista 3D e anotações. A parte "por arranjo" foi substituída em
    13/11/2026 pela D-270: a armadura não é definida no modelador; sai do dimensionamento no processamento (P.6c8)
  - [x] P.6c1 Muro no domínio: elemento `Muro` da planta (linha de lançamento como a viga, lado do aterro, seção em L
    configurável: L-INT/L-EXT, fuste reto ou trapezoidal, base com ponta e talão, dente opcional; desnível do topo;
    arranjo das armaduras), arquivo, validação, comandos e desfazer, sólidos 3D e volume (oráculo à mão)
  - [x] P.6c2 Lançamento: ferramenta Muro na planta (como a viga), desenho em planta, propriedades com a seção
    configurável e o esquema, título e anotações; captura
  - [x] P.6c3 Posições do muro pelas regras do MuroCalc a partir do muro e do arranjo (oráculo: exemplo `lint` do app)
  - [x] P.6c4 Documento do muro: seção transversal (barras, pontos, rótulos em leque, cotas, níveis), fichas, tabela e
    resumo
  - [x] P.6c3a Arranjo sai do modelador e vem do dimensionamento (D-270)
  - [x] P.6c3b Opção «Integrado ao pórtico» (sim/não, padrão Sim) no muro e no painel (decisão de 13/11/2026, D-270)
  - [x] P.6c7 Dados de solo e empuxo no muro (aterro: γ, φ, c; sobrecarga q; nível d'água; solo de fundação e tensão
    admissível; Rankine ou Coulomb), no modelador e no painel
    O empuxo é caso permanente e a sobrecarga caso variável, próprios, montados pela Análise (S.7c, D-193).
  - [x] P.6c7b Etapas construtivas do muro (D-193 item 5, S.7g da Análise): `EtapaMuro` (nome, travado pela laje,
    altura do aterro, sobrecarga, NA, situação; None herda da anterior) em `Muro.etapas` (vazia = etapa única
    travada), `etapas_efetivas`, validação, arquivo e tabela "Etapas…" no painel com desfazer
  - [x] P.6c7c γsat padrão como critério (D-271)
  - [x] P.6c7d (pedido de 13/11/2026 11h59) Níveis do muro vinculados aos pavimentos: tipo comum `NivelVinculado`
    (pavimento, desnível) e `cota()` em `estructo/modelo/niveis.py`; `Muro.nivel_topo` e `Muro.nivel_base` (fundo da
    base, sem o dente) com `dfs` e `altura` derivados e vivos (`sincronizar_niveis` nos comandos do elemento, no
    desfazer/refazer, nos Dados do edifício e na abertura); exceção H.3 por ocorrência quando o derivado varia; grupo
    Níveis no painel com as cotas só leitura; D-272 (alvo repetido visto de pavimento único)
  - [ ] P.6c8 Dimensionamento do muro no processamento (motor do MuroCalc: empuxo, estabilidade, flexão das partes do L
    pela NBR 6118; As por face → arranjo pelas bitolas disponíveis do critério bitolas_disponiveis), com oráculo do
    MuroCalc/livro; acrescenta os dados que o P.6c7 não modela (inclinação do aterro β, solo à frente e passivo,
    camadas) e a regra de σadm e φ' da fundação ausentes; no isolado, fuste em balanço em toda etapa (o travamento
    pela laje só vale no integrado). Vale para o muro não integrado (isolado, sem afetar o pórtico) e é a base do integrado
    - [x] P.6c8a Estabilidade do muro lançado (tombamento, deslizamento, e/B e tensão na base) por etapa, pelo motor do
      MuroCalc copiado em `estructo/fundacoes/muros/motor` com os testes dele; FS e e/B nos critérios; D-279 (drenagem)
    - [x] P.6c8b Flexão e cortante do fuste, da ponta e do talão (NBR 6118) e As por face → arranjo pelas bitolas do
      critério `bitolas_disponiveis`, com o motor do MuroCalc (esforcos, armadura, dimensionamento)
    - [x] P.6c8c Dados que o P.6c7 não modela: inclinação do aterro β, solo à frente e passivo e drenagem (D-279)
    - [x] P.6c8c2 Camadas do aterro no muro (tabela no painel; o motor já as aceita, `soil.layers` do MuroCalc)
    - [x] P.6c8d Janela "Calcular muro", avisos na Central e o arranjo levado ao detalhamento do muro (P.6c3/P.6c4)
      - [x] P.6c8d1 Janela "Calcular muro" (Geotecnia › Contenções) e avisos MUR-01 a MUR-10 da Central
      - [x] P.6c8d2 O arranjo do cálculo levado aos dados do detalhamento (`aplicacoes.do_modelo.dados_do_muro`)
  - [ ] P.6c9 Muro integrado no modelo global (D-270), com a frente de Análise: o muro entra no pórtico e na grelha
    (ligação muro-estrutura por ADR) e recebe os esforços de vigas, pilares e lajes apoiados nele; o dimensionamento
    soma esses esforços ao empuxo
    - [x] P.6c9a Esforços do muro integrado (S.7e, por combinação) no formato do motor do MuroCalc: fuste nas seções
      do motor (envoltória ao longo do muro, interpolada entre as fileiras), ponta e talão nas faces do fuste, as duas
      faces tracionadas; o corte de barras com o M(y) do modelo global; `dimensionar_trecho` com esses esforços
    - [x] P.6c9b Dimensionamento do muro integrado pelo modelo global (`dimensionar_muro` com a origem dos esforços,
      envoltória das etapas do S.7g) e a estabilidade do S.7f na janela "Calcular muro" e na Central
      - [x] P.6c9b1 `dimensionar_muro(..., esforcos_globais)`: armadura automática e verificações do motor com os
        esforços do pórtico global e das etapas (`integrado.esforcos_globais_do_muro`, combinações do gerador)
      - [x] P.6c9b2 Janela "Calcular muro" e Central com o muro integrado: origem dos esforços, estabilidade do S.7f
        por combinação e o arranjo do global no detalhamento
    - [x] P.6c9c Muro não integrado: as cargas das peças apoiadas (S.7e2, `cargas_no_muro_isolado`) no cálculo isolado
      (carga no topo do fuste: N, H e M por metro, na estabilidade e no dimensionamento)
      - [x] P.6c9c1 Cargas por metro no topo do muro isolado, por caso (`fundacoes.muros.cargas_topo`): média para a
        estabilidade e pico com espraiamento a 45° para a estrutura, com o momento de excentricidade (D-381)
      - [x] P.6c9c2 Motor: carga no topo do fuste na estabilidade (N e M por grupo, permanente e variável)
      - [x] P.6c9c3 Motor: carga no topo no fuste e na base (esforços e dimensionamento) e na Central
  - [x] P.6c5 Aplicação Muro no editor, aberta pelo muro escolhido (Armaduras › Editor › Muro), com reconciliação quando
    - [ ] P.6c9d Fuste do muro não integrado com tração das peças apoiadas no topo (N < 0): flexotração em vez do
      aviso do P.6c9c3; limitar as combinações por família de carga no topo (2^n casos na base e na σ)
    o modelo muda; ao editar à mão o eixo de um ferro do muro, zerar o `Ferro.comprimento_cm` declarado; avisar no
    muro (ou tirar da escolha) a bitola Ø5, que o desenho recusa; desafogar leques e cotas na zona da base (revisão do P.6c4).
    Depende do P.6c8 (e do P.6c9 no muro integrado): o arranjo do documento é o resultado do dimensionamento (D-270), não um dado do usuário
    - [x] P.6c5a Armaduras › Editor › Muro com o muro escolhido: o detalhe com o arranjo do cálculo (calcula na hora se
      preciso) e a situação do cálculo no título e no painel
    - [x] P.6c5b Reconciliação: detalhe gravado desatualizado quando o muro, o arranjo ou os materiais mudam, com o que
      mudou e "Atualizar do modelo" (o desenhado à mão fica)
    - [x] P.6c5c Ferro do muro editado à mão zera o `Ferro.comprimento_cm`; Ø5 no muro; desafogar leques e cotas na base
  - [ ] P.6c6 [validação] Caso comparativo com o DXF do MuroCalc nas tolerâncias aceitas
  - [x] P.6d0 [validação] Referência do CalcPunc (`docs/desenho/REFERENCIA-CALCPUNC.md`, D-159). VALIDADO por Eng.
    Rodrigo em 13/11/2026 (23h12 de 12/11 em Cuiabá): opção A (por arranjo), como um módulo do editor de armaduras de lajes
    (Fase L, L.8)
  - [x] P.6d1 Punção: dados, arranjo e posições pelas regras do CalcPunc (oráculos: memoriais de referência do app).
    22/11/2026: motor do CalcPunc inteiro trazido (cálculo e detalhamento) e pilar sob laje lisa pela grelha (D-490)
  - [x] P.6d2 Documento da punção: planta, cotas, chamadas, croquis, tabela, resumo e notas (22/11/2026: o desenho do
    CalcPunc importado; tabela pela folha; «Detalhar elementos» e prancha)
  - [x] P.6d3 Módulo de punção no editor de armaduras de lajes (L.8), aberto pelo pilar sob a laje
    28/11/2026: «Punção no pilar» no editor de armaduras de lajes (janela de resumo), PR #745; ok visual em 28/11/2026
  - [x] P.6d4 [validação] Caso comparativo com o DXF do CalcPunc nas tolerâncias aceitas. VALIDADO por Eng. Rodrigo
    em 29/11/2026 (10h33 em Cuiabá): tolerâncias da família (D-149), D-494
    - [x] P.6d4a Comparação automática com o CalcPunc original (entrada, resultado, memorial, detalhamento e DXF) em
      12 casos (`tests/test_puncao_comparativo_calcpunc.py`, `docs/validacao/casos/P6D4-PUNCAO-CALCPUNC.md`).
      29/11/2026, PR #792
  - [x] P.6d2b Duas lajes de h diferentes no pilar: punção pela menor h (D-490, revisão). 28/11/2026, PR #745
  - [x] P.6d5 Pilar com viga chegando (regra D43/D54/D55 do CalcPunc) e FSd da laje sem o cortante das vigas no nó
    (D-491). 28/11/2026 no PR #745 (commits rotulados «P.6d4»/«P.6d4b» por engano de numeração); ok visual em 28/11/2026
  - [x] P.6d6 Pilar em L do modelo pelo L do CalcPunc (D29). 28/11/2026, PR #745; ok visual em 28/11/2026
  - [x] P.6d7 Pilar girado no sistema dele (D-492). 28/11/2026, PR #745; ok visual em 28/11/2026
  - [x] P.6d8 Pilares em U e em T pelo polígono circunscrito (D-493). 28/11/2026, PR #759; ok visual do Eng. Rodrigo
    em 28/11/2026 16h30 (Cuiabá)
  - [x] P.6d9 Memória de punção no formato do memorial (`puncao/memoria_puncao.py`). 28/11/2026, PR #745
  - [x] P.6e0 [validação] Referência do VigaCalc e proposta das frentes de vigas (`docs/vigas/PROPOSTA-VIGAS.md`,
    D-280 a D-285): Fase V (concreto armado, G10V) e Fase W (protendidas, módulo de protensão, G13) separadas, aplicações
    «Viga» e «Viga protendida» abertas pelo duplo clique conforme `Viga.protendida`, sem a montagem de pranchas do app
    (pranchas do P.7, DOC-15 a DOC-23). VALIDADO por Eng. Rodrigo em 13/11/2026 (03h59 UTC): recomendações
    da D-280 a D-284 aceitas; o trabalho segue nas Fases V e W
- [ ] P.6g (pedido de 12/11/2026 09h42) Aplicação Escadas: menu próprio de detalhamento e ajuste da armadura das
  escadas do modelo, aberto pela escada escolhida (tipo, degraus de concreto e camadas do K.9b4/K.9b5); armação proposta
  por tipo (lisa, plissada, espinha de peixe, em balanço), corte longitudinal, planta e tabela; ajustes manuais com
  reconciliação quando o modelo muda (como a L.8); verificação só com esforços validados (G04, K.9d)
  - [x] P.6g0 [validação] Referência (`docs/desenho/REFERENCIA-ESCADAS.md`, D-266). VALIDADO por Eng. Rodrigo em
    13/11/2026: a lisa primeiro, por arranjo, com a prancha de escada do escritório como referência
  - [x] P.6g1 Escada lisa: arranjo e posições a partir da geometria do modelo (oráculo: lance conferido à mão; D-352)
  - [x] P.6g2 Documento: planta com cortes e sentido, cortes longitudinais com as barras rebatidas, chamadas, tabela
    e resumo, como a prancha do escritório (folha «Det. armadura das escadas» no edifício-modelo; D-352)
  - [x] P.6g3 Aplicação Escada no editor, aberta pela escada escolhida, com reconciliação quando o modelo muda
    (Armaduras › Editor › Aplicações › Escada; `aplicacoes/escada_aplicacao.py`, `estructo_ui/janelas/escada.py`): arranjo
    editável (bitolas, espaçamentos, fração da negativa) com desfazer, «Atualizar do modelo» mantendo o arranjo e o
    desenhado à mão (D-153); a prancha de escadas sai pela aplicação (detalhe reconciliável); captura
    `docs/capturas/P.6g3-aplicacao-escada.png`
  - [x] P.6g3a Apoios da escada no corte A-A (pedido do Eng. Rodrigo, 15/11/2026): viga, pilar e laje das pontas em
    `aplicacoes/escada_apoios.py`, unidos e sem o perfil do lance, com o nome da viga e do pilar; as lajes do piso de
    cada ponta que continuam para fora; o fundo do lance ligado ao fundo da laje de chegada; os apoios entram na
    reconciliação; as N2 em cima do gabarito, com os ganchos para baixo (D-354)
  - [ ] P.6g4 Plissada, espinha de peixe e balanço, quando houver referência
  - [ ] P.6g5 [validação] Comparação com a prancha do escritório nas tolerâncias da D-149
- [x] P.6h (pedido de 13/11/2026 12h00) Cortina de estacas como elemento novo, com o motor `murocalc/cortina` do
  MuroCalc (só leitura); nível do topo e da escavação vinculados aos pavimentos pelo `NivelVinculado` do P.6c7d
  - [x] P.6h1 Domínio e lançamento: linha como o muro; tipologia espaçada, justaposta ou secante; diâmetro;
    espaçamento; nível do topo e nível da escavação por `NivelVinculado`; integrado ao pórtico sim/não; empuxo pelo
    `empuxo_efetivo`
  - [x] P.6h2 Dimensionamento: a ficha e a armadura saem do motor (cópia fiel do MuroCalc 1.2.0 em
    `fundacoes/cortinas/motor/`, 1.159 testes do app) e aparecem na janela «Calcular muro» com a cortina selecionada,
    só leitura; critérios «Cortinas de estacas» na Central; oráculo Murthy (2003) Ex. 20.1; D-600
  - [x] P.6h3 Detalhamento e desenho: corte típico, estacas pelo FundaCalc e viga de coroamento pelo detalhador de
    vigas (pedido de 27/11/2026); «Detalhar elementos» e global (grupo fundações); editor, verificada, folha e emissão
  - [x] P.6h3b Detalhes típicos e método executivo «exatamente como no modelo» do escritório (pedido de 27/11/2026):
    detalhe típico paramétrico na biblioteca do escritório (`desenho.tipico_parametrico`, `tools/tipico_de_dxf.py`),
    campos e tabela de trechos pela cortina (`aplicacoes.cortina_tipicos`); folha de continuação A0 quando o desenho
    não cabe; D-601
  - [x] P.6h4 [validação] Comparação com o MuroCalc: 6 casos (espaçada, justaposta, Coulomb, coesão, NA, dois trechos)
    iguais ao app em 91 de 91 valores (`tests/test_cortina_p6h4.py`, `tools/comparar_cortina_murocalc.py`); aceita pelo
    Eng. Rodrigo em 27/11/2026
- [x] P.6h5 Cortina secante (D-600: a fatia 1 recusava): primária e secundária (D e Dp) pelo motor do app, igual ao
  MuroCalc em 2 casos (`tests/test_cortina_p6h5.py`); detalhe só das secundárias (armadas), primárias sem armadura no
  corte típico; típicos com «SECANTES»
- [x] P.6h6 Cortina com as camadas da sondagem (D-600 hipótese 3; D-683: correlações do NSPT do MuroCalc, argila
  com o empuxo da cortina, furo mais próximo ou escolhido, NA da cortina senão o do furo)
- [x] P.6h7 Cortina integrada ao pórtico (D-600: hoje calculada isolada com aviso) e travada pelas lajes dos subsolos
  - [x] P.6h7a Travada pelas lajes dos subsolos (fases do app: balanço até o fundo, depois lajes rígidas em repouso; D-684)
  - [x] P.6h7b Reações das lajes no pórtico como carga horizontal (caso Empuxo; estacas fora do pórtico, decisão de
    28/11/2026; repartição na planta D-685)
- [x] P.6h8 Cortina atirantada (linhas de tirantes do app)
  - [x] P.6h8a Linhas de tirantes na cortina (tabela no painel), fases automáticas pela folga do critério e cálculo pelo
    motor do app com as verificações dos tirantes (D-686; igual ao MuroCalc, caso C11)
  - [x] P.6h8b Tirantes na escavação e lajes dos subsolos na fase final (D-686 a, D-688)
  - [x] P.6h8c Tirantes no corte típico (interrompidos, bulbo, cotas reais, chamada girada como o GEO5; D-687; cabeça e detalhe 1:10 aprovados em 28/11)
    [validação visual]; armação da longarina e quantitativo dos tirantes depois
- [x] P.6h9 Janela de análise da cortina (pedido do Eng. Rodrigo de 28/11/2026), no estilo do visualizador do pórtico,
  só com a cortina: diagramas de empuxo, M, V e deslocamento por fase e a envoltória das fases, apoios com as reações,
  tabela dos valores [validação visual; aprovada em 28/11]
  - [x] P.6h9b Prévia das fases geradas na janela de tirantes (só leitura; escolha do Eng. Rodrigo em 28/11)
  - [x] P.6h9c Veredito da cortina (passa ou não): faixa e aba «Verificações» na análise e no cálculo, situação no
    painel e o círculo com «!» da consistência na planta (escolha do Eng. Rodrigo em 28/11) [validação visual]
- [x] P.6h8d Armação da longarina dos tirantes (corte e tabela de ferros) e quantitativo dos tirantes na prancha; notas e
  detalhes gerais da atirantada pelo DET-TIRANTES do escritório (3 partes, estacas dos croquis no passo do projeto);
  D-781; aprovado pelo Eng. Rodrigo em 28/11/2026
- [x] P.6h8e 3D de armaduras da cortina (pedido do Eng. Rodrigo de 28/11/2026): estacas, viga de coroamento,
  longarinas e tirantes com bulbo montados na janela «Ferros em 3D», com a caixa deslizante de 5 m ao longo da cortina
  e a verificação de choques e cobrimentos [validação visual] (aprovado pelo Eng. Rodrigo em 28/11, com a D-780)
- [x] P.6i (pedido do coordenador de 13/11/2026 16h48, vindo da frente de Blocos: a «Sapata associada» do botão
  Associar pilares está bloqueada porque a sapata não é elemento do modelo) Sapata isolada, associada e com viga
  alavanca como elementos do modelo, no padrão do bloco (Q.2b1/Q.2b2). Domínio combinado com a frente de Blocos
  (mesma ligação pilar → fundação, arranques e cargas na base dos pilares; esforços pelo `ArranquePilar`)
  - [x] P.6i1 Domínio: `Sapata` (origem, ângulo, contorno da base, alturas h0/h1, pilares que nascem nela, fck/fyk/
    cobrimento None = os do edifício) e `VigaAlavanca` (sapata de divisa, sapata/pilar de equilíbrio, seção);
    arquivo de projeto, comandos de domínio (criar, alterar, apagar, desfazer), validação e consistência (pilar que
    nasce em sapata sem sapata embaixo = C-05), sem Qt
    Combinado com Blocos (13/11 16h49): `Sapata.pilares: list[str]` como `BlocoEstacas.pilares`; a checagem de
    `pilares_em_blocos` (validar) passa a juntar blocos e sapatas («pilar já ligado a outra fundação»); função
    `fundacao_do_pilar(pav, pilar_id)` procurando em `pav.blocos` e `pav.sapatas`; avisar Blocos quando mesclar, para
    liberar «Sapata associada» no Associar pilares (`DialogoBloco`, `_pilares_para_fundacao`, `_inserir_bloco`)
  - [x] P.6i2 Lançamento na planta de fundação: janela com prévia e cotas, seleção de pilares, Enter ou botão direito
    insere; sapata associada pela seleção de dois ou mais pilares (libera o «Sapata associada» do Associar pilares);
    viga alavanca pela escolha da sapata de divisa e do pilar de equilíbrio
  - [x] P.6i3 3D e planta (sólidos, cotas, hachura) e propriedades; dimensionamento pelo motor do SapataCalc (P.6a)
    com as armaduras como resultado, só leitura; liga ao P.6a3b (editor da sapata) pela sapata escolhida
    - [x] P.6i3a Sólidos 3D da sapata (reta ou chanfrada até a plataforma, D-277) e da viga alavanca; linhas da
      chanfrada em planta
    - [x] P.6i3b Propriedades no inspector e edição por dois cliques (janela do lançamento preenchida)
    - [x] P.6i3c Liga ao editor da sapata (P.6a3b) e da viga alavanca (P.6a4d2c) pela sapata escolhida (dados da forma
      e dos pilares vindos do modelo)
    - [x] P.6i3d Dimensionamento pelo motor do SapataCalc (tensões no solo, flexão, punção) com os esforços da base
      dos pilares; armaduras como resultado, só leitura
      - [x] P.6i3d1 Contato rígido unilateral (tensões no solo com descolamento, porta do `contact.py` do SapataCalc)
        e verificações do solo: área comprimida mínima (NBR 6122:2022, 7.6.2) e pressão de borda × σadm (6.3.2)
      - [x] P.6i3d2 Esforços da base dos pilares por combinação na sapata (arranques, como os blocos) e peso próprio
      - [x] P.6i3d3 Flexão e cortante nas seções de referência (porta do `design.py`): sapata de um pilar (isolada e
        de divisa), CEB-70, seção real da chanfrada, cortante 19.4.1, classificação 22.6.1
      - [x] P.6i3d3b Flexão e cortante da associada (cortes em toda a largura, faixa transversal sob cada pilar) e
        tirantes da sapata rígida (22.6.3), concentração da armadura junto ao pilar na flexível (CEB-70), ancoragem, armadura de
        punção e contorno conjunto dos pilares próximos (calculados pelo motor do SapataCalc desde o Q.9g4; conferidos à
        mão pelo caminho do modelo em `tests/test_sapata_p6i3d3b.py`, 28/11/2026)
        - [x] P.6i3d3b1 Ancoragem que não fecha (28/11/2026): malha automática cuja ancoragem não cabe passa à bitola
          menor com arranjo possível para a maior As das combinações (9.4.2.4, 18.3.2.2); se nem a menor fecha, fica a
          bitola do dimensionamento e a verificação segue «Não atende» (a S3 do edifício-modelo é esse caso)
      - [x] P.6i3d4 Punção (contornos C e C', bordas): pilar retangular alinhado de sapata de um pilar; armadura de
        punção e contorno conjunto da associada ficam para o P.6i3d3b
      - [x] P.6i3d5 Resultado na tela (só leitura), Central de avisos e armadura levada ao editor (P.6i3c)
        - [x] P.6i3d5a Cálculo completo da sapata lançada (solo, flexão, cortante, punção, envoltória da armadura) e
          avisos SAP-01 a SAP-10 na Central (origem "sapatas")
        - [x] P.6i3d5b Janela "Calcular sapata" (esforços por pilar e caso, resultado só leitura), σadm e Df na tela
        - [x] P.6i3d5c Armadura calculada levada ao editor da sapata (P.6i3c)
      - [x] P.6i3d6 Sapata flexível pela placa sobre molas do SapataCalc (escolha do Eng. Rodrigo de 28/11/2026):
        molas calibradas pela sondagem mais próxima, critério `sapatas_modelo_contato`, SAP-14 sem molas (D-750)
- [ ] P.6j Sapatas especiais (pedido do Eng. Rodrigo de 27/11/2026): um tipo por fatia, do cálculo à emissão
  - [x] P.6j1 Associada de divisa (pilar na divisa e pilar interno, sem alavanca) e «Centrar a base na resultante»
    (Bowles 9-3; D-620)
  - [x] P.6j2 Associada centrada na resultante sem divisa (cargas muito diferentes): a base cresce até a aba
  - [x] P.6j3 Sapata corrida sob pilar-parede ou parede (carga linear)
    - [x] P.6j3a Cálculo por metro (largura pela σadm, rigidez 22.6.1, flexão CEB-70, cortante, distribuição;
      `fundacoes.sapatas.corrida`, oráculo manual)
    - [x] P.6j3b Sob parede no modelo (Eng. Rodrigo, 27/11: «as duas, nessa ordem»): tipo «Corrida», Fundações ›
      Sapata corrida por cliques do eixo, processamento por metro, tabela de resultados, detalhe (D-622)
    - [x] P.6j3d Sob pilar-parede (cargas do pórtico por metro, momento transversal, pressão trapezoidal)
    - [x] P.6j3e Carga das paredes do pavimento de cima e corrida contínua em L (D-622 respondida)
    - [x] P.6j3c Detalhe (planta do trecho, cortes A-A e B-B, croquis) e prancha; sem arranques sob a parede
- [ ] P.13 (regra do Eng. Rodrigo de 13/11/2026 14h22 Cuiabá, para o app todo) Central de avisos e erros: erro grave
  (consistência: laje sem apoio, viga solta, escada não apoiada) bloqueia o processamento global; erro e aviso vão para
  a Central depois do processamento. Contrato para as frentes em `docs/interface/CENTRAL-AVISOS.md`
  - [x] P.13a Formato comum `estructo/avisos.py` (`Aviso`: código, gravidade, mensagem, elemento, origem, planta,
    ponto; `Central` por origem; erro grave bloqueia), conversor da consistência e aviso de conforto das escadas
  - [x] P.13b Painel da Central (lista filtrável; clique seleciona o elemento e vai à planta; marcadores)
  - [x] P.13c Processar: junta as listas das frentes, recusa com erro grave e grava a Central no registro
- [ ] P.7 Pranchas de armação com os detalhes editados (G11A, G.6)
  - [x] P.7.0 [validação] Proposta em `docs/desenho/PROPOSTA-PRANCHAS-P7.md` (D-262 a D-265). VALIDADO por Eng.
    Rodrigo em 13/11/2026 (23h13 de 12/11 em Cuiabá): detalhes gravados no projeto com vistas vivas na folha, carimbo
    provisório por campos (D-14), saída DXF e PDF pelo reportlab, relação do aço por elemento sem renumerar
  - [x] P.7a Folha: formatos A0–A4, moldura, margens e área útil; vistas (documento, escala, posição, recorte);
    documentos do detalhamento no projeto, com comandos e desfazer
  - [x] P.7b Carimbo por campos (provisório, D-14), «folha n de N», código pela nomenclatura, escala «indicada»
  - [x] P.7c Editor de folhas: aplicação `prancha`, arrastar detalhe para a folha, mover vista, duplo clique abre o detalhe
    - [x] P.7c1 Aba da folha (duplo clique na folha da árvore): papel, moldura, carimbo, áreas reservadas e vistas vivas;
      inserir documento do projeto, selecionar, arrastar, escala da vista, Delete, avisos; duplo clique abre o documento
    - [x] P.7c2 Arrastar o detalhe da árvore para a folha (com os nós de detalhes da P.7i); textos, cotas e tabelas do
      documento na vista (com a saída da P.7f)
      (solto no ponto, a vista fica centrada nele; a aba desenha o mesmo DXF da vista que vai para a folha)
  - [x] P.7d Relação e resumo do aço da prancha a partir dos detalhes nela
  - [x] P.7e Montagem automática pelos critérios da D.2O.3 (empacotamento, ordenação, caderno)
  - [x] P.7f Saída da folha: DXF multiescala e PDF vetorial
  - [x] P.7g Estado «atualizar detalhamento» (sinal vermelho) das folhas de fôrmas e de armaduras quando o modelador ou
    um detalhe muda; ao atualizar e confirmar, revisão automática com os elementos alterados (G.7; DOC-20, DOC-21)
    (histórico de revisões da folha no carimbo; modelador marca as folhas de fôrmas do pavimento alterado e do edifício,
    detalhe marca as folhas que o mostram, mover vista marca a folha dela; atualizar leva à revisão seguinte aguardando
    emissão; D-345 respondida)
  - [x] P.7i Árvore do edifício: detalhes de armadura em pastas por pavimento e categoria, com miniaturas; duplo clique
    abre o editor de armaduras do elemento (DOC-15, DOC-16)
    (`DocumentoDesenho.pavimento_id`; vigas, lajes e punção no pavimento, pilares, fundações e muros no edifício; miniatura
    do próprio desenho; sapata e viga alavanca abrem na janela da aplicação com «Gravar no projeto». A geração pelo
    processamento global e o editor de cada elemento com Verificar ficam para a P.7j e as frentes de cada elemento)
  - [x] P.7j Botão Verificar no editor: elemento verificado e detalhado (ciclo da 11.3; DOC-17); verificado ganha
    cadeado na miniatura; reabrir e salvar avisa que já foi emitido e gera revisão na prancha (DOC-22)
    (`DocumentoDesenho.verificacao` e `desenho/verificacao.py`; «Salvar e verificar» no editor do documento e
    «Verificar» no menu do detalhe na pasta; verificar não marca folha; «aprovada» fica para o ato registrado)
  - [x] P.7k Lista de emissão: folha vazia, puxar detalhes por pavimento, tabela geral de aço, salvar como «aguardando
    emissão» (DOC-18)
    (`arvore_detalhes.detalhes_para_puxar`/`puxar`, «Puxar detalhes…» e «Salvar folha» na aba da folha; a tabela geral
    de aço é a relação da P.7d, sempre na folha; o que não cabe fica avisado para outra folha)
  - [x] P.7l Emitir: todas as folhas (fôrmas e armaduras) nos formatos escolhidos, DXF e PDF (Eng. Rodrigo, 13/11: o Emitir fica só com DXF e PDF)
    (DOC-19, D-264); opção habilitável de emitir sem gerar revisão, com aviso (DOC-23)
    (`estructo/desenho/emitir.py` e a janela Emitir › Emitir folhas; a folha de fôrmas sem vistas sai como a planta do
    pavimento em DXF da P.7l1; o PDF dela é a P.7l3)
    - [x] P.7l1 Planta de fôrmas do pavimento em DXF (Emitir › Planta de fôrmas em DXF): o desenho do estado fôrmas
      (Ctrl+P), layers da configuração do DWG ou, com o LAYERST.DAT de fôrmas importado, nome e cor das layers do TQS
      (D-340); textos em OpenGost, hachuras, cm com LTSCALE do TQS. Gravador sem Qt em `estructo/desenho/planta_dxf.py`
    - [x] P.7l2 Paridade com o DXF de fôrmas do TQS: cubetas e EPS como BLOCK + INSERT (um bloco por peça igual,
      girado com a laje) e cotas lineares e alinhadas da planta como DIMENSION, com o estilo de cota do projeto
    - [x] P.7l3 PDF da folha de fôrmas: moldura e carimbo da folha com a planta do pavimento (DXF da P.7l1) num bloco
      na escala da vista, centrada no maior retângulo livre fora do carimbo e das áreas reservadas; a escala usual
      seguinte só se os critérios permitem reduzir (`permitir_reducao_escala`), senão avisa; hachura de desnível cinza
      (`saida_folha.exportar_pdf_planta`)
  - [ ] P.7h [validação] Prancha de sapatas e vigas alavanca montada e emitida, conferida pelo Eng. Rodrigo
  - [x] P.7m Pranchas no formato do escritório (pedidos do Eng. Rodrigo de 15/11/2026 01h34–01h42 Cuiabá, referências em
    privado/REF-PRANCHAS)
    - [x] P.7m1 Detalhes em linhas alinhadas pelo topo, em ordem crescente da esquerda para a direita e de cima para
      baixo; na armação, notas de 60 mm acima do carimbo e sem detalhes típicos (D-346)
    - [x] P.7m2 Hachura do pilar mais clara e por baixo da linha do contorno (ACI 9 no DXF, #EBF2F2 no PDF, D-347)
    - [x] P.7m3 DXF da folha com as camadas e cores do escritório (TEXTARM, FERRO, FERROLONG, LINHACOTA, INDICACAO,
      HACHURA, TITULOS), folha e carimbo incluídos (D-348)
    - [x] P.7m4 PDF com as cores da referência (preto, ferro azul, pilar #EBF2F2, faixa do carimbo cinza; vale para
      sapatas e blocos, referências 005 e 006)
    - [x] P.7m5 Folha e carimbo no formato da referência (observações, revisões, campos do carimbo; D-349)
    - [x] P.7m6 Edifício-modelo atualizado com as pranchas e os detalhamentos (pedido de 15/11 06h04 UTC)
  - [ ] P.7n Pranchas de blocos, pilares e fôrmas no formato completo das referências do escritório (005, 011;
    privado/REF-PRANCHAS), pelo fluxo do programa (pedido do coordenador de 15/11/2026, foco gráfico)
    - [x] P.7n1 Prancha de blocos (005): detalhe de cada bloco do modelo pela frente de blocos, elementos iguais num
      detalhe só («B1=B3») e a tabela geral «B1=B3   (X2)» contando os dois (`aplicacoes/blocos_do_modelo.py`,
      `DocumentoDesenho.multiplicador`, `relacao_prancha`); folha «Det. armadura dos blocos» no edifício-modelo;
      armação de partida até o Q.4d entregar os esforços
    - [x] P.7n2 Prancha de pilares (011): folha do edifício «Det. armadura pilares» com o desenho do U.13c de cada
      pilar, iguais num detalhe só («P1=P4=P9=P12», «4X», «(X4)»); armação do processamento dos pilares (U.13b) quando
      ele roda, senão a de partida (`aplicacoes/pilares_do_modelo.py`; D-353)
    - [x] P.7n4 (P.7o) Prancha de vigas pronta pela referência 028 e assunto das pranchas no modelo do escritório: o
      pavimento (ou, na folha do edifício, o elemento: «PILAR») na primeira linha e o título na segunda; título
      sugerido pelo conteúdo («Det. armadura das vigas», «Det. armadura pilares», «Det. arm. sapatas» da 004); armação sem a
      escala no assunto; tabela geral e folha em ordem crescente (V1, V2, V10). Os detalhes de viga vêm da frente de vigas
    - [x] P.7p Fluxo completo de emissão: lote pela lista («Marcar todas», «Só as pendentes»), revisão com os
      elementos alterados (`RevisaoFolha.elementos`), nuvem de revisão com o triângulo do número em volta dos detalhes
      alterados na R01 em diante (camada NUVEM, cor 1; D-351) e cada emissão numa pasta própria «Emissão aaaa-mm-dd»
      (critério `pasta_por_emissao`)
    - [x] P.7q Revisão camada a camada das pranchas do edifício-modelo contra as referências: escada com a forma, o
      «Corte A-A» e o sentido em INDICACAO e «PLANTA»/escala em TEXTARM; multiplicador «2X»/«6X» ao lado do nome dos
      detalhes iguais (INDICACAO, referência 005 e prancha de escada); escala das sapatas em TEXTARM (004)
    - [x] P.7n3 Prancha de fôrmas do edifício-modelo no mesmo padrão (folha, carimbo, camadas e cores do escritório):
      uma folha «Planta de fôrmas» A1 por pavimento com laje ou viga (Térreo, Tipo, Cobertura, Reservatório), salva e
      aguardando emissão, com o título da planta embaixo (`tools/exemplo_3d.montar_formas`)
- [ ] P.8 Central de critérios ampliada (regra geral do Eng. Rodrigo de 13/11/2026, PLANEJAMENTO 7.2 [v0.17]): tudo o
  que tem mais de uma configuração possível é critério, editável na Central e gravado nos arquivos de critérios.
  Feito antes do P.6c4, para os itens seguintes já nascerem com os seus valores no catálogo
  - [x] P.8a Estrutura: critério com tipo de valor (número, escolha, lista, texto, cor, fonte); categorias novas em
    grupos (Interface e aparência, Layout e emissão, Modelagem, Análise e norma, Elementos com Muros e Escadas, Desenho
    e detalhamento, Preferências do usuário); árvore da Central por grupo; arquivo de critérios com os tipos novos
  - [x] P.8b Inventário dos valores configuráveis espalhados no código e nos arquivos próprios (`.LAYER`, estilos de
    armação, parâmetros de visualização, unidades, distribuição de pranchas, constantes de desenho), com a categoria de
    destino de cada um (`docs/interface/INVENTARIO-CRITERIOS.md`)
  - [ ] P.8c Escopos «usuário» e «projeto» e grupo Protensão (Lajes protendidas, Vigas protendidas), pela D-269;
    primeira leva no catálogo: bitolas disponíveis por elemento, cobrimentos e fck padrão do muro, alturas de
    texto e espaçamentos do desenho de armação, formato de folha e margens
  - [ ] P.8d Arquivos próprios como categorias da Central (sem mudar o arquivo de origem), com o filtro «alterados do
    padrão»
- [x] P.10 Botões em construção bloqueados para clique (pedido do Eng. Rodrigo de 13/11/2026): todo comando do ribbon
  sem ação no registro central fica desabilitado com a dica «em construção» (botões, opções de lista e cópias das abas
  contextuais); ao receber a ação (`definir_acao`), o botão libera sozinho; atalho e linha de comando ainda avisam
- [ ] P.17 Comandos do modelador e das vistas que estavam em construção (thread «Interface e funções», entregável A
  escolhido pelo Eng. Rodrigo em 15/11/2026; hipóteses na D-392; inventário em
  `estructo/interface/COMANDOS-EM-CONSTRUCAO-2026-11-15.md` da pasta do projeto)
  - [x] P.17a Ver: área e CG, inércia por pontos, isolar/ocultar, visibilidade, cortes, chamada de detalhe, capturas
  - [x] P.17b Vigas: retificar pelos eixos, mover face, articular extremos, ligação forçada com pilar, cruzamentos
  - [x] P.17c Pilares e fundações: pilares nos cruzamentos e em janela, seções por planta, vínculos, interferências,
    inserir estacas, fixar cota, importar do SapataCalc
  - [x] P.17d Lajes: vinculações, furo em capa, capitéis, inserir nervuras, copiar formas de nervura, radier
  - [x] P.17e Modelo: editar eixos, furos e shafts, interferências, regerar, referência externa (DXF), verificar,
    conectividade
  - [x] P.17f Geotecnia: sondagem, perfil do solo e cortina de estacas (elementos novos; junto com o P.6h1, D-392 item 13)
  - [x] P.17g [validação] O Eng. Rodrigo confere as capturas e a D-392 (visual aprovado em 22/11/2026 10h09)
  - [x] P.17h Aba Ver: o grupo Interface vai para Ferramentas; tema e layout também no menu Arquivo (decisão de
    16/11/2026, ADR-0003 revisão 5)
  - [x] P.17i Duplo clique: no vazio do modelador alterna só planta ↔ planta e 3D; no 3D maximiza ↔ volta à vista
    dividida (pedido de 16/11/2026, substitui o ciclo de 11/11/2026 com a elevação)
  - [x] P.17j Bug da janela que «anda» e da seleção lenta ao clicar num detalhe; cores de tela dos editores e da prévia
    pelas capturas de referência do escritório (fundo preto; `estructo/desenho/cores_tela.py`), pedido de 16/11/2026
  - [x] P.17k Pedidos de 16/11/2026: a tabela de ferros, o resumo e as notas dos detalhes saem só na prancha (não na tela
    do editor nem na prévia); muro de arrimo nas cores de tela da referência do escritório.
  - [x] P.17l Romans em todos os textos dos desenhos (tela, DXF e PDF), com a Roman Simplex de Hershey em LFF
    (decisão do Eng. Rodrigo de 16/11/2026).
  - [x] P.17m Estilo final do detalhe do muro de arrimo (aprovado pelo Eng. Rodrigo em 16/11/2026, versão 7): seção de
    forma (cotas, aterro com hachura de solo, níveis do edifício) e seção de armação sem linhas de chamada; corridos em
    faixa «C=CORR» com dois círculos; croquis no alinhamento; espaçamento em todas as chamadas; ferro de amarração na
    quina da base; contorno e ferros com 0,35 mm.
  - [x] P.17n Limpar edifício (pedido do Eng. Rodrigo de 22/11/2026): botão em Ferramentas › Modelo que apaga os
    resultados do processamento, os desenhos de armação (gerados; editados e à mão só se marcados) e os arquivos da
    pasta de resultados e, se marcadas, as folhas já emitidas (pedido das 19h37), sem tocar no modelo (`estructo/limpeza.py`, D-459)
  - [x] P.17o Viga ou bordo lançado (ou movido) que cruza uma laje a divide em duas lajes: a parte do título fica com o
    nome, as outras são lajes novas com as mesmas propriedades; cobertura do edifício-modelo dividida pela V20 (pedido do
    Eng. Rodrigo de 22/11/2026 19h57, D-510)
  - [x] P.17p Repetir e Esc no programa todo (pedido de 22/11/2026 20h25): todo comando executado vira o último e o
    botão direito ou o Enter o repetem, inclusive os que abrem janela; Esc fecha as janelas soltas e cancela o comando
    com o foco fora da planta (`estructo_ui/teclas_globais.py`, D-511)
  - [x] P.17q Hachura no modelador (pedidos de 22/11/2026 20h44 a 20h49): o comando abre o modo fôrmas em vez de
    recusar; hachura retangular (canto oposto no cursor até o 2º clique) e por contorno (vértices; Enter, C ou o 1º
    vértice fecham); captura em qualquer ponto das faces e linhas; padrões do CAD (sólida, ANSI31, AR-CONC, AR-SAND,
    madeira, terra, brita, tijolo, aço, isolamento) iguais na tela e no DXF (`estructo/desenho/padroes_hachura.py`, D-512)
- [ ] P.15 Fluxo lançar → processar → detalhar → editar → emitir no edifício-modelo (nova prioridade do Eng. Rodrigo de
  15/11/2026 19h07 UTC: funcionalidade do modelador, editor de armaduras e emissão com um detalhamento padrão de cada
  elemento)
  - [x] P.15a «Detalhar elementos» (Armaduras › Editor): os detalhes das aplicações (pilares, blocos, sapatas e vigas
    alavanca, escadas lisas) no projeto num comando com desfazer, sem sobrescrever o editado ou verificado (marca ⚠
    na pasta, D-391); gerado na pasta mostra «Em dia» (não mais ✎); mensagem da barra de estado sem sobrepor a
    navegação
  - [x] P.15b Respostas da D-391: grupo de iguais que se dividiu apaga o detalhe antigo (com as vistas); detalhe
    refeito em folha emitida pede confirmação (aceito, a folha passa a «Atualizar»; recusado, fica marcado ⚠);
    «Refazer pelo cálculo» no menu do detalhe da pasta
  - [x] P.15c Fluxo percorrido no app com o edifício-modelo (Processar, Detalhar, editar cada detalhe, folha, Puxar,
    Emitir R00, reedição com confirmação, Emitir R01): funciona. Travas fora desta frente: Processar sem execução
    (gates de análise), folhas de continuação só em tools/ (Emitir), geradores de vigas, lajes, muro, cortina, estaca,
    protendida e punção (frentes de cálculo)
  - [x] P.16a Modelador: modos da aba «Colocar laje» (Contorno, Ponto interno, Retângulo), «Colocar pilar › Ponto» e
    «Colocar viga › Linha»; Editar pilar/viga/laje e Dados/Alterar fundação abrem a janela do selecionado; Lajes ›
    Aberturas, Ver › Distância e Ver › Vista 3D deixam de estar «em construção»
  - [x] P.16b Modelador: «Colocar viga › Em cadeia» (cada clique fecha uma viga reta e começa a próxima), Vigas ›
    Alinhada pela face inferior/superior, Pilares › Ponto e Ângulo de inserção (F2/F4 no lançamento; fora dele, as
    propriedades do pilar selecionado); repetir a laje por Retângulo, Contorno ou Ponto interno volta ao mesmo modo
  - [ ] P.15d Conferência da armadura adotada × calculada no editor de armaduras (escolha do Eng. Rodrigo, 22/11/2026,
    thread «Editor de armadura»): o detalhe gerado pelo processamento guarda o As exigido por posição
    (`aplicacao["exigido"]`); a edição compara posição a posição, mostra a tabela, gera o ARM-01 na Central e pede
    confirmação ao gravar armadura abaixo da calculada
    - [x] P.15d1 Sapatas (malhas e faixas sob os pilares), pelo `req` do motor do SapataCalc
      (`aplicacoes/conferencia_armadura.py`, tabela na janela da sapata; espaçamento do processamento não perde a
      casa ao reler o campo); captura `docs/capturas/ARM-conf-2-abaixo.png`
    - [ ] P.15d2 Blocos (tirantes, malhas, cinta e estribos pelo motor de blocos)
    - [ ] P.15d3 Pilares e vigas (As por seção e lance; estribos por trecho), no editor gráfico do documento
- [ ] P.11 Lajes treliçadas e PavPlus no modelador (pedido do Eng. Rodrigo de 13/11/2026, repassado pela frente
  Análise, S.5): a treliçada usa `Laje.nervura` (fôrma do catálogo, capa, ângulo das vigotas, enchimento, uni ou
  bidirecional), como a nervurada
  - [x] P.11a Lançamento da treliçada na planta: direção das vigotas (ângulo), fôrma, capa e enchimento no painel e no
    desenho (símbolo de direção); catálogo de fôrmas pela D-95
  - [ ] P.11b PavPlus: tipo de laje próprio com os parâmetros que o piso do CT-D4 mostrar (D-268, aguarda o CT-D4)
  - Detalhamento das duas na Fase L (L.10)
- [ ] P.14 Enchimentos das nervuradas e treliçadas no modelador (pedido do Eng. Rodrigo de 13/11/2026 16h27): catálogo
  com o tamanho do enchimento, distribuição automática na laje pelos critérios de cada tipo, cubeta como objeto
  - [x] P.14a Catálogo (FABNER e ENCHTRE da instalação do TQS + tamanhos próprios do usuário), critérios de
    espaçamento por tipo de laje (D-320), Distribuir enchimentos (lajes escolhidas, Enter ou botão direito), Inserir
    cubeta, Apagar enchimentos da laje; cada cubeta é objeto da planta (seleção, arrasto, Mover, Delete, Ctrl+Z)
  - [x] P.14b1 Cubetas no 3D (capa, nervuras e vazios; EPS opaco, cubeta recuperável transparente), inspector com posição e tamanho pelo comando de domínio, copiar e espelhar cubetas dentro da laje
  - [x] P.14g Avisos ENC-01 a ENC-05 na Central de avisos (`avisos_de_enchimentos`, contrato da P.13)
  - [x] P.14b2 Cubetas no DXF da planta de fôrmas (com a P.7l1): cubeta recuperável na layer das fôrmas plásticas
    (FORPLASEXT/FORPLASINT no TQS) e bloco de EPS com parte própria no esquema («Bloco de enchimento», BLOCOEPS)
  - [x] P.14c Peças menores nas bordas pelo fabricante (D-320, resposta de 13/11/2026 16h50): meia cubeta (Atex),
    só inteiras (Impacto/PavPlus), recorte livre do EPS da treliçada
  - [x] P.14d Nervuras transversais das lajes unidirecionais (pedido de 13/11/2026 16h56 e 16h58): a primeira no meio
    da laje, depois a cada N blocos (critério); base da vigota padrão 13 × 3 cm (D-320)
  - [x] P.14e Vigotas justapostas (pedido de 13/11/2026 13h01): botão, linha paralela às vigotas, 2 a 4 vigotas, blocos
    redistribuídos; vigota sempre junto da borda e um só bloco cortado (pedido de 13h05)
  - [x] P.14f Nervuras transversais automáticas nas faces das aberturas da treliçada (pedido de 13h06)
- [ ] P.12 Calculadora (pedido do Eng. Rodrigo de 13/11/2026): aba Calculadora na etapa Ferramentas, com calculadoras
  de dimensionamento isolado de elementos, fora do fluxo do modelo, como os apps da família (viga, pilar, laje, punção,
  sapata, viga alavanca, bloco sobre estacas, muro de arrimo, escada, viga e laje protendidas)
  - [x] P.12a Estrutura da aba com os botões bloqueados pelo P.10 até cada frente ligar a sua calculadora
  - [ ] P.12b Sapata e viga alavanca isoladas (motores do P.6a), muro (P.6c) e punção (P.6d): esta frente
    - [x] P.12b1 Sapata isolada: o motor da sapata lançada (P.6i3d5a) sobre um edifício provisório
      (`fundacoes.sapatas.isolada`), a janela de cálculo do P.6i3d5b e «Abrir no editor de armaduras» com a malha do
      cálculo; nada entra no projeto
    - [x] P.12b2 Viga alavanca isolada: o editor do P.6a4 fora do modelo, com a armadura informada e o título «não
      dimensionada»; o dimensionamento entra quando o motor da viga alavanca existir (G04T/G10A)
    - [x] P.12b3 Muro de arrimo isolado (motor do MuroCalc): depois do P.6c8d, reaproveitando a janela «Calcular muro»
      como a sapata reaproveita a do P.6i3d5b (28/11/2026: `fundacoes.muros.calculadora` monta o edifício provisório
      e chama `central.calcular_muro`; `janelas/calculadora_muro.py` com a lateral em seções, a janela de cálculo
      embutida e «Abrir no editor de armaduras»; oráculo T1 do MuroCalc; 15 testes)
    - [x] P.12b4 Punção isolada (espera o motor do P.6d1) (28/11/2026: `puncao.calculadora` monta a `Entrada` do
      CalcPunc com esforços característicos e γf, e o resultado num `PuncaoPilar`; `janelas/calculadora_puncao.py` com
      Resumo, Memória do CalcPunc e o Detalhe do modelo; oráculo Melges 1995 ex. 4.1; 17 testes)
    - [x] P.12b5 Punção isolada: armadura positiva informada (colapso progressivo, 19.5.4) (28/11/2026: Ø e
      espaçamento nas duas direções, `Laje.pos_x/pos_y` do CalcPunc; oráculo 19.5.4 à mão; 3 testes)
    - [x] P.12b6 Punção isolada: pilar em L e aberturas na laje (28/11/2026: abas tx, ty e reentrância do CalcPunc,
      D29–D37; aberturas retangulares no sistema do pilar; oráculo [C] u0 e u(C′) do L à mão; 7 testes)
    - [x] P.12b7 Muro isolado: etapas construtivas e camadas do aterro (28/11/2026: `EtapaIsolada` com o NA do fundo
      da base e as `CamadaAterro` do modelo, validações do modelo; oráculos [C] FS tombamento e deslizamento à mão de
      uma etapa parcial e de duas camadas; tabelas na lateral; 9 testes)
    - [x] P.12b8 Punção isolada: pilares em U e em T (motor do P.6d8, D-493) com a boca do U ou a mesa do T voltada
      para qualquer lado, forma num seletor único (retangular, circular, L, U, T) e croqui da seção com a borda livre
      (29/11/2026: oráculo à mão do U 80 × 50 e do T 60 × 60; 30 testes; revisor APROVADO; ok visual do Eng. Rodrigo
      29/11 03h17 UTC)
    - [x] P.12b9 Muro sobre estacas na calculadora de muro (29/11/2026): seção «Fundação» com a base direta ou as
      estacas em binário (tipo do FundaCalc, Ø, s, L), o mesmo cálculo do muro lançado com estacas (P.6c10, binário e
      bloco do MuroCalc); capacidade à compressão informada ou pela sondagem com o FundaCalc (o motor da calculadora
      de estaca, topo no fundo da base), tração pela sondagem a menor entre 70 % da compressão e a do FundaCalc
      (D-894); forças das estacas em tf na tabela, feixe e estribo do bloco no arranjo; oráculos [C] à mão do binário
      (Ø40 c/1,5 e Ø30 c/2,0) e da Padm/tração do FundaCalc; 15 testes)
    - [x] P.12b9a Seção transversal esquemática e cotada do muro na lateral da calculadora (pedido do Eng. Rodrigo de
      29/11/2026, RV-845): redesenha a cada dado (seção, aterro com β e q, NA, solo à frente, estacas cortadas com Ø,
      s e L) e destaca a cota do campo em edição (`fundacoes.muros.esquema`, `janelas.secao_esquematica_muro`; 3 testes)
  - [ ] P.12c Viga e viga protendida (frente de vigas), pilar (frente de pilares), bloco (frente de blocos), laje e laje
    protendida (Fase L), escada (P.6g): cada frente liga o seu botão com `definir_acao("calculadora.<elemento>", ...)`
    - [x] P.12c-bloco Calculadora de bloco sobre estacas: arranjos padrão do FundaCalc (`blocos/arranjos.py`), entrada
      por caso (G, Q, vento 0° e 90°) e o visualizador do Q.8a (frente de blocos)
    - [x] P.12c-pilar Calculadora de pilar isolado (U.12e, frente de pilares)
    - [x] P.12c-estaca Calculadora de estaca isolada (28/11/2026): sondagem (camadas e SPT) e estaca do FundaCalc
      (`fundacoes.estacas.calculadora`, motor do Q.9g2), tabela Aoki-Velloso, Décourt-Quaresma, Teixeira e estrutural,
      Padm adotada e avisos do app (`janelas/calculadora_estaca.py`; botão `calculadora.estaca`; oráculo [C] do
      FundaCalc; 11 testes)
    - [x] P.12c-estaca2 Armadura e detalhe na calculadora de estaca (28/11/2026): armadura mínima que atende e as
      verificações do FundaCalc (`armadura.armadura_minima`/`verificar`) com a carga de projeto, e o detalhe do DXF do
      FundaCalc (`estacas.detalhe.documento_de_resultado`), em abas; pré-moldada recusada (fabricante); 3 testes
    - [x] P.12c-estaca3 Curva carga admissível × profundidade da ponta na calculadora de estaca (30/11/2026): aba
      «Curva» com a `curva_profundidade` do FundaCalc estendida até o fim da sondagem (`calculadora.curva`), por método,
      estrutural e adotada; ponta adotada, carga de projeto e ponta mínima que a atende (L ≥ mínimo do tipo); trecho
      abaixo do comprimento mínimo em cinza; tabela dos pontos (oráculo [C] à mão em 4 e 6 m; 6 testes)
    - [x] P.12c-laje Calculadora de laje maciça retangular isolada (28/11/2026): edifício provisório com 4 vigas de
      bordo e a laje, processado pela grelha e pelo dimensionamento das lajes do modelo (`lajes.calculadora`,
      `janelas/calculadora_laje.py`; oráculo [C] viga biapoiada λ = 4 da fatia 1 de lajes; 7 testes)
    - [x] P.12c-laje2 Lados contínuos na calculadora de laje (28/11/2026): laje vizinha igual espelhada na mesma
      grelha (D-890, não é engaste perfeito); oráculos [C] viga contínua de dois vãos q·L²/8 sem plastificação e
      método das forças com EI/40 (fatia 3 de lajes); caixas por lado na tela; 6 testes
    - [x] P.12c-laje3 Lado contínuo como engaste perfeito, à escolha (decisão do Eng. Rodrigo de 28/11/2026, D-890):
      vizinha igual sem a plastificação da grelha; oráculo [C] engastada-apoiada q·L²/8 (Timoshenko); 3 testes
    - [x] P.12c-laje4 Plantas de armação positiva e negativa na calculadora de laje (29/11/2026): abas «Planta
      positiva» e «Planta negativa» pelo MESMO `aplicacoes.laje_desenho.documento` das plantas do pavimento
      (`lajes.calculadora.plantas`), só com a laje e a forma do contorno dela (vizinhas de hipótese fora do desenho),
      título com o nome da laje; padrão de armação dos critérios das lajes. Desenho comum: chamada cruzada por barra ou
      faixa sem pedaço livre para uma linha vai em duas no maior pedaço livre; a do negativo de continuidade volta às
      duas linhas fora da viga comum. Sem cálculo novo; 19 testes (sem texto cruzado por linha, lição 43)
    - [x] P.12c-laje5 Engaste por lado na calculadora de laje (29/11/2026, D-892): um combo por lado (borda simples,
      laje vizinha igual, engaste perfeito); o engaste tira a plastificação G12 só da viga comum pelo critério
      `grelha_plastifica_lajes_vigas` com escopo de elemento (novo; a grelha lê o valor por viga). Bordas simples e
      vizinhas seguem plastificadas (fecha a limitação do D-890). Oráculos [C] engastada-apoiada q·L²/8 e contínua de
      três vãos pelo método das forças com os trechos EI/40 (Timoshenko); 7 testes. D-893: duas diferenças da grelha
      achadas no caminho (linha da malha na face da viga; apoio plastificado de três vãos a 4,4 %)
    - [x] P.12c-laje6 Continuidade nas plantas da calculadora de laje (pedido do Eng. Rodrigo de 29/11/2026): no lado
      contínuo, as faces das vigas seguem além da viga comum e terminam numa linha de interrupção em zigue-zague (NBR
      8403), depois dos ferros e textos que passam da viga; título sobe se a faixa de cima passar dele. Só desenho; 2
      testes
    - [x] P.12c-escada Motor da escada lisa e calculadora (28/11/2026): lance biapoiado em projeção como laje em uma
      direção (`aplicacoes/escada_lisa_calculo.py`, hipóteses no D-891), flexão, distribuição e VRd1; botão
      `calculadora.escada`; oráculo [C] cálculo manual passo a passo no teste; 7 testes
    - [x] P.12c-escada2 Escada lisa: patamar no pé ou no topo e flecha (17.3.2.1, motor de ELS das vigas, β da
      deformada por trecho); hipóteses 6 e 7 do D-891; oráculos [C] reações e Mmáx com patamar, flecha do lance à mão;
      4 testes novos
    - [x] P.12c-escada3 Escada lisa: negativo das pontas por cálculo (29/11/2026): vínculo por ponta (apoiada =
      negativo de borda mínimo da Tabela 19.1 em 0,15·ℓ, 19.3.3.2; engastada = momento de engaste pelo método das
      forças com ds = dx/cos α no lance, extensão máx(x0/cos α + 1,5·d + 10φ; ℓb,nec), 19.4.1 e 18.3.2.3.1); positivo e
      flecha do biapoiado mantidos, cortante pela envoltória; item 8 do D-891; oráculos [C] à mão e propriedade; 10 testes
    - [x] P.12c-escada4 Ligar o motor da escada lisa (com o negativo das pontas) ao detalhamento da escada do modelo
      (29/11/2026): `aplicacoes/escada_lisa_dimensionamento.py`; bitolas e espaçamentos pelo `esc:dim-lance` da rotina
      de escadas com os As do motor; arranjo «calculado» refeito ao atualizar do modelo, ajuste à mão mantido; partida
      com a extensão calculada no lugar de 1/4 do vão; avisos na Central; correção: Es em kN/cm² na flecha (D-891 item 9)
    - [x] P.12c-escada5 E1 do edifício-modelo com h = 17 cm (decisão do Eng. Rodrigo, 29/11/2026; com 12 cm a flecha
      não atende). Antes: corrigir o recorte dos encontros 3D (`recorte_malha.subtrair` gera contorno não triangulável
      com a escada de 17 cm) e fixar h = 0,12 nas fixtures de oráculo à mão da E1. FEITO (29/11/2026): o resto do
      Clipper com laço de µm é refeito simples antes de triangular (`_triangular_pedaco`); E1 com ø10 C/10, flecha
      1,47 cm ≤ 1,80 cm
  - [ ] P.12d Revisão visual das ferramentas isoladas de pilar, bloco e sapata (pedido do Eng. Rodrigo de 14/11/2026,
    propostas em `design/propostas-ferramentas-isoladas/`): padrão comum (lateral única redimensionável em seções
    recolhíveis, barra de contexto acima das vistas, camadas recolhíveis, estado real do resultado); só apresentação,
    sem mudar motor, critério, oráculo nem formato de arquivo
    - [x] P.12d0 Componentes comuns (`estructo_ui/ferramenta_isolada.py`: seção recolhível, faixa de estado, faixa de
      aviso, barra de contexto, botão de camadas, cabeçalho com a ação principal) e estilos no tema
    - [x] P.12d1 Bloco sobre estacas: lateral única (Geometria; Pilar e materiais; Capacidades das estacas; Casos de
      carga), combinação e métodos numa barra acima das vistas, camadas num menu, estado Atualizado/Desatualizado/
      Falha, contexto mantido ao recalcular, barra escolhida na tabela destacada no 3D e na planta, rótulos só da
      barra escolhida (opção); vale também para o bloco do modelo
    - [x] P.12d2 Pilar: abas Resumo, Seções verificadas, Memória e Interação N-Mx-My na própria janela; entradas em
      Geometria e materiais, Lance e estabilidade, Esforços de cálculo, Cortantes e torção
    - [x] P.12d3 Sapata: inspector em abas (Geometria, Pilares, Armaduras, Desenho), desenho com 60–65 % da largura,
      Salvar como ação principal e prévia × documento salvo
    - [x] P.12d4 Demais calculadoras no mesmo padrão (pedido de 15/11): sapata (armadura calculada em destaque,
      estado Atualizado/Desatualizado/Falha), viga, seção oblíqua e viga alavanca; indicador `CartaoIndicador` comum
    - [x] P.12d5 Croqui vivo (pedido do Eng. Rodrigo de 07/12/2026): em todas as calculadoras a figura da geometria
      acompanha os campos sem o Calcular (viga, pilar, protendida, seção oblíqua e bloco, que ganhou corte e planta;
      as demais já eram vivas); o que vem do resultado sai da figura até o Calcular, com aviso âmbar
    - [ ] P.12d6 Exportar o detalhe de armaduras em DXF e o memorial de cálculo em PDF em todas as calculadoras
      (pedido do Eng. Rodrigo de 07/12/2026)
      - [x] P.12d6a Botões «Detalhe DXF» e «Memorial PDF» no cabeçalho de todas as calculadoras; memorial em todas;
        DXF do detalhe que já existe (laje, estaca, punção, muro, sapata, bloco)
      - [x] P.12d6b Detalhe de armaduras das que ainda não têm (viga, pilar, protendida, seção oblíqua, escada,
        chumbamento) e o V-PRO (D-1191)
      - [x] P.12d6c Chamadas do pilar em L e U afastadas entre si e das linhas (calculadora e modelo): croquis dos
        estribos lado a lado pela caixa com a chamada, elevação afastada da coluna dos croquis, texto do traspasse e
        «1:50» fora das linhas de nível; estribo circular com a chamada embaixo do croqui
      - [x] P.12d6d Chamada em pé da barra que passa do topo (último lance) fora da linha do nível: escorrega ao longo
        da barra até 1 mm de papel do nível, pela largura real da Romans (`_Pilar.chamadas_fora_dos_niveis`)
      - [x] P.12d6e Teste de colisão de textos (texto × texto e × linha) em vigas, blocos e sapatas, com os casos do
        edifício-modelo e das calculadoras (`desenho/colisao_textos.py`); colisões achadas corrigidas
  - [ ] P.12e Novas calculadoras isoladas (pedido do Eng. Rodrigo de 30/11/2026), no padrão do P.12d e com o botão
    ligado por `definir_acao("calculadora.<elemento>", ...)`; abertas, depois das frentes de validação
    - [ ] P.12e1 Consolo curto com aparelho de apoio de neoprene: consolo de concreto (NBR 6118, 22.5) com a reação
      vertical e horizontal do apoio, e o aparelho de elastômero fretado (dimensões, tensões, distorção, rotação e
      deslizamento); motor novo com oráculo [L] ou [C]; norma do neoprene e hipóteses registradas em dúvida da faixa
      da frente antes do motor
    - [ ] P.12e2 Furos em vigas: seção, esforços na seção do furo e o furo (retangular ou circular, posição) pelo
      MESMO motor do V.6c4 (13.2.5.1, dispensa e modelo de dois banzos) e o reforço do V.6c4b2 quando existir
    - [ ] P.12e3 Conversor de unidades: força, momento, pressão/tensão, peso específico, comprimento, área de aço e
      carga distribuída (kN, tf, kgf, MPa, kgf/cm², tf/m², cm²/m etc.), com as conversões no domínio e teste
      dimensional
- [ ] P.9 Memorial único do edifício (pedido do Eng. Rodrigo de 13/11/2026, PLANEJAMENTO 7.4 [v0.18]): junta os
  memoriais dos apps da família (FundaCalc, FNSvigas, CalcPunc, SapataCalc, MuroCalc, Nokkentved) num só; por padrão,
  resumo das verificações por elemento; detalhado exportável para os elementos escolhidos
  - [x] P.9a Inventário dos memoriais dos apps: seções, grau de detalhe, o que é resumo e o que é passo a passo, e o que
    falta em cada um (`docs/desenho/REFERENCIA-MEMORIAIS.md`)
  - [x] P.9b Estrutura comum que cada motor entrega (identificação, dados, verificações com resultado, razão e item,
    hipóteses conservadoras, pendências, passo a passo), no domínio e sem Qt; sapata, alavanca e muro primeiro
    (`estructo/memoria.py`: seções e blocos tipados como no MuroCalc, `Verificacao` com razão e situação por extenso,
    `resumo`; `aplicacoes/memorias.py`: sapata, alavanca e trecho de muro com dados, aço adotado e massa nominal,
    «NÃO VERIFICADO» até o dimensionamento chegar)
  - [x] P.9c Memorial resumido do edifício: hipóteses, materiais, critérios e combinações uma vez; tabela de verificações
    por elemento, agrupada por pavimento ou por tipo; PDF no padrão `PADRAO-MEMORIAL-PDF`; formato final e parte descritiva pelo
    modelo que o Eng. Rodrigo vai fornecer (D-267, pendente)
    (`memorias.secoes_gerais` e `memorias.conclusao`; `memorial_pdf.gerar_pdf` com capa, sumário, seções numeradas e
    conclusão condicionada às pendências; formato provisório até o modelo da D-267)
  - [x] P.9d Memorial detalhado por seleção (árvore, planta ou lista), com o mesmo detalhe dos apps isolados
    (árvore: «Memorial detalhado…» no menu do detalhe, com Ctrl/Shift para vários; `emitir.memorial_da_selecao`, fora
    da lista de emissão e sem revisão; planta e lista entram quando tiverem seleção de detalhes)
  - [x] P.9e Critérios de Emissão do memorial (nível de detalhe padrão, seções, agrupamento, formato), pela regra do P.8
    (`memorial_nivel`, `memorial_agrupamento`, `memorial_secoes`, `memorial_formato` na categoria Emissão; padrões
    provisórios até a D-267; formato só PDF pela decisão de 14/11/2026)
  - [x] P.9f Memorial no fluxo de emissão (P.7g, P.7k, P.7l): ligado à revisão, «atualizar» quando um elemento muda,
    revisão ao emitir
    (item «Memorial de cálculo» da lista de emissão, do edifício ou de um pavimento; Emitir grava o PDF pelo
    `desenho/memorial_pdf.py`, FORMATO PROVISÓRIO isolado para trocar quando vier o modelo da D-267; alterar sapata,
    alavanca ou muro deixa o memorial «Atualizar»)
  - [x] P.9g [validação] Memorial de um edifício de exemplo conferido pelo Eng. Rodrigo. VALIDADO por Eng. Rodrigo em
    15/11/2026 (14h26 UTC, «ok»): o memorial do edifício-modelo sai «NÃO VERIFICADO» até o dimensionamento alimentar as
    memórias; o modelo de memorial do escritório segue na D-267
  - Vigas (frente própria, D-280 em diante), blocos (Q.10) e pilares (U.15) entregam o memorial pela estrutura do P.9b
- A aplicação de lajes fica na Fase L (L.8), pelo tamanho da frente (pedido de 12/11/2026).

## Fase L — Lajes: dimensionamento e detalhamento (PLANEJAMENTO 11.6, gate G10L, pedido de 12/11/2026)
Frente própria, a maior do detalhamento. Usa as peças da Fase P (núcleo 2D, ferro inteligente, faixas, 3D e DXF).
Esforços importados do TQS antes do solver próprio (G04T); próprios depois do G07. Começa pela laje maciça.
- [x] L.0 [validação] Aceite do plano da 11.6 e respostas às dúvidas D-130 (ordem e versão), D-131 (fonte dos esforços),
  D-132 (padrão de armação de lajes do escritório) e D-133 (flechas). VALIDADO por Eng. Rodrigo em 12/11/2026 (00h51): plano e propostas das D-130, D-131 e D-133 aceitos; D-132 aguarda as pranchas do escritório
- [ ] L.1 Referência das lajes: critérios de lajes do TQS V22, DXFs de lajes do `REF-TQS\DXF EXEMPLOS` e pranchas do
  escritório resumidos em `docs/desenho/` (especificação, sem copiar arquivos); casos CT-25 descritos
  (12/11/2026: versão 1 em `docs/desenho/LAJES-REFERENCIA.md` com o que já estava extraído, CT-25a a i propostos e
  D-140; faltam os critérios de armação de lajes e a geometria dos DXFs, no computador do Eng. Rodrigo, e as pranchas
  do escritório, D-132)
- [ ] L.2 Domínio de regiões e faixas (sem esforços): direção principal, regiões de positivo, faixas de negativo por
  apoio, continuidade com as vizinhas, bordas livres, furos, rebaixo e espessuras diferentes; comandos com desfazer
- [ ] L.3 Esforços por faixa: integração dos momentos da grelha em faixas, com regra de suavização declarada;
  importados do TQS (listagem da grelha, G04T) e, depois do G07, próprios; oráculo com laje retangular isolada
- [ ] L.4 Flexão por faixa nas duas direções: altura útil por camada, armaduras mínimas e máximas, bitola e
  espaçamento máximos, com oráculo manual
- [ ] L.5 Cortante sem armadura transversal e armadura de cisalhamento; punção (motor do CalcPunc) e colapso progressivo
- [ ] L.6 ELS: flecha imediata e diferida com fissuração (D-133) e abertura de fissuras
  - [x] L.6a (NL.1, frente «Flechas por grelha não linear», 28/11/2026) Armadura real das lajes maciças nas barras da
    grelha não linear (`lajes/armadura_grelha.py`, D-820)
  - [x] L.6b (NL.2) Grelha não linear por incrementos de carga com relaxação e curva carga × flecha
    (`els_grelha.resolver_incremental`, D-821; o `resolver` de hoje não muda até a decisão)
  - [x] L.6c (NL.3) Trocar a secante pela incremental nas flechas de vigas e lajes, com critérios (D-821 decidida em 28/11)
  - [x] L.6d (NL.4) Flecha diferida por laje: αf com ρ′ da armadura real e a idade t0 em critério (17.3.2.1.2) (`lajes/flecha_diferida.py`, D-822)
  - [x] L.6e (NL.5) Fluência dentro da grelha (módulo efetivo Ecs/(1 + φ), φ da Tabela 8.2) como alternativa ao αf (D-823)
  - [x] L.6h Critérios do método da flecha diferida (αf ou fluência na grelha) e da umidade (D-824)
  - [x] L.6f (NL.1b) Armadura real da treliçada e da nervurada (por vigota e por nervura; D-820 item 5)
  - [x] L.6i Diferida das vigas pela fluência na grelha quando o critério pedir (um φ por pavimento, D-826)
  - [x] L.6j Aço real das lajes na grelha das flechas das vigas (D-827)
  - [x] L.6k Curva carga × flecha da grelha não linear (pontos das etapas, linear e fissuração) para o painel do botão Flechas
  - [x] L.6l Fluência por elemento: φ pelo 2Ac/u de cada peça, critério `fluencia_escopo` (D-828)
  - [x] L.6m Desempenho da grelha não linear sem mudar o resultado (cache do estádio II, sem hash por etapa, sem a resolução final repetida)
  - [x] L.6m2 Solver guarda a geometria das barras entre as iterações (cartão: «Reuse geometry in the solver», 28/11)
  - [x] L.6g (NL.6) Uma grelha não linear por pavimento com a armadura real de todas as vigas (D-825; lajes na fila)
- [ ] L.7 Solução de barras, por situação: L.7a positivos em malha; L.7b negativos sobre apoios com comprimento por
  lado e alternância; L.7c bordas livres, furos e cantos; L.7d balanços e lajes rebaixadas; L.7e padronização de
  bitolas e espaçamentos e emendas pelo comprimento comercial; L.7f telas soldadas
  - [x] L.7c1 Laje lisa maciça: negativo sobre os pilares internos sem viga, em faixas de arranjo constante com o
    momento médio da grelha, do momento nulo + al + ℓb, no comprimento padrão (D-1031)
  - [x] L.7c2 Punção da laje lisa maciça com ρ e d pelas barras do negativo sobre o pilar (19.5.3.2) e o colapso
    progressivo pelas barras de baixo que atravessam o pilar (19.5.4, D-495)
  - [x] L.7c3 Armadura contra colapso progressivo na laje lisa maciça: barras de baixo adicionais sobre o pilar
    completando As,ccp, como o TQS (D-495 item 4; hipóteses na D-496)
  - [x] L.7c4 Furo na laje maciça: barras cortadas no furo (tocos até a face menos c) e reforço equivalente dos dois
    lados, ancorado máx(ℓb; 50 cm) além da face (13.2.5.2, 20.2); dispensa da 13.2.5.2 conferida (D-508)
  - [x] L.7c4b Faces do furo fora da dispensa como borda livre (U e 2 barras por face, figura 20.1; Fusco 8.4-h, sem
    diagonais; D-1141)
  - [x] L.7c5 Armadura de canto nos cantos externos das lajes apoiadas (CT-25a): malha de cima as,x/2 até lx/5 das
    faces, completando o negativo de borda (Pinheiro 11.10; D-1140)
  - [x] L.7c6 Furo na maciça: bitola da camada fora do pico junto do furo, com o excesso no reforço (D-1142); chamadas
    encostadas nos cantos do CT-25d (passada final contra texto sobre texto)
- [ ] L.8 Aplicação Lajes no editor gráfico: plantas de positivo e negativo, faixas associadas, chamadas e tabela em
  Romans, edição com reconciliação B/U/N
- [ ] L.9 Lajes em 3D e interferências com vigas e pilares (CT-23)
- [ ] L.10 Demais tipos: lisa e cogumelo, nervurada e treliçada (catálogo D-95); protendida fica no G13
  - [x] L.10n1 Nervurada bidirecional com cubetas, apoiada em vigas, até a emissão (fatia 6, D-500; APROVADA pelo Eng. Rodrigo em 22/11/2026 19h25 Cuiabá)
  - [x] L.10n2 Estribos nas nervuras onde V > VRd1 (19.4.2), faixa na planta positiva e croqui (fatia 7, D-501)
  - [x] L.10n3 Região maciça (capitel) dentro da nervurada apoiada em vigas: flexão por metro, complementar, negativo,
    cortante e detalhe (fatia 8, D-502)
  - [x] L.10n4 Laje lisa nervurada com capitel nos pilares: momento da faixa no capitel, negativo além dele, nervura
    na face, punção (CalcPunc) com C′ e C″ dentro do capitel e detalhe (fatia 9, D-503)
  - [x] L.10n5 Laje lisa nervurada sem viga de contorno: borda livre, pilar rente à borda (G11), faixa maciça com um
    negativo por pilar, punção de borda e canto (D-504)
  - [x] L.10n6 Capitel não retangular (L, T, U, cruz): faixas por direção, negativo da D-503 em toda faixa com m−,
    punção pela borda real do capitel, comando «Capitel poligonal» (D-505)
  - [x] L.10n7 ρ da punção pelas barras do capitel; armadura de borda livre da maciça (20.2, com a L.7c)
    - [x] L.10n7a ρ e d da punção pelas barras de cima do capitel, na largura do pilar + 3d (19.5.3.2, D-506)
    - [x] L.10n7b Laje maciça com borda livre: U e 2 barras de canto (20.2, figura 20.1), como a L.10n5 (D-507)
- [ ] L.11 [validação] Aceite do G10L: CT-05, CT-23 e CT-25 contra o TQS, com tolerâncias aprovadas antes

## Fase Q — Blocos sobre estacas (PLANEJAMENTO 11.7, ADR-0010, gate G10B, pedido de 12/11/2026)
Proposta em `docs/blocos/PROPOSTA-BLOCOS.md`. Reações por vários métodos com comparação e convergência, bielas e
tirantes 3D gerados e editáveis, verificações, visualizador do bloco isolado em 2D e 3D, detalhamento em DXF.
Dúvidas D-200 a D-219.
- [x] Q.0a [validação] Ordem de entrega. VALIDADO por Eng. Rodrigo em 12/11/2026 08h38: "Bloco rígido completo
  primeiro" (o código começa pelo bloco rígido)
- [x] Q.0b [validação] Aprovação do ADR-0010 e respostas às D-200 a D-211 (D-209 respondida em 12/11/2026 08h40;
  ADR-0010 APROVADO por Eng. Rodrigo em 12/11/2026 09h03; faltam as dúvidas); dúvidas D-200 a D-211 confirmadas em 28/11/2026 (D-208 segue para os livros)
- [x] Q.1 Referências: critérios de blocos do TQS V22 (prints das telas; os .DPS são cifrados), DXFs de blocos do
  escritório (D-209), prancha `Fun_4_4_Armacao_de_blocos.DWG` do TQS e livros com edição e página (D-208), resumidos
  como especificação de desenho e lista de oráculos, sem copiar arquivos
  Feito em 28/11/2026: `docs/blocos/CRITERIOS-TQS-BLOCOS.md` (telas do TQS, docs.tqs.com.br, lista de oráculos)
- [x] Q.2a Contrato de cálculo em `estructo/fundacoes/blocos/contrato.py` (bloco, estacas, pilares, esforços,
  carregamento, peso próprio; kN e m; convenção igual à da frente de pilares)
- [x] Q.2b1 Bloco e estacas como elementos do modelo: arquivo de projeto, comandos de domínio, validação, ligação com os
  pilares, conversão para o `contrato.Bloco` e 3D (D-216)
- [x] Q.4f Combinação só com as permanentes (NBR 8681, 5.1.3.1), achado da frente de Análise
- [x] Q.2c Critérios dos blocos no catálogo, categoria Fundações (regra geral do Eng. Rodrigo, 13/11/2026): espaçamento
  mínimo, folga de borda, eficiência de grupo, fator horizontal, β, tg θ mínima, distribuição, pele (consumo, wk, φ),
  φ do tirante e do d'; escolhas (método de reações, estacas sem tração, solução da treliça, tirantes) com os tipos
  do P.8a; `blocos/criterios.py` lê os valores efetivos e a envoltória já os usa (inclusive o método de reações)
- [x] Q.2c2 Ligar β, tg θ, distribuição, pele, φ e solução/tirantes da treliça às chamadas da treliça, dos
  complementares e da ancoragem pela tela (os critérios de escolha já estão no catálogo, com os tipos do P.8a)
- [x] Q.2b2 Tela: lançar o bloco na planta de fundação sob um ou vários pilares (arranjos de 1 a n estacas), desenho em
  planta, painel pelo domínio e captura (D-245)
- [x] Q.2b5 Fundações › Associar pilares (Eng. Rodrigo, 13/11/2026): a barra de comando pede os pilares (caixa ou
  Shift soma, ao menos dois); Enter ou botão direito abrem a janela com o tipo e as dimensões (com a prévia); Aplicar
  insere o bloco associado. A sapata associada fica bloqueada na janela até a sapata ser elemento do modelo
- [x] Q.2b3 Editar o bloco lançado: dois cliques abrem a janela do Q.2b4 preenchida (`parametros_do_bloco`) e Aplicar
  refaz estacas, contorno e altura pelo comando `alterar`, mantendo posição, ângulo e pilares (desfazer); arrastar
  (Mover) e girar (Rodar) pelos comandos de domínio (pedido do Eng. Rodrigo, 13/11/2026)
- [x] Q.2b6 Classificar os erros e avisos dos blocos na Central de avisos e erros (regra geral do Eng. Rodrigo,
  13/11/2026: só erro grave de consistência bloqueia o processamento; bloco que não atende vai para a Central):
  `fundacoes.blocos.calculo.calcular_bloco` (cálculo completo sem tela) e `fundacoes.blocos.central.avisos_de_blocos`
  (BLO-01 a BLO-11, erro ou aviso, nunca erro grave); o Processar junta as listas no P.13c
- [x] Q.2b4 Fluxo de lançamento do Eng. Rodrigo (13/11/2026): o botão abre a janela das dimensões (estacas, arranjo,
  diâmetro, espaçamento, folga, altura); Aplicar passa à planta, que pede o pilar ou os pilares (caixa ou Shift soma);
  Enter ou botão direito inserem o bloco (sai a lista de pilares da janela)
- [x] Q.3a R1 Nokkentved: método do FundaCalc `blocos/` reescrito em kN na convenção do contrato (a `Convencao` do
  TQS fica no leitor do Q.4); oráculos à mão no teste
- [x] Q.3a2 Oráculo de livro (edição e página) para 3 e 4 estacas no R1 e no R2, depois da D-208 (só bibliografia
  técnica robusta, regra de 12/11/2026; trabalhos acadêmicos e cursos são só conferência; fontes em
  `docs/blocos/REFERENCIAS-BLOCOS.md`)
  (28/11/2026: Alonso, *Exercícios de fundações*, p. 87–88, 6 e 8 estacas com momento nas duas direções; o
  livro não traz exemplo de 3 ou 4 estacas com momento, e o método é o mesmo para qualquer n)
- [x] Q.3b R2 bloco rígido de 6 GL (Schiel): estacas inclinadas e de rigidez diferente, mola transversal na cabeça,
  carga sem rigidez declarada como não absorvida; teste R2 = R1 nas hipóteses do R1
- [x] Q.3b2a R2: estaca que não resiste à tração (iteração do conjunto ativo)
- [x] Q.3b2 R2: cabeça engastada (rigidez à rotação)
- [x] Q.3c R3 grelha sobre molas no kernel do ADR-0009 (`blocos/grelha.py`): faixas pela área do contorno, I = b·h³/12
  e C = b·h³/6 (Hambly 1991), estacas como molas com a rigidez informada (D-207, sem inventar rigidez), seção do pilar
  rígida, peso próprio exato por células, sem tração; opção "Grelha sobre molas (R3)" no critério e no visualizador.
  Passo padrão h/2 provisório até o Q.3f; sem deformação por cortante (D-181)
- [x] Q.3d R4 placa sobre molas (`blocos/placa.py`): porta do ACM do SapataCalc em malha retangular não uniforme pelas
  estacas e pelo contorno, estacas como molas com a rigidez informada (D-207), pressão linear sob o pilar e peso
  próprio com resultante exata, sem tração; opção "Placa sobre molas (R4)" no critério e no visualizador. Passo h/2
  provisório até o Q.3f; contorno não retangular com rigidez pela fração de área; placa delgada (MITC4 no Q.7)
- [x] Q.3e R5 sólido 3D elástico próprio (patch test, cubo, viga) e estacas como barras ou molas (`blocos/solido.py`,
  #556: patch do campo linear, viga de Timoshenko, Bavaresco 2016, estacas como molas em discos rígidos; 27/11/2026)
- [x] Q.3f Quadro comparativo de reações (R1 a R4) e convergência de malha (Richardson), tolerâncias aprovadas em
  14/11/2026 (1 %; 5 % e 10 %): `blocos/comparacao.py`, quadro por combinação ELU no cálculo completo (com a rigidez das
  estacas informada) e aviso BLO-15 na Central; a tela do quadro fica no Q.8b (comparação lado a lado)
- [x] Q.4a Casos de carga e combinações à vista (ELU, característica, frequente, quase permanente), com as parcelas,
  peso próprio do bloco desfavorável e favorável (D-205, D-206, D-215)
- [x] Q.4b Leitor dos esforços de fundação do TQS (`ESFORCOS-ATUANTES.TXT`/`PORLID.TXT`) com a `Convencao`, tf → kN
- [x] Q.4c Envoltória das reações por estaca, com a combinação que governa, e a verificação geotécnica G1 (D-201)
- [x] Q.4e Desaprumo como o TQS combina (D-215, CT-D1-0): ψ = 1 em todas as combinações, 16 pares vento × desaprumo,
  Desaprumo n com a direção do Vento n
- [x] Q.4d Peso do solo sobre o bloco e cargas do processamento do Estructo (envoltória do edifício, depois do
  G04/G07, com o Q.2b e a frente de pilares). Solo γs·hs (critério `blocos_gama_solo` 18 kN/m³; altura pelo desnível
  do topo ou informada) junto do peso próprio em todos os motores; as cargas do processamento já vinham do D-650 (D-700)
- [x] Q.5a B1 Blévot (2, 3 e 4 estacas); oráculo à mão no teste
- [x] Q.5a2 B1: oráculo de bibliografia técnica robusta com página (critério original do Q.5a e do G10B), depois
  da D-208
  Feito em 28/11/2026: IBRACON v. 2 (2023), Exemplo A p. 405–408 (2 estacas) e eq. 14.76–14.93 (3 e 4 estacas), D-701
- [x] Q.5b B2 CEB-70 (seções S1 e S2): `blocos/ceb70.py`, um pilar; S1 com M1, altura útil ≤ 1,5·c, As pela flexão
  de viga e regra de 1/5; S2 com posição (d/2, face por estaca próxima ou bloco alongado), T2, b2 e h2; limite do
  cortante pendente da D-248 (sem veredito até a resposta; limite pela hipótese da D-248 no Q.5b2); a tela entra no Q.8b
- [x] Q.5c B3 treliça espacial gerada, um pilar: sub-regiões, nós, bielas, tirantes, solução elástica e por mínimo
  volume de aço; teste B3 = B1 no bloco simétrico (D-200, D-202, D-203); 4 estacas com momento por
  equilíbrio dos nós à mão (geometria de Gomes 2015, que é só conferência); antecipa parte do Q.5d (dois
  pilares com pilar-parede, tirante superior) sem cobri-lo
- [ ] Q.5j Métodos do TQS para paridade (docs.tqs.com.br, id 3870): Fusco A e B (Fusco 1994, pp. 344–346; θ > 34°),
  bielas e tirantes dos Comentários do Ibracon à NBR 6118:2014 (2015) e o critério de Blévot θ > 45°; opções de
  seção do pilar (quadrado equivalente, retangular, nenhuma); oráculo só com o livro (D-208)
  - [x] Q.5j1 B1 Blévot (IBRACON v. 2, 2023, 14.4.3 a 14.4.5) no quadro de armaduras do visualizador, com o critério
    θ de 45° a 55° (NÃO ATENDE na nota) e a seção do pilar no critério `blocos_secao_pilar_b1` (D-702)
  - [x] Q.5j2 Fusco A e B no quadro de armaduras, 2 estacas (Fusco, Técnica de armar, 2ª ed. 2013, cap. 11; critério
    blocos_taxa_pilar_fusco; D-703; captura em docs/capturas/Q.5j2-fusco-a-b.png)
  - [x] Q.5j3 Fusco A e B pela leitura do TQS (rodada do CT-B3 no TQS V26, fórmulas da página id 3870): espraiamento a
    45°, z = d − x/2, x do A pela fórmula do TQS, x ≤ 0,5·h, γn no x (D-703; γn na armadura na D-704)
  - [x] Q.5j4 γn = 1,2 nos esforços de dimensionamento dos blocos (critério `blocos_gama_n`, D-704 decidida 29/11):
    treliça, nós, complementares, fendilhamento e bloco flexível; reações, geotecnia e ELS sem γn
  - [x] Q.5k5 B3 do quadro de armaduras pela soma por corte (tirantes radiais do 2-1-2 entram; CT-B2-h80 4,80 → 8,37
    contra 7,87 do TQS sem o 1,25); multiplicador 1,25 da malha na D-705
  - [x] Q.5k6 multiplicador 1,25 da malha uniforme dos blocos fora de grade (critério `blocos_mult_malha`, D-705
    decidida 29/11; Blévot 1967, malha ≈ 80 % da ruptura)
  - [x] Q.5k7 [validação] braço da treliça como o MBT do TQS (z = d − x/2, x pela tensão do pilar a 45°; critério
    `blocos_braco_bielas`, D-706): CT-B1/B2/B3 a 2 % do TQS (o fyk em kgf do TQS); aprovado 30/11
  - [x] Q.5k8 [validação] força equivalente com o momento do pilar no x do MBT (FEq − PP = n·Rmáx) e Blévot como o TQS
    (D-702 respondida: ap de cada opção, padrão «retangular»; 1,15 da eq. 14.67 do IBRACON nas 2 estacas; θ pela
    diagonal no pilar retangular de 4 estacas); oráculo nas listagens da rodada F0 a F7 da ponte TQS (30/11); aprovado 30/11
- [ ] Q.5h CSFM (campos de tensão compatíveis, Kaufmann et al. 2020) como método de comparação: 2D primeiro, depois 3D
  - [x] Q.5h1 núcleo 2D do CSFM (`fundacoes/blocos/csfm.py`): leis da cap. 3 (ηfc eq. 3.1, TCM eq. 3.2/3.3, ρcr eq.
    3.5), Q4 de estado plano com fissuras rotacionais e barras embutidas, carga última por controle de carga; oráculos
    das seções 4.2 (espaçamento de fissuras) e 4.3 (compressão uniaxial, 10 000 kN/m) do livro; hipóteses em D-708
  - [x] Q.5h2 viga-parede de Schlaich (seção 5.2 do livro, modelo 4 com aderência perfeita, 3 626 kN) como oráculo
    (30/11: controle por deslocamento, kc2 da Fig. 3.1e (D-708 a) e TCM com ρef pela Fig. 3.3; 3 805 kN na malha de
    0,20 m e 3 555 kN na de 0,10 m, a 5 %)
  - [x] Q.5h3 CSFM no quadro de comparação dos blocos (seção vertical pelo eixo das estacas): 2 estacas, um pilar
    (qualquer forma, centrado ou não), botão «Calcular CSFM 2D», As necessária e λu com a As do B1 e do B3 (30/11)
  - [x] Q.5h4 CSFM 3D: núcleo H8 (fissuras rotacionais em 3D, barras no espaço, D-711) e o bloco inteiro
    (`csfm_bloco.modelo_3d`, qualquer número de estacas verticais, um pilar de qualquer forma), com a busca da As (30/11)
  - [x] Q.5h5 linha do CSFM 3D no quadro de armaduras (cálculo em segundo plano, minutos), vários pilares (carga
    proporcional), ρef automático pela Fig. 3.3 (a comparação com ensaios passou para o Q.5h6) (05/12: controle pelo
    deslocamento generalizado com P incógnita, momentos na placa do pilar, botão «Calcular CSFM 3D» com andamento,
    `csfm.rho_ef_linhas` e D-713)
  - [ ] Q.5h6 conferência do CSFM contra ensaios de blocos de 2 e 4 estacas (Delalibera 2006, Mautoni, Blévot e Frémy
    1967; Miguel 2000 é de 3 estacas: entra se o 3D ganhar 3 estacas), materiais medidos e sem coeficientes
    - [x] Q.5h6a roteiro (`csfm_ensaios.py`, `tools/csfm_ensaios.py`) e parada do controle por deslocamento que não toma
      a queda da fissuração por pico
    - [x] Q.5h6b Delalibera (2006), 10 blocos de 2 estacas sem excentricidade: tabela, rodada 2D e 3D, quadro
      Pu,ensaio/Pu,CSFM ao lado de Blévot e testes (D-712); tirante do 3D espalhado na largura da estaca (D-711)
    - [x] Q.5h6c Miguel (2000), 9 blocos de 3 estacas: tirante sobre os lados do triângulo no 3D, bloco de cantos
      cortados, chaves da malha quase coincidentes unidas; quadro e testes
    - [x] Q.5h6d blocos de 4 estacas de Blévot e Frémy (1967), série 4N em escala real (8 blocos, anexo 4): malha
      central e barras nas diagonais no 3D, quadro e testes (D-714)
    - [ ] Q.5h6e séries em escala reduzida de Blévot e Frémy (anexos 4 a 6: 51 blocos de 4 estacas, 45 de 3 e 12 de
      2) e 2 estacas de Mautoni (1972), quando houver os dados
  - [x] Q.5h7 D-711 fechada (05/12): critérios de parada do livro (3.6.7) no `csfm.calcular`; sensibilidade do 3D
    (kc2 pelas duas trações −0,2 a −0,6 %, ρef ×½/×2 ±2,5 %) e estudo de malha (sem convergência até h/12: a h/8 é
    calibração contra os ensaios); nota do quadro
- [ ] Q.5i Stringer-panel (van de Graaf 2006) como método de comparação, se o Q.3f mostrar ganho
- [x] Q.5d B3 com vários pilares, pilar de qualquer forma, pilar parede discretizado e estaca inclinada (D-204);
  estaca tracionada com suspensão e parte tracionada do pilar com arranque (oráculos à mão no teste)
- [x] Q.5d3 Arranque do pilar pelo dimensionamento do pilar (D-204 respondida): força e posição das barras
  tracionadas vindas da frente de pilares (Fase U) no lugar da tensão linear da seção não fissurada (D-244)
- [x] Q.5d4 Compressão do pilar pela zona comprimida do ELU vinda do contrato do pilar (`ArranquePilar.zonas`, D-244
  decidida): parábola-retângulo integrada por sub-região, desconto do concreto nas barras e ajuste estático final
- [x] Q.5d2a Bloco todo tracionado: arranque do pilar até a cota do tirante, bielas até o topo das suspensões das
  estacas e tirante superior (caminho espelhado do Q.5d)
- [x] Q.5d2b Treliça com momento não absorvido em bloco de vários pilares: vai às vigas de travamento, rateado pela
  contribuição de cada pilar (hipótese da D-210 e D-246, critério `blocos_momento_nao_absorvido`: travamento ou recusar)
- [x] Q.5d2 Estaca de seção poligonal (contrato) e treliça com estacas de cabeça engastada (Q.3b2)
  - [x] Q.5d2a Estaca de seção poligonal convexa no contrato (`estaca_poligonal`, área, alcance, largura, lado) e nas
    verificações (nó e ancoragem da treliça, CEB-70 S2 e 6.4, faixa sobre a estaca, borda, Nokkentved), D-251
  - [x] Q.5d2b Treliça com estacas de cabeça engastada (Q.3b2): momento da cabeça como binário de forças verticais
    no nó da estaca, braço interno z = 4S/A, diagrama retangular (D-252); estaca inclinada engastada recusada. A vista 3D desenha
    a estaca poligonal como cilindro de mesma área até o Q.8b
- [x] Q.5k Robustez da treliça B3 (D-247, recomendações a e b do estudo, padrões provisórios até a rodada de testes):
  estaca sob o pilar com carga direta de todos os nós do pilar; altura automática pela maior entre a D-211 e a do
  ângulo das bielas (critério `blocos_tg_altura`); seção sem direção principal dividida pelos eixos do bloco
- [ ] Q.5k2 Bloco rígido que ainda não fecha (D-247 c): o erro BLO-04 na Central já sai (Q.2b6); falta a
  redistribuição entre os quartos do pilar (limite inferior), só depois da rodada de testes
- [x] Q.5k3 Incluir no roteiro CT-D de blocos os dois casos do estudo da D-247 (4 estacas com pilar 20 × 80 e Mx;
  5 estacas com My), com h = 0,60 e 0,80 m, para comparar com o TQS V26
  (28/11/2026: `docs/validacao/blocos-d247/`, gerado por `tools/validacao_blocos_d247.py`; aguarda a rodada no TQS)
- [x] Q.5k4 Bloco de 2 estacas (CT-B3) no mesmo roteiro, com B1, Fusco A e Fusco B nos resultados, para conferir a
  D-703 no TQS (29/11/2026)
- [x] Q.5e Edição da treliça (ligar, desligar e acrescentar barras) pelos comandos de domínio (`editar_trelica_bloco`,
  `limpar_edicao_trelica`; edição guardada no bloco e aplicada em toda combinação); a tela de edição fica para o Q.8b
- [x] Q.5f Verificação dos nós (CCC, CCT, CTT), ângulos e ancoragem dos tirantes, arranques e suspensões (D-240);
  aba "Nós e ancoragem" no visualizador
- [ ] Q.5g B4 integração de tensões do sólido e B5 otimização topológica, para comparar e visualizar
  - [x] Q.5g1 B4: tirante do fundo pela integração das tensões do sólido, na largura toda e por faixa de linha de
    estacas (`blocos/integracao.py`, D-651), com oráculo da flexão linear à mão
  - [x] Q.5g2 B4 no visualizador do sólido e no quadro ao lado da treliça (B3) e do CEB-70 (B2), depois do #635
  - [x] Q.5g3 B5 otimização topológica, só para comparar
    - [x] Q.5g3a Motor SIMP sobre a malha do sólido (`blocos/topologia.py`): densidade por elemento, p = 3, filtro de
      densidade, critério de otimalidade, volume pela fração pedida; carga só dos pilares e regiões do pilar e das
      estacas cheias (hipóteses); oráculos: escala da densidade uniforme, diferença central e caminho de carga do
      bloco de 4 estacas
    - [x] Q.5g3b B5 na janela do sólido: aba «Topologia (B5)» (fração de volume, elementos com ρ ≥ limite coloridos
      pela densidade, cálculo fora da linha da interface) e aba «Treliça na topologia (B5)» com a densidade média ao
      longo de cada barra da treliça B3 (`topologia.densidade_nas_barras`); captura em
      docs/capturas/Q.5g3b-topologia-b5.png
- [x] Q.6a Armaduras complementares (distribuição, exigência de suspensão, laterais e superior) e pressão de contato
  sob o pilar (21.2.1) (D-241)
- [x] Q.6b Armadura de pele das faces laterais e do topo por Araújo (2012), quantidade da 22.7.4.1.5 (D-241)
- [x] Q.6c Efeito de grupo das estacas (G3, Converse-Labarre) e espaçamento (parte do E13) (D-242); a tração na estaca
  (G2) já sai na envoltória do Q.4c
- [x] Q.6e Abertura de fissuras nos tirantes (S1, 17.3.3.2) com a tração das combinações frequentes pela treliça;
  a ligação à Central e à armação adotada fica com a do fendilhamento (Q.6d)
- [x] Q.6f Geometria mínima (E13): embutimento mínimo da estaca e altura mínima do bloco como avisos BLO-13
  (D-653: 5 cm e 0,40 m, critérios `blocos_embutimento_min` e `blocos_altura_min`)
- [x] Q.6g Fendilhamento sob o pilar conferido com a pele (D-652 «conferir primeiro», hipóteses da D-654) em toda
  combinação ELU do bloco com vários pilares, mesmo sem treliça; Central BLO-20 com os estribos horizontais que faltam
- [x] Q.6e2 Fissuração na Central com a armação adotada: combinações frequentes da análise no bloco, barras da faixa
  (ou da malha uniforme), wk,lim da Tabela 13.4 pela CAA do edifício, BLO-21
- [x] Q.6e3 Fissuração do bloco flexível pelo modelo sólido: maior momento positivo de serviço das seções de flexão
  nas combinações frequentes, estádio II com a malha uniforme, wk de 17.3.3.2 (`fissuracao.verificar_flexivel`, BLO-21)
- [x] Q.6g2 Estribos fechados em volta do pilar contra o fendilhamento no detalhe do bloco maior (D-666)
- [x] Q.6g5 Fendilhamento só como erro grave na Central (BLO-20), sem armadura detalhada; estribos da Q.6g2 retirados (D-698)
- [ ] Q.6 Verificações complementares restantes: G4 (D-201), arranque do pilar, fendilhamento,
  estaca tracionada, geometria mínima, travamento (D-210), fissuração
- [ ] Q.7 Bloco flexível (D-247 d; o Eng. Rodrigo ainda vai analisar o bloco flexível com calma: o método todo é
  provisório, a discutir na rodada de testes): classificação (D-211); placa espessa MITC4 (casca do ADR-0012) sobre as molas das
  estacas como método principal, grelha sobre molas (R3) como comparação e paridade com o TQS; flexão por faixas
  (Wood-Armer), cortante e punção do pilar e das estacas (motor do CalcPunc); na transição, treliça e placa, vale a
  maior armadura (padrão provisório)
  - [x] Q.7a Bloco flexível no processamento global (D-650): classificação pela D-211 (critério `blocos_flexivel`),
    sólido em todas as combinações ELU por superposição, malha inferior e armadura superior no detalhe, BLO-16 a
    BLO-18 na Central, «Sólido 3D e tensões…» nos Resultados; capturas docs/capturas/q7a-flexivel-*.png
  - [x] Q.7b Bloco sob vários pilares do pórtico à emissão, com oráculo; solução mais rápida do sólido
  - [x] Q.7c Placa (R4) e grelha (R3) sobre molas × sólido no flexível; casos novos de vários pilares para outros
    programas
- [x] Q.8a Visualizador do bloco isolado, primeira versão: 3D (VTK) e planta com bielas e tirantes em cores
  (espessura ∝ |F|), cargas e reações, escolha de combinação, método de reações e solução da treliça, tabelas de
  reações com envoltória e geotecnia, de barras com As e de avisos (captura em docs/capturas/Q.8a-visualizador-bloco.png)
- [x] Q.8b1 Fundações › Calcular bloco: o bloco selecionado na planta abre o visualizador com a geometria do modelo e
  os esforços característicos por pilar e caso, nas unidades de apresentação (tf); os do processamento entram no Q.4d
- [x] Q.5b2 CEB-70: limite Tm da S2 (6.3.2) pela hipótese conservadora da D-248, achada nas referências (fator 0,25,
  MPa e MN do exemplo do tradutor, Macedo 2022, p. 62; γb = 1,5 fora da raiz); taxa T2/Tm e veredito com o aviso da
  hipótese
- [x] Q.5b3 CEB-70: cortante local junto às estacas (6.4), Rm = 0,12/γb·b2'·h2'·√fck com a leitura da D-248 confirmada
  (γb = 1,5 fora da raiz), em todas as estacas, com veredito e aviso
- [x] Q.8b2 Aba "Comparação de métodos": reações por estaca R1 a R4 (malha h/8, extrapolada, convergência e
  diferença contra o R2, do Q.3f) e armadura inferior principal B3 × B2 (CEB-70) lado a lado, na mesma base de carga
  da treliça, com o motivo de cada método fora do domínio (captura em docs/capturas/Q.8b2-comparacao.png)
- [x] Q.8b3 Planta com o aproveitamento das estacas em cor: R/adm da envoltória (escala verde → âmbar até 1,0,
  vermelho acima), taxa e combinação crítica no rótulo, legenda e camada própria (captura em
  docs/capturas/Q.8b3-aproveitamento-estacas.png)
- [x] Q.8b4 Aba "Edição da treliça" no visualizador (a tela que faltava do Q.5e): ligar, desligar e acrescentar barras
  entre estacas, pilares e nós, remover uma edição (comando `remover_edicao_trelica`) ou voltar à automática; a barra
  escolhida em Bielas e tirantes preenche os extremos e pode ser desligada direto; no bloco do modelo, pelos comandos de
  domínio com desfazer, com o nome do pilar na tela e o id interno no modelo (captura em
  docs/capturas/Q.8b4-edicao-trelica.png)
- [x] Q.8b5 3D do visualizador com o tipo dos nós (esfera na cor da classe CCC, CCT ou CTT da verificação dos nós,
  Q.5f; um rótulo por pilar com a maior taxa e rótulo só nos nós de estaca que não atendem, sem sobreposição) e
  os eixos x, y, z do bloco; camadas próprias e legenda (captura em docs/capturas/Q.8b5-tipo-dos-nos.png)
- [x] Q.8b6 Cortes 2D do visualizador: «Vista 2D» com planta, corte x–z e corte y–z na mesma vista (bloco, arranque,
  estacas com o fuste, todas as barras projetadas, rótulos sobrepostos juntos «28,9 / 40,9», barra perpendicular ao
  plano como ponto sem rótulo), cotas da largura e da altura (captura em docs/capturas/Q.8b6-cortes-2d.png)
- [x] Q.8b7 «Por quê?» das barras da treliça (PLANEJAMENTO 7.3): clique na barra no 3D escolhe a linha da tabela;
  botão «Por quê?» (canto das abas) ou duplo clique abrem a árvore: combinação, reações, solução e resíduo, equilíbrio
  dos dois nós com a soma conferida fora do solver, geometria, As = T/fyd (12.4.1) ou tensões da biela contra
  fcd1/fcd2/fcd3 do nó (22.3.2); «Copiar» em texto (`blocos/por_que.py`; captura em docs/capturas/Q.8b7-por-que.png)
- [x] Q.8b8 Planta com cotas (cadeia das estacas e total, em x acima e em y à esquerda; camada «Cotas», que vale
  também nos cortes) e troca do rótulo das estacas entre a reação da combinação e a envoltória (máx e mín com a
  combinação de cada uma) (captura em docs/capturas/Q.8b8-cotas-envoltoria.png)
- [x] Q.8b9 Cores das vistas do bloco (planta, cortes, 3D e lançamento) em tokens do tema (`bloco_*` em
  `estructo_ui.tema.Cores`, claro igual ao de antes, escuro próprio); ficam no domínio só as cores com significado
  (compressão, tração, classes dos nós, aproveitamento) (captura do escuro em docs/capturas/Q.8b9-cores-tema-escuro.png)
- [x] Q.8b10 «Por quê?» dos nós (classe pela 22.3.2 com as barras ancoradas, limite com αv2 e fcd, tensão governante
  entre as bielas e a pressão de contato, taxa, equilíbrio do nó) e das reações (método, parcelas do R1, força e
  momento na cabeça, equilíbrio vertical conferido fora do método); o botão segue a aba à vista (captura em
  docs/capturas/Q.8b10-por-que-nos-reacoes.png)
- [x] Q.8b11 Campo de tensões no visual do All-Block: clique num ponto do sólido lê o nó mais próximo (campo
  escolhido, compressão σ3 e tração σ1, em MPa, e a posição) com marcador e texto que segue a câmera; barra de cores
  clicável (um clique apaga ou devolve a faixa, dois cliques deixam só ela e as de cima, e o seletor «Apagar k de 10
  faixas» acompanha) (capturas em docs/capturas/Q.8b11-leitura-ponto.png e Q.8b11-faixas-clicaveis.png)
- [x] Q.8b12 Campo de tensões na apresentação do mapa topológico (B5), com cores próprias (pedido do Eng. Rodrigo,
  28/11): escala azul → vermelho, isolinhas cinza nos limites das faixas, faixas apagadas recortadas dentro dos
  elementos e suavizadas (camadas aninhadas, as de fora semitransparentes), notas abaixo da barra («além de …: cor do
  fim», «k de 10 faixas apagadas»), tensões principais em traços curtos de comprimento inteiro com a cor até o
  percentil 98 e barra própria, casca clara da principal sobre o concreto em sombra (captura em
  docs/capturas/Q.8b12-campo-como-mapa-topologico.png)
- [x] Q.8b13 Barra de cores como a das referências: hachura nas faixas apagadas, marca do fcd (D-699) na compressão
  (acima da escala vai para as notas) e botão «Mostrar todas as faixas» (captura em
  docs/capturas/Q.8b13-barra-hachura-fcd.png)
- [x] Q.8b14 Aba «Tirante no corte × Blévot» na janela do bloco flexível (painel das referências do All-Block):
  γf·tração do sólido abaixo do centro de um corte vertical contra o tirante de Blévot com Nd = γf·P (automático para
  um pilar no centro de 2 ou 4 estacas em quadrado; à mão pela fórmula de 2 estacas), razão sólido/Blévot
  (`blocos/tirante_corte.py`; captura em docs/capturas/Q.8b14-tirante-corte-blevot.png)
- [ ] Q.8b Visualizador: cortes 2D, comparação de métodos lado a lado, verificações (Q.5f/Q.6), campos de tensão no
  visual do All-Block, ligação com a janela principal (bloco escolhido na planta de fundação); planta com o
  aproveitamento das estacas em cor, cotas e troca combinação/envoltória; 3D com triedro, tipo dos nós (CCC/CCT/CTT,
  com o Q.5f) e seleção de barra com o "Por quê?"; rótulos sem sobreposição; cores da vista em tokens do tema
- [ ] Q.9 Solução de barras e DXF fiel aos do escritório, com as peças da Fase P (depois da P.3g e da P.5)
  - [x] Q.9a Solução de barras do bloco retangular no modelo do escritório (`blocos/armacao.py`): pele, malhas
    superior e inferior em U, faixas sobre as estacas (22.7.4.1.1), arranque e estribos; numeração e tabela pelo
    `desenho.tabela_aco`; regras de medida deduzidas do modelo (D-249)
    - [x] Q.9a1 Opção `folgas_3d` (D-384, desligada por padrão): pele por fora das malhas, camada de dentro depois
      da dobra da de fora e superior por dentro da inferior, para o 3D do editor sem choque de barras; o padrão
      continua o modelo do escritório até o Eng. Rodrigo decidir
    - [x] Q.9a2 `folgas_3d`: folga ah no canto da superior x e maior bitola da direção (malha e faixas) nas folgas
      (revisão do 3D, D-384)
    - [x] Q.9a3 `folgas_3d`: superior x depois da dobra da superior y recuada (2b) e faixa nos vãos da malha (5)
  - [x] Q.9b Desenho do detalhe (planta, cortes A-A e B-B, dobras, chamadas) com as peças da Fase P, nos níveis das
    camadas do modelo (`aplicacoes/bloco_desenho.py`); formato de texto do escritório nos ferros (ponto decimal,
    chamada completa, grupos "2x3" pelo campo `Ferro.grupos`); sem tabela no detalhe (tabela geral da folha); captura
    em docs/capturas/Q.9b-detalhe-bloco.png
  - [ ] Q.9d DXF do detalhe idêntico ao modelo: linhas tracejadas da planta, alturas de texto do modelo (5,0 e 5,5)
    e as diferenças da captura listadas na entrada do Q.9b; cotas de altura dos cortes como o modelo, um corte com a
    altura do bloco e o embutimento, o outro a partir do topo do embutimento (D-249). Formato: R2018 com os níveis da tabela de conversão
    (D-249, pergunta 4, respondida em 14/11/2026: sem R12, sem os símbolos do TQS e sem as camadas COTAS e VIGAS)
  - [x] Q.9e Detalhe de blocos no formato da prancha de locação/armação de fundações que o Eng. Rodrigo mandou em
    15/11/2026 (privado/REF-PRANCHAS, fora do repositório), com as cores do PDF exatamente iguais; camadas, cores e
    folha comuns vêm do Emitir (PR #467), o desenho interno do bloco é desta frente
    - [x] Q.9e2 Bloco sobre uma estaca (`fundacoes/blocos/uma_estaca.py`): N1 estribos horizontais pelo fendilhamento
      T = 0,25·Nd·(1 − a/b) (Mörsch; NBR 6118, 21.2), N2 e N3 estribos verticais ø10 pelas medidas da prancha 005;
      regras e hipóteses na D-250; teste com cálculo manual
    - [x] Q.9e3 Desenho do bloco sobre uma estaca no formato da prancha 005 (planta, cortes A-A e B-B, dobras,
      chamadas), `aplicacoes/bloco_uma_estaca_desenho.py`; captura em docs/capturas/Q.9e3-bloco-uma-estaca.png
    - [x] Q.9e1 Camadas, cores e títulos da prancha 005 no detalhe (níveis com nomes pelas categorias do P.7m3: pilar
      hachurado em HACHURA por baixo, eixos e lastro em INDICACAO, barras cortadas em LINHACOTA, nome em TITULOS,
      PLANTA/CORTE/escala em TEXTARM); captura docs/capturas/Q.9e1-camadas-005.png
    - [x] Q.9e4 Lastro sob os cortes do bloco de várias estacas (da face do bloco à da estaca e entre as estacas, como
      o modelo do escritório; hachura a 45° da prancha 005, em INDICACAO); captura docs/capturas/Q.9e4-lastro-blocos.png
    - [x] Q.9e5 Tipos de linha da prancha 005 nos detalhes de blocos pelo nome do nível (P.7q): estaca em planta e
      cabeça embutida tracejadas, eixos (cruz em planta e eixo no corte) em traço-ponto, estaca abaixo do bloco contínua; captura docs/capturas/Q.9e5-tipos-de-linha.png
    - [x] Q.9e6 Dobras dos estribos a 135° (Rodrigo, 15/11/2026) nos blocos com armadura estilo estribo: lado do fecho
      inclinado como a 005/006 (N1 com o topo levantado, N2/N3 com o lado esquerdo aberto) e ganchos de 135° em
      verdadeira grandeza; captura docs/capturas/Q.9e6-ganchos-135.png
    - [ ] Q.9f Blocos maiores no modelo das pranchas 006 e 007 do escritório (Rodrigo, 15/11/2026: "para blocos maiores,
      use essa referência"): leitura em docs/blocos/PADRAO-DESENHO-BLOCOS.md (seção "Blocos maiores"), critério na D-253
      - [x] Q.9f1 Critério "bloco maior" (mais de 4 estacas, D-253) nos critérios de blocos e planta com as barras
        inferiores desenhadas (faixas e malha, uma linha por barra); captura docs/capturas/Q.9f1-bloco-maior-planta.png
      - [x] Q.9f2 Pele em anel de dois U transpassados (croqui com as emendas) no bloco maior; captura
        docs/capturas/Q.9f2-pele-em-anel.png
      - [x] Q.9f3 Cortes do bloco maior: barras das faixas agrupadas sobre as estacas com chamada por grupo e nota de
        espaçamento mínimo quando há duas camadas (a nota fica para quando a armação tiver faixa em duas camadas);
        captura docs/capturas/Q.9f3-faixas-no-corte.png
      - [x] Q.9f3b Toco do pilar no corte como as pranchas 005, 006 e 007 em todos os arranjos (lados de 0,60 cm de
        papel, interrupção de 0,42 a 0,78 cm e eixo tracejado de 0,72 cm)
      - [x] Q.9f5 Faixa em duas camadas quando não cabe numa (NBR 6118:2023 18.3.2.2), colocação 3D com a 2ª camada
        a ø + av e nota "GARANTIR ESPAÇAMENTO…" no corte, como as 006/007; captura
        docs/capturas/Q.9f5-faixa-em-duas-camadas.png
      - [ ] Q.9f4 Perna das faixas e transpasse da gaiola de dois U (ancoragem e transpasse, NBR 6118:2023 9.4.2.4 e
        9.5.2, com oráculo), depois da resposta da D-253
      - [ ] Q.9f6 Faixa aprovada pela armação que não cabe nos vãos reais da malha com folgas_3d (D-384 item 5: a conta
        de `armacao._faixa` supõe a malha na melhor posição; B4 com faixas de 30 cm² nas duas direções dá 2 C1, xfail
        em `test_faixa_em_duas_camadas_sem_colisao_com_folgas_3d`): conferir a faixa nas posições reais da malha
  - [ ] Q.9c Conferência com o modelo do escritório (fora do repositório), detalhe de blocos não retangulares e dos
    tirantes superior, de suspensão e de arranque
    - [x] Q.9c1 Tirante superior entre pilares: As pela maior soma num corte, na malha superior (ou no ramo de cima
      dos estribos do bloco de 2 estacas) com a taxa da faixa sobre o pilar, e ancoragem do nó à face com a aderência
      da 9.3.1 (D-668, hipóteses conservadoras)
    - [x] Q.9c2 Faixa do tirante superior = pilar + d e ponta da malha superior como gancho (α = 0,7), decisões do
      Eng. Rodrigo (D-668)
    - [x] Q.9c3 Estaca tracionada pela espera da estaca (sem peça nova, aviso com a área, ancoragem com gancho α = 0,7,
      D-696) e arranque tracionado aceito com as barras do pilar dimensionadas (Q.5d3)
    - [x] Q.9c4 Ancoragem do tirante entre as bases dos arranques: do nó até a face no sentido oposto ao outro nó,
      menos o cobrimento, φ do tirante, boa aderência (9.3.1 b); sai o aviso «não verificada»
  - [x] Q.9h Blocos de contorno não retangular (triangular do modelo B2=B3=B22, 5 estacas 3-2 e pentágono regular,
    hexágono): malha C=VAR, tirantes por lado em camadas, cinta em duas barras transpassadas, escoras entre estacas
    (D-481); aprovado pelo Eng. Rodrigo em 22/11/2026; capturas docs/capturas/q9h-*.png
  - [x] Q.9i Catálogo de blocos até 24 estacas (Eng. Rodrigo, 22/11/2026): 3 em linha no arranjo do BE25 (SB1),
    3-2-3, 4-3-4 (B13) e as grades do TQS 15, 16, 18, 20 e 24 (D-482); tirantes e gaiolas iguais nas duas direções;
    aprovado pelo Eng. Rodrigo em 22/11/2026; capturas docs/capturas/catalogo-*.png
  - [x] Q.9j Bloco livre (estacas em posição qualquer, Eng. Rodrigo 22/11/2026): arranjo livre com tabela na janela,
    contorno poligonal pela envoltória ou retangular, detalhe pelo arranjo dos poligonais, fluxo do pórtico à emissão
    (D-483 respondida); aprovado pelo Eng. Rodrigo em 27/11/2026; capturas docs/capturas/q9j-*.png
  - [ ] Q.9g Detalhamento padrão de cada elemento de fundação no edifício-modelo (ordem do Eng. Rodrigo de 15/11/2026
    19h07 UTC; esta frente: bloco, estaca, sapata e viga alavanca; a frente Emitir coordena o conjunto)
      - [x] Q.9g1 Blocos do modelo: B1 de duas estacas (005), B2 de seis (bloco maior, 006/007) e B3 de uma estaca
        (estribos); capturas docs/capturas/Q.9g1-modelo-B2-seis-estacas.png e Q.9g1-modelo-B3-uma-estaca.png
      - [x] Q.9g2 Detalhe padrão de estaca na prancha de blocos, exatamente o que sai do FundaCalc (D-254 respondida
        em 15/11/2026: motor de armadura e desenho do FundaCalc), com a tabela de ferros pelo módulo único: FundaCalc
        1.0.1 em estructo/fundacoes/estacas/fundacalc (testes em tests/fundacalc), tradutor
        estructo/fundacoes/estacas/detalhe.py, estacas iguais do pavimento num detalhe (aplicacoes/estacas_do_modelo);
        tipo e comprimento pelos critérios estacas_tipo e estacas_comprimento (D-255, hipótese); captura
        docs/capturas/Q.9g2-prancha-blocos-estacas.png
      - [x] Q.9g3 Conferência do detalhe das sapatas e da VA1 do modelo na prancha (capturas
        docs/capturas/Q.9g3-modelo-S3-associada.png e Q.9g3-modelo-VA1.png); achados nos itens abaixo
      - [x] Q.9g4 Associada pelo motor do SapataCalc (ordem do Eng. Rodrigo de 15/11/2026: usar o motor existente,
        não cálculo novo): núcleo de cálculo do SapataCalc 1.2.1 em estructo/fundacoes/sapatas/sapatacalc com os
        testes de oráculo dele (tests/sapatacalc), tradução do modelo em sapatas/motor.py (flexão nas duas
        direções com as faixas, armadura superior, cortante, punção, bielas, ancoragem e arranque), avisos SAP-12 e
        SAP-13 e a envoltória no detalhe. A S3 do modelo recebe a armadura superior com os esforços do Q.9g5
      - [ ] Q.9g4b Sapata isolada (e de divisa com viga alavanca, `sapatacalc.alavanca`) também pelo motor do
        SapataCalc, com teste de equivalência contra o cálculo atual do P.6i3d5 antes de trocar
      - [ ] Q.9g5 Detalhes do modelo com os esforços da análise (hoje armação de partida, sem esforços: o B2 sai sem
        faixas sobre as estacas), quando a análise do modelo estiver validada (CT-D4)
      - [ ] Q.9h Fatia de blocos (ordem do Eng. Rodrigo de 17/11/2026): bloco de 2 estacas do pórtico à emissão
        (`blocos.processamento`, Dimensionar e Resultados, detalhe com a armação dimensionada) e o pilar sobre o bloco
        com as definições das sapatas (21/11/2026); aguarda o ok visual. D-428 e D-429 abertas
- [ ] Q.10 Memorial do bloco com o método de cada número
- [ ] Q.11 [validação] Aceite do G10B: livros e edifícios de teste com blocos do TQS V22, tolerâncias aprovadas antes

## Fase U — Pilares: solver, dimensionamento e detalhamento (PLANEJAMENTO 11.8, ADR-0011, gate G10P, pedido de 12/11/2026)
Proposta em `docs/pilares/PROPOSTA-PILARES.md`. Núcleo de seção comum, 2ª ordem local por vários métodos com
comparação e convergência, pilar-parede em três níveis, superfície e curvas de interação, detalhamento pelas pranchas de pilares do escritório (D-231).
Começa com esforços digitados. Dúvidas D-220 a D-239 e D-300 a D-319. Exemplos resolvidos de apostila só como comparação (D-235).
- [x] U.0 [validação] Aceite da proposta, do ADR-0011 e das D-220 a D-234 (método de projeto, alcance do método geral,
  pilar-parede, gráficos)
  VALIDADO por Eng. Rodrigo em 12/11/2026: D-220, D-221, D-225, D-233 (09h11), D-231 (09h21, pranchas do escritório), ADR-0011 aceito (09h35)
- [ ] U.1 Referências: especificação de desenho das pranchas do escritório em `docs/desenho/PILARES-REFERENCIA.md`
  (feita em 12/11/2026); bibliografia de oráculos proposta na proposta 1.7 (aguarda aprovação, D-235); critérios de
  pilares do TQS V22 (prints das telas, a pedir quando o U.10 chegar)
- [x] U.2 Núcleo da seção em `estructo/concreto/secao/`: polígonos com furos, barras, concreto C20–C90 (8.2.10.1, com
  ηc da 2023) nos diagramas de ELU e de 2ª ordem (D-223), aço bilinear; integração analítica por Green com tangente e
  fibras de conferência; 30 testes com oráculos fechados (bloco 17/21 e 99/238, quad do scipy para n fracionário)
- [x] U.3 Equilíbrio e ELU da seção: plano de deformação para (N, Mx, My), domínios, superfície de interação, curvas
  Mx-My e N-M, aproveitamento (D-224); oráculos fechados; Kimura e FundaCalc só como comparação
  (`elu.py`, `equilibrio.py`; 22 testes; comparação com Kimura e FundaCalc e desempenho ficam para o U.12)
- [x] U.4 N-M-1/r em qualquer direção, EIsec e κ pela 15.3.1; oráculo fechado (trecho elástico e pontos de domínio à mão)
  (`momento_curvatura.py`; 9 testes; pico da curva de 2ª ordem pela hipótese da D-223)
- [x] U.5 Lance isolado: le, λ, αb, λ1, M1d,mín e envoltória mínima, λ ≤ 200 (Emenda 1); norma aplicada à mão no teste
  (`estructo/pilares/esbeltez.py`; 9 testes; caso d) do αb no U.5b; "M1d,mín altera MB" no U.5c)
  - [x] U.5b Caso d) do αb pela leitura do TQS: αb = 1 só com o maior extremo abaixo do mínimo (D-227)
  - [x] U.5c Opção de paridade "M1d,mín altera MB" do TQS (`altera_mb_tqs`, D-227, D1-3b); padrão "Não altera"
- [x] U.6a Curvatura aproximada (norma aplicada à mão no teste) (`estructo/pilares/pilar_padrao.py`)
- [x] U.6b κ aproximado iterativo e direto (norma aplicada à mão; direto = iterativo convergido) (mesmo módulo; 10 testes
  com o U.6a)
- [x] U.6c Pilar-padrão acoplado a N-M-1/r (oráculo do U.4; consistência com o U.7) (`acoplado_nm1r`; 3 testes;
  a consistência com o método geral fica no U.7)
- [x] U.6d Flexão oblíqua: 15.8.3.3.5 e 17.2.5 contra a superfície exata (D-222) (`estructo/pilares/obliqua.py`; 5
  testes; 17.2.5 só como comparação)
- [ ] U.7 Método geral: barra NLFG própria, imperfeição ou M1d,mín, fluência (15.8.4), vínculos e molas, comprimento de
  arco e carga-limite, convergência por refinamento; Euler, viga-coluna elástica e ensaios publicados (D-221, D-223, D-229)
  - [x] U.7a Barra biapoiada em flexão reta: M-1/r elástica ou da seção (15.3.1), imperfeição senoidal, Newton,
    estabilidade pelo determinante, carga-limite, convergência O(h²) e Richardson; viga-coluna e Euler (Timoshenko e
    Gere) (`estructo/pilares/metodo_geral.py`; 4 testes)
  - [x] U.7b Fluência (15.8.4): ecc com φ e a parcela quase permanente (D-229), ea da 11.3.3.4.2 (D-236)
    (`estructo/pilares/fluencia.py`; 3 testes)
  - [x] U.7b2 Fluência no método geral pelo diagrama tensão-deformação alongado (1 + φef), comparado ao ecc
    (`Concreto.fluencia`, `LeiSecao(fluencia_ef=...)`; 1 teste)
  - [x] U.7c1 Vínculos e molas de rotação nos extremos e lance em balanço (Timoshenko e Gere: balanço com P e Q,
    Euler do balanço, engaste-engaste, engaste-articulação e molas iguais) (2 testes)
  - [x] U.7c2 Flexão oblíqua vetorial no método geral (curvatura em duas direções com a seção do U.3)
    (`estructo/pilares/metodo_geral_obliquo.py`; 3 testes)
  - [ ] U.7c3 Comprimento de arco para seguir o ramo descendente depois da carga-limite
  - [ ] U.7d Ensaios publicados (carga de ruptura medida) contra o método geral, com a bibliografia aprovada (D-235)
- [ ] U.8 Quadro comparativo dos métodos e convergência, tolerâncias aprovadas antes (D-230)
- [ ] U.9 Contrato `EsforcoPilar` e `PilarEntrada` (D-234): digitado, importado do TQS (G04T), do Estructo (G04/G06/G09);
  efeitos já cobertos; seções de verificação (D-226); saída para blocos e sapatas (Fase Q): `ArranquePilar` com a
  armadura dimensionada da base, os esforços por combinação, o plano de deformação e a força em cada barra (D-204,
  Rodrigo 12/11: os arranques vêm do dimensionamento do pilar). Combinado com blocos (Q.5d3): id igual ao do
  `PilarNoBloco`, barras no sistema global, força por barra por combinação de ELU com o mesmo nome da combinação
  (tração negativa), cota da base do pilar; lb,nec fica com os blocos (9.4) até a Fase U calcular ancoragem
  - [x] U.9a `EsforcoPilar`, `LancePilar`, `PilarEntrada` e `ArranquePilar` com a convenção dos blocos e a passagem
    para o núcleo (teste de sinal); força em cada barra no plano de equilíbrio do ELU (`estructo/pilares/contrato.py`;
    3 testes)
  - [ ] U.9b Esforços importados do TQS (G04T) e do Estructo (G04/G06/G09), com a conversão do ADR-0009 na borda
  - [x] U.9c Seções de verificação do lance e combinação que governa (D-226) (`estructo/pilares/secoes_lance.py`;
    topo, base, intermediária, máximo de 1ª ordem com carga no lance, envoltória mínima; 6 testes)
  - [x] U.9d Zona comprimida da base no arranque, por combinação, para o bloco (D-244, pedido da frente de blocos):
    plano de deformação, linha neutra, polígonos comprimidos, Rc e o seu ponto em eixos globais e o diagrama do
    concreto (`contrato.zona_comprimida`, `ArranquePilar.zonas`; 2 testes novos)
- [ ] U.10 Dimensionamento: catálogo de arranjos, busca do arranjo de menor peso, seleção no lance (D-228), taxas,
  18.4, cortante e torção, dimensões mínimas e γn, "Por quê?"
  - [x] U.10a Verificação de um arranjo dado: As,mín e As,máx com emenda (17.3.5.3), bitolas e espaçamentos e barra
    em cada vértice (18.4.2), aproveitamento na superfície por combinação, com o "por quê" (`verificacao.py`; 3 testes;
    seção convexa e cheia; L, U e vazadas no U.10b)
  - [ ] U.10b Catálogo de arranjos e busca do menor peso, seleção no lance (D-228)
    - [x] U.10b1 Seção retangular com armadura simétrica: catálogo por bitola e barras por face, busca do menor peso que
      passa no detalhamento (U.10a) e nas seções do lance (U.9c) (`estructo/pilares/arranjos.py`; 4 testes)
    - [x] U.10b2a Armadura longitudinal de torção do U.10c2 descontada das barras na busca do arranjo (17.7.1.2,
      17.5.1.6; `arranjos.secao_sem_torcao`; seções e As,mín sem a Asl; D-239)
    - [x] U.10b2b Retângulo com bitolas mistas: cantos até n bitolas acima das intermediárias (critério
      `pilares_bitolas_mistas_saltos`, padrão 0), cada barra encostada no estribo, estribo com φℓ,máx no φt e no d e
      φℓ,mín no 12φℓ (18.4.3; 4 testes)
    - [x] U.10b2c L, U e vazadas na seção: barras no contorno deslocado (vértices reentrantes e face do furo),
      catálogo por bitola e distância entre eixos, verificação do U.10a com bmín pela menor espessura e vizinhas ao
      longo de cada anel; formas novas na calculadora de seção (`estructo/pilares/arranjo_poligonal.py`; 6 testes; D-301)
    - [x] U.10b2d Busca no lance para L, U e vazadas com a 2ª ordem pelo método geral em flexão oblíqua: seções do
      lance (topo, base, nós internos, envoltória mínima) e arranjo de menor peso do catálogo poligonal
      (`estructo/pilares/lance_metodo_geral.py`, `arranjo_poligonal.menor_arranjo_poligonal`; 3 testes; D-302)
    - [x] U.10b2e L, U e vazada na calculadora de pilar: armadura pelo método geral (U.10b2d), estribos da 18.4.3 com
      bmín pela menor espessura; cortante e torção nessas seções ainda recusadas (`calculadora._calcular_poligonal`;
      2 testes)
    - [x] U.10b2f Cortante e torção na L, na U e na vazada: almas por direção (17.4), retângulos (17.5.1.4.2) e
      parede real (17.5.1.4.3); calculadora com Vx, Vy e T (`estructo/pilares/transversal_poligonal.py`; 4 testes; D-303)
    - [x] U.10b2g Asl de torção descontada das barras de cada parte da L, da U e da vazada (17.7.1.2) na busca do
      arranjo e na calculadora (`transversal_poligonal.secao_sem_torcao_poligonal`; 2 testes; D-303)
    - [x] U.10b2h Desempenho: barras do núcleo de seção integradas em vetor por aço (L com torção na calculadora de
      ~43 s para ~29 s, mesmos esforços e tangente até o arredondamento; sem teste novo)
    - [x] U.10b2i Pilares do modelo dimensionados com os esforços da análise: retangular, L nos quatro cantos e U de
      abas iguais, esforços girados para a seção, ℓe pelo maior β (D-304) (`estructo/pilares/dimensionamento.py`;
      11 testes)
    - [x] U.10b2j Passo dos pilares no processamento: `processar_pilares` (esforços de ELU do pórtico, critérios por
      pilar, dimensionamento) com a saída no formato do `montar_central` (1 teste); a execução do Processar (G05)
      chama esse passo quando existir
    - [x] U.10b2k U com abas diferentes (espessura e altura de cada aba) na seção, na cortante e na torção, na
      calculadora e no modelo (`esp_x2`, `h2`; D-303 item 9; 2 testes)
    - [x] U.10b2l Pilar circular na calculadora e no modelo: catálogo de n barras (18.4.2.2), método geral, cortante
      e torção no quadrado inscrito (D-305) (`arranjo_poligonal.catalogo_circular`, `calculadora._calcular_circular`;
      2 testes)
    - [x] U.10b2m Circular e aba da direita da U na tela da calculadora (diâmetro no campo b; espessura e altura da
      aba da direita, 0 = igual à da esquerda; 2 testes; capturas `u-10b2m-*.png`)
    - [x] U.10b2n Uniformização entre lances (D-228): regra do Eng. Rodrigo (lance de cima nunca com bitola maior nem
      mais barras) e os três modos do K39 do TQS com a porcentagem admissível, nos critérios de pilares
      (`pilares/uniformizacao.py`; filtro de arranjo nas buscas; 7 testes à mão)
    - [ ] U.10b2 Pilar-parede e arranjos não simétricos;
      poligonal e perfil no modelo; lance com duas estações intermediárias; cache da lei M-1/r na busca;
      lâminas como no TQS se o CT-D6 mostrar diferença
  - [x] U.10c Cortante e torção (17.4, 17.5), estribos e grampos (18.4.3, 18.2.4)
    - [x] U.10c1 Estribos da 18.4.3, grampos da 18.2.4 e cortante pelo modelo I (17.4.2.2) por direção, com o mínimo
      da 17.4.1.1.1, a dispensa da 17.4.1.1.2 c) e os espaçamentos da 18.3.3.2 (`estructo/pilares/transversal.py`;
      3 testes)
    - [x] U.10c2 Torção (17.5) e escolha do estribo do lance com as cortantes de todas as combinações
      (`torcao_modelo_i`, `estribo_do_lance`; critérios de bitolas e passo dos estribos; calculadora com T e estribo
      automático; Asl de torção ainda fora do arranjo, D-239)
  - [x] U.10e Opções do pilar na Central de critérios, categoria Pilares (regra do Eng. Rodrigo, 13/11): αb no caso d,
    M1d,mín (parcelas e alteração de Mb), γf,máx do M0 do Vc, emenda por traspasse, tolerância de barra no vértice e
    bitolas disponíveis; `estructo/pilares/opcoes.py` lê os valores efetivos e os repassa aos motores
  - [x] U.10d Dimensões mínimas e γn (13.2.3), λ ≤ 200 (`estructo/pilares/dimensoes.py`; envoltória do γn nos
    esforços finais e na entrada da 2ª ordem, D-300; λ > 200 recusado no lance, com γn·Nd; 5 testes)
- [ ] U.11a Pilar-parede: lâminas automáticas e editáveis (`LaminaPilar`; a geometria automática já existe desde o U.11d1, `pilares/laminas.py`), dispensa da 15.9.2
  - [x] U.11a1 Dispensa dos efeitos localizados (15.9.2): pilar-parede pela 14.4.2.4, vínculos automáticos das
    extremidades verticais de cada lâmina, ℓe pela Figura 15.4 (casos A a D), λi e o redutor 0,85; b até a face de fora
    da lâmina que apoia (CONSERVADOR, D-306) (`estructo/pilares/pilar_parede.py`; 5 testes, um do exemplo 25 do Kimura)
  - [x] U.11a2 Vínculos das lâminas no pilar do modelo (`Pilar.vinculos_laminas`, pelo comando `alterar`, com
    validação) e a dispensa no dimensionamento do modelo (`dimensionamento.efeitos_localizados`): pilar-parede sem
    dispensa sai com pendência na Central até o U.11b (2 testes)
  - [ ] U.11a3 Vínculos das lâminas na tela do pilar (pausada: prioridade no cálculo, pedido de 15/11/2026)
- [x] U.11b Faixas da 15.9.3 (norma aplicada à mão no teste)
  - [x] U.11b1 Divisão em faixas (ai = min(3h; 1,00 m), larguras iguais) e esforços Ni e Myid de cada faixa pela
    distribuição linear da seção inteira (Figura 15.5 na lâmina isolada; seção composta pela hipótese da D-307)
    (2 testes à mão: exemplo 25 do Kimura e uma U)
  - [x] U.11b2 Dimensionamento das faixas no modelo, no lugar da pendência do U.11a2
    - [x] U.11b2a 2ª ordem localizada de cada faixa como pilar isolado (κ aproximado direto; αb ≤ 0,6 quando
      Myid < M1d,mín; ℓe = ℓ, D-308; pilar dispensado pela 15.9.2 sem 2ª ordem) (`segunda_ordem_das_faixas`; 4 testes)
    - [x] U.11b2b Verificação das barras do arranjo em cada faixa (flexão composta reta da seção ai × h) como filtro da
      busca de arranjos no modelo, e a pendência da Central trocada pelo resultado
      - [x] U.11b2b1 Barras de cada faixa (as da divisa com metade da área, D-307) e verificação da faixa com Ni e
        ±Md,tot (`barras_da_faixa`, `verificar_faixas`; 2 testes à mão)
      - [x] U.11b2b2 No modelo: demandas por combinação nos eixos do pilar, filtro da busca pela seção armada e a
        pendência do U.11a2 trocada pelo resultado (αb = 1 com estação intermediária; caso d) e M1d,mín das opções)
        (`demandas_das_faixas`, `filtro_das_faixas`, `DadosPilar.restricao_secao`; 1 teste à mão, lento)
- [ ] U.11c Modelo com malha (consistência com faixas desacopladas e com a casca elástica) e esforços transversais da 18.5 (D-225)
- [ ] U.11d Pilar-parede discretizado no pórtico, combinado com a frente Análise (D-232)
  - [x] U.11d1 Contrato com a Análise: lâminas da seção retangular, em L e em U (`estructo/pilares/laminas.py`,
    `LaminaPilar`, `laminas_do_pilar`) e `contrato.EsforcoLamina` (esforços por lâmina, estação e combinação); 4 testes
  - [x] U.11d1a Pórtico com uma barra por lâmina (frente da Análise, D-363): offsets rígidos ao nó do centroide em
    cada nível, peso próprio pela área, `combinacoes.esforcos_de_laminas` (`EsforcoLamina`) e resultante no centroide
    no `esforcos_de_pilares`; 6 testes (Navier por lâmina com momento no topo, peso próprio, equilíbrio)
  - [ ] U.11d2 Dimensionamento por lâmina com os `EsforcoLamina` do pórtico (depois do caso CT-D6)
- [ ] U.12 Visualizador: superfície 3D (VTK) com combinações e setas de 2ª ordem, curvas 2D (D-233), seção com tensões,
  deformada do método geral, lâminas em cores, quadro de métodos
  - [x] U.12a Superfície 3D com as combinações e as setas da 2ª ordem, curvas Mx-My e N-M (pyqtgraph), tabela com o
    aproveitamento (captura em docs/capturas/U.12a-interacao-pilar.png)
  - [x] U.12b Seção com o plano de deformação e as tensões, deformada do método geral (capturas U.12b-secao-elu.png e
    U.12b-metodo-geral.png)
  - [x] U.12d Aparência da seção no ELU (pedido do Eng. Rodrigo, 12/11): mapa de cores com escala, isolinhas, linha do
    patamar εc2, barras em escala, mapa escolhido no critério `pilares_mapa_cores_tensoes` (captura
    U.12d-secao-elu-mapa-turbo.png)
  - [x] U.12e Calculadora de pilar isolado (aba Calculadora, botão `calculadora.pilar`, P.12): lance retangular e uma
    combinação de ELU; arranjo de menor peso, seções do lance com 2ª ordem local, estribos e cortante, opções dos
    critérios; botão para a interação N-Mx-My (`estructo/pilares/calculadora.py`, `estructo_ui/janelas/
    calculadora_pilar.py`; captura U.12e-calculadora-pilar.png)
  - [x] U.12g Superfície 3D no estilo pedido pelo Eng. Rodrigo (13/11, telas da seção oblíqua do TQS como referência
    visual): modo envoltória (opaca, cores por N com o critério `pilares_mapa_cores_superficie`, malha branca) e modo
    combinação (translúcida, cortes Mx-My no N, N-Mx e N-My preenchidos), eixos em setas coloridas e cubo de
    orientação (capturas U.12g-superficie-envoltoria.png e U.12g-superficie-combinacao.png)
  - [x] U.12f Calculadora de seção à flexão composta oblíqua (pedido de 13/11)
    - [x] U.12f1 Seção avulsa retangular ou circular com barras por número ou tabela de coordenadas, desenho da
      seção numerada, N resistente e aproveitamento, e o visualizador do pilar (superfície, curvas Mx-My e N-M) com
      a solicitação (`estructo/pilares/secao_avulsa.py`, `estructo_ui/janelas/secao_obliqua.py`, botão
      `calculadora.secao_obliqua`; integração do concreto vetorizada, mesma conta, ~10× mais rápida na circular;
      capturas U.12f1-secao-obliqua.png e U.12f1-secao-retangular.png)
    - [x] U.12f2 Diagrama N, M, 1/r com 0,85fcd, 1,10fcd e rigidez secante (15.3.1): aba da calculadora de seção
      com as duas curvas, a secante até o ponto B (MRd/γf3), (EI)sec e κ, direção x ou y e γf3
      (`secao_avulsa.diagrama_nm1r`; captura U.12f2-diagrama-nm1r.png)
    - [x] U.12f3 Tensões nas barras em serviço (estádio II, 17.3.3.2): aba ELS da calculadora de seção com N, Mx, My de
      serviço e αe (15), seção colorida pela tensão do concreto, linha neutra e tabela σs por barra
      (`secao_avulsa.tensoes_servico`, diagrama `estadio_ii` no núcleo; captura U.12f3-tensoes-servico.png)
  - [ ] U.12c Lâminas em cores (depois do U.11a) e quadro de métodos
- [x] U.12h Avisos dos pilares na Central de avisos e erros (P.13): `pilares.avisos.avisos_de_pilares`, PIL-01
  (13.2.3), PIL-02 (λ > 200), PIL-03 (sem arranjo), PIL-04 (lance não atende: bielas, estribo, torção) e PIL-09 (outro
  motivo), todos ERRO; PIL-06 (γn > 1), AVISO; taxa acima da máxima cai no PIL-03, porque o
  arranjo que passa já respeita a 17.3.5.3.2 (7 testes)
- [ ] U.13 Detalhamento pelas pranchas do escritório com o ferro inteligente da Fase P: longitudinais, emendas, arranques, mudanças de
  seção, estribos e grampos, 3D e DXF (casos de pilar da 11.4)
  - Modelo do desenho: a prancha de armação de pilares (PDF e DXF) enviada pelo Eng. Rodrigo em 15/11/2026, na pasta
    privada de referências (fora do repositório); camadas, cores e folha comuns vêm do Emitir. Entra depois do U.11b2.
  - [x] U.13a Armação ao longo dos lances, seção retangular constante: longitudinais com traspasse (9.5.2.3 para
    barras comprimidas, 9.5.2.2 com α0t = 2,0 para tracionadas, e 40φ), estribos adensados na emenda (9.5.2.4),
    último lance com prolongamento obrigatório (pendência se < ℓb,nec), arranque com o embutimento da fundação (desde a
    D-311: atravessa o 1º lance, gancho de 20 cm no pé),
    estribos por lance e numeração (`pilares/armacao.py`; D-309, D-310; 12 testes à mão)
  - [x] U.13b Armação a partir do pilar dimensionado no modelo (lances, níveis e o arranjo e o estribo de cada lance;
    barras tracionadas pelo equilíbrio das seções verificadas, torção e faixas como tração; `pilares/armacao_modelo.py`; 9 testes)
  - [x] U.13c Desenho do pilar no modelo da prancha (título "Pn Lances i - j", seções 1:25 com cotas e chamadas,
    elevação 1:50 com níveis, pé-direito, barras e chamadas; arranque com gancho e um estribo por lance, como na prancha),
    com os ferros da Fase P; captura (`aplicacoes/pilar_desenho.py`; D-311 respondida; 6 testes; `docs/capturas/U.13c-desenho-pilar.png`)
  - [ ] U.13d Folha de pilares com vários pilares e a tabela geral do Emitir; DXF nas camadas do modelo (combinado em
    15/11/2026: a montagem por grupos de pilares iguais é do Emitir, `aplicacoes/pilares_do_modelo.py`; aqui fica o layout
    fino do lance curto)
  - [x] U.13e1 Grampos pela 18.2.4 (20φt do canto, `transversal.barras_sem_protecao`): um grampo por barra sem
    proteção, atravessando a seção, em cada camada de estribo; na armação (`LanceArmacao.arranjo`), no desenho
    (traço na seção, grampo rebatido "2x26 N…", faixa própria) e na tabela; `armacao_modelo` passa o arranjo
    (2 testes; `docs/capturas/U.13e1-grampos.png`)
  - [x] U.13e2a Seção que diminui no lance de cima: barras de baixo param no topo (a menos do cobrimento), as de cima
    descem como esperas o traspasse (+ cobrimento) + a distância entre as barras pelo canto quando passa de 4φ,
    adensamento no topo do lance de baixo (D-312; 2 testes; `docs/capturas/U.13e2a-reducao-de-secao.png`)
  - [x] U.13e3a Seção que aumenta: emenda no pé do lance de cima, barras de baixo sobem o traspasse com a distância
    entre eixos, as de cima nascem no nível (D-313, CONSERVADOR); aumento numa direção e redução na outra recusado (2 testes;
    `docs/capturas/U.13e3a-aumento-de-secao.png`)
  - [x] U.13e3b Engarrafamento como opção na seção que diminui (critério `pilares_engarrafamento_inclinacao`, desligado
    por padrão): dobra ≤ 1:6, sem dobra com recuo ≥ 75 mm e estribos na dobra por analogia a ACI 318-19 10.7.4
    (D-312; 2 testes; `docs/capturas/U.13e3b-engarrafamento.png`)
  - [x] U.13e3c1 Pilar circular: estribo circular com sobreposição de 15 cm e ganchos de 135°, sem grampos (D-314),
    seção circular na prancha, pilar circular do modelo (4 testes; `docs/capturas/U.13e3c1-pilar-circular.png`)
  - [x] U.13e3b2a Engarrafamento: barra dobrada terminando encostada na de cima ((φ1 + φ2)/2, na diagonal) (colisão
    apontada pela colocação 3D, D-388; D-312)
  - [x] U.13e3b2b Engarrafamento: grampos na faixa da rampa. Proposta inicial (fora da rampa, com estribos no lugar)
    trocada pela CONSERVADORA de mantê-los (18.2.4) acompanhando as barras; a armação informa as camadas na rampa para
    a colocação 3D (D-312, troca registrada para o Eng. Rodrigo; colisões apontadas pela colocação 3D, D-388)
  - [x] U.13e3b2d Engarrafamento: fim da barra dobrada dentro do estribo de cima, ao lado da barra de cima ao longo da
    face (o da diagonal, U.13e3b2a, ficava fora da gaiola de cima; D-388); circular ao lado no círculo das barras de cima
    (D-312; 3 testes refeitos à mão)
  - [x] U.13e3b2c Colocação 3D (frente do editor): grampos das `camadas_na_rampa` camadas de cima do lance de baixo na
    posição das barras dobradas do engarrafamento, e a dobra das barras no 3D (D-312, D-388)
  - [x] U.13e3d Bitola de canto diferente (arranjo do U.10b2b): uma posição para os cantos e outra para as
    intermediárias, com o mesmo comprimento; emenda e adensamento pela maior bitola (D-315, CONSERVADOR); chamada por
    posição na seção e uma barra por posição na elevação; o pilar do modelo com cantos mistos deixa de ser recusado
    (3 testes; `docs/capturas/U.13e3d-bitola-de-canto.png`)
  - [x] U.13e3e1 Pilar em L e em U na armação: um estribo fechado por retângulo da seção composta, grampos por
    retângulo com as barras do canto reentrante travadas, seção igual entre os lances (D-316, CONSERVADOR; 1 teste)
  - [x] U.13e3e2 L e U no desenho (seção com os estribos de cada retângulo, chamadas) e no pilar do modelo (barras do
    arranjo poligonal e os retângulos de `transversal_poligonal`) (4 testes; `docs/capturas/U.13e3e2-pilar-em-L.png` e
    `-em-U.png`; o 3D da L e da U fica com a frente do editor, recusado até lá)
  - [x] U.13e3f Arranque junto ou separado do primeiro lance (critério `pilares_juntar_arranque`, como o do TQS-Pilar;
    padrão do escritório: junto), na armação e no desenho (D-317; 3 testes; 3D recusa o separado; a leitura do
    critério no `montar_pilares` entra depois do PR do Emitir; `docs/capturas/U.13e3f-arranque-separado.png`)
  - [ ] U.13e3g Estribos suplementares fechados no lugar dos grampos (opção): parado na D-318, sem modelo do
    escritório; os grampos seguem
- [ ] U.14 Edição de armadura do pilar: arranjo na seção com verificação na hora, ferramentas de lâminas e faixas
- [ ] U.15 Memorial do pilar com o método de cada número
  - [x] U.15a (M.1, 28/11/2026) Memória do pilar lance a lance, passo a passo no modelo das memórias do CYPE 3D
    (pedido do Eng. Rodrigo): dados, 13.2.3, esbeltez e método de 2ª ordem, solicitações com Md,tot, 17.2 por estação,
    17.3.5.3/18.4.2 (as verificações que aceitaram o arranjo, com os arranjos recusados), 18.4.3, 17.4.2.2/17.7.2.2;
    `Verificacao.expressao` e `calculo`, `Memoria.falhas()` e o PDF com o passo que não atende destacado e apontado
    pelo número na síntese e nas pendências (`pilares/memoria_pilar.py`); entra no memorial do edifício e no da
    seleção com o resultado do processamento global
  - [x] U.15b (M.8b, 28/11/2026) αb, λ1, M1d,mín e M2 de cada direção escritos passo a passo, da combinação que
    governa a seção intermediária (o motor guarda a análise de esbeltez em `DirecaoLance.esbeltez`, fora da comparação)
  - [x] U.15c (M.2a, 28/11/2026) Parte descritiva do memorial do edifício na ordem da referência do escritório
    (memorial de pré-moldados adaptado ao concreto armado, D-267): descrição do edifício (pavimentos, altura, elementos),
    normas, programa e versão, materiais (Eci e Ecs da 8.2.8, aço da NBR 7480), textos do escritório nos critérios de
    emissão (introdução, processo executivo, controle de qualidade), durabilidade, ações (cargas em tf, vento, empuxo),
    combinações, modelo e análise (15.7.3, γz limite, flecha limite) e os critérios alterados
    (`aplicacoes/memorial_descritivo.py`, 7 testes)
  - [x] U.15d (M.2b, 28/11/2026) Estabilidade global no memorial: γz e α por caso de vento, maior γz de ELU com a
    classificação pelo limite de nós fixos, maior FAVt, pelo relatório da S.11 calculado na sessão (sem ele, aviso)
  - [x] U.15e (29/11/2026, refeito em 30/11/2026 a pedido do Eng. Rodrigo) Corte esquemático do edifício na
    descrição do edifício do memorial, idêntico ao da folha de fôrmas: o mesmo DXF, desenhado pelo caminho do PDF da
    folha, na escala da folha quando cabe na página
  - [x] U.15f (M.3a, 28/11/2026) Memória da viga passo a passo pelo processamento do pavimento: dados, flexão por
    seção de cálculo (14.6.4.3, 17.3.5.2.1, 17.3.5.2.4), cortante por trecho (17.4.2, 17.4.1.1.1, 18.3.3.2), torção
    (17.5, 17.7.2.2) e flecha por vão (17.3.2.1, 13.3); no memorial do edifício, do pavimento e da seleção
    (`vigas/memoria_viga.py`, 7 testes)
  - [x] U.15h (28/11/2026) Níveis de informação do memorial, pedido do Eng. Rodrigo: Básico (sem memória por
    elemento), Intermediário (padrão; cada passo de todos os lances numa tabela, passos repetidos numa linha,
    construtivas que atendem numa linha) e Completo (passo a passo inteiro); critério `memorial_nivel` e menu
  - [x] U.15g (M.3b, 28/11/2026) Fissuração (17.3.3.2) e ancoragem nos apoios (9.4.2.5 e 18.3.2.4) da viga no
    memorial; a fissuração passa a ser calculada no processamento (`VigaProcessada.fissuracao`) e vai à Central
  - [x] U.15i (M.4, 28/11/2026) Memória das sapatas e dos blocos passo a passo pelo processamento: solo (NBR 6122,
    7.6.2), flexão, punção, bielas, contato, ancoragem e arranque da sapata (motor do SapataCalc); cargas nas
    estacas e grupo, biela e tirante, nós, ancoragem, contato e fissuração do bloco; substitui a memória do detalhe
  - [x] U.15j (M.4b, 28/11/2026) Arranque da sapata com o Ø dos pilares do processamento global (o maior Ø do lance
    mais baixo de cada pilar da sapata vai ao motor do SapataCalc; sem os pilares, segue NÃO VERIFICADO)
  - [x] U.15k (M.4c, 28/11/2026) Memória da viga alavanca (com o arranque do P1 pelo Ø do pilar), da sapata corrida
    e do bloco flexível pelo modelo sólido (a treliça vira comparação, como na Central)
  - [x] U.15l (M.5, 28/11/2026) Memória das lajes pelo processamento do pavimento (maciça por camada, treliçada com
    vigota e capa, nervurada com nervuras em x e y, capa e tela de mesa) e da escada armada por arranjo (sem esforços:
    flexão NÃO VERIFICADO, com a pendência)
  - [x] U.15n (M.6, 28/11/2026) Memória do muro de arrimo (estabilidade externa por etapa, fuste, ponta, talão e arranjo)
    e da cortina de estacas (por trecho: geotecnia, estaca e viga de coroamento) pelo resultado do motor do MuroCalc
  - [x] U.15o (M.7, 28/11/2026) Memorial pela janela de Relatórios: «Memorial de cálculo do grupo» no cabeçalho de cada
    grupo e «Memorial de cálculo» no pilar, na viga e em cada fundação; aviso do grupo não conferido no memorial
  - [x] U.15p (30/11/2026, D-1040) Resultado do processamento guardado ao lado do projeto («<projeto>.resultados»,
    JSON gzip com as memórias passo a passo e a assinatura do modelo), para o memorial não depender da sessão aberta;
    modelo mudado descarta as memórias do edifício; o formato do .estr não muda
  - [x] U.15q (M.8a, 28/11/2026) Fonte do memorial: Liberation Sans embutida (métrica da Arial, SIL OFL 1.1), com as
    letras gregas e os sinais na própria fonte
  - [x] U.15r (M.8b, 28/11/2026) Figuras no memorial e anexo com a auditoria (αb, λ1 e M2 no pilar feitos em U.15b)
    - [x] U.15r1 (28/11/2026) Bloco `Figura` no memorial e a seção transversal do pilar (contorno, barras, estribo,
      cotas), no Completo em cada lance e no Intermediário uma vez por desenho, com os lances
    - [x] U.15r2 (28/11/2026) Envoltórias de momento e de cortante (ELU) da viga nos dados da viga, com os extremos
      em tf
    - [x] U.15r3 (28/11/2026) «Anexo A — Auditoria do processamento»: revisão e data do global, conferência de cada
      grupo (assinatura e aceite) e os avisos da Central dos elementos do memorial
  - [x] U.15m (28/11/2026) Memória da escada viga (`escada_viga_calculo.dimensionar`) e da sapata do equilíbrio da
    alavanca (`resultado["sapata2"]` do motor da alavanca)
- [ ] U.16 [validação] Aceite do G10P: oráculos e edifícios de teste com pilares do TQS V22, tolerâncias aprovadas antes

## Fase V — Vigas de concreto armado (gate G10V, D-280 a D-284, pedido de 13/11/2026)
Proposta em `docs/vigas/PROPOSTA-VIGAS.md`. Motores do VigaCalc trazidos com os testes (D-281), esforços digitados e
importados até o G06 (D-282), desenho pelo padrão TQS do app e aceite contra o DXF do VigaCalc (D-283). Pacote
`estructo/vigas/`; aplicação «Viga» do editor. Dúvidas D-280 a D-299.
- [x] V.1 `VigaEntrada` a partir do elemento do modelo (vãos face a face, apoios, mesa colaborante 14.6.2.2, furos) e
  `EsforcoViga` com as três origens (digitado, importado do TQS, solver); oráculo à mão (`estructo/vigas/entrada.py`,
  `esforcos.py`; 6 testes; apoio da ponta com a largura inteira do pilar pelo eixo prolongado)
- [x] V.1b Leitor do solver: combinações do S.4a nas estações das barras do eixo da viga (grelha ou pórtico), na
  convenção da viga (`estructo/vigas/leitura.py`; 7 testes: biapoiada e contínua da grelha à mão). O diagrama do
  solver fica dentro do eixo, então não cobre o apoio da ponta além do eixo. O pórtico com ligação no pilar (trecho
  rígido horizontal) e a barra no sentido contrário ao eixo ficam recusados até o V.1c
- [x] V.1c1 Pórtico com trechos rígidos nas faces dos pilares: posição das estações pela projeção do ponto físico
  (`combinacoes.ponto_da_estacao`, S.4d) no eixo da viga (`VigaEntrada.eixo`); barra no sentido contrário ao eixo;
  aviso de dupla redução com o δ da viga sobre esforços do solver (D-288) (`tests/test_vigas_v1c_leitura.py`, 5 testes
  com estática à mão)
- [ ] V.1c2 Leitor dos esforços importados do TQS (G04T), com a conversão na borda (D-17), quando o CT-D4 chegar
- [x] V.2 Seção: flexão retangular e T (motor do app, testes do Bastos), com o núcleo de seção como segundo cálculo
  (`estructo/vigas/flexao.py` e `parametros.py`; 37 testes do app sem mudar oráculo e 4 da borda em kN e m e do
  segundo cálculo, tolerância de 1,5 % fixada antes)
- [x] V.3 Cortante, torção, suspensão e dobradas (17.4, 17.5, 18.3.6) (`estructo/vigas/cortante.py`, `torcao.py`, motor
  do app sem mudar o cálculo; 26 testes do app; os 10 que passam pelo `viga.py` do app, inclusive dobradas, vêm com o V.5)
- [x] V.4 ELS: fissuração e flecha (17.3), vibração (`estructo/vigas/els.py`, motor do app sem mudar o cálculo; 7 testes
  do app; os 9 que passam pelo `viga.py` do app, inclusive vibração, contraflecha e ELS por tramo, vêm com o V.5).
  D-287 (Eng. Rodrigo, 13/11/2026): o ELS é verificado pela grelha do pavimento, como no TQS, nunca na viga isolada;
  o `els.py` fica como motor de seção (Mr, estádio II, rigidez equivalente, abertura de fissuras)
- [x] V.4b1 Flecha pela grelha (D-287, D-290): deformada da viga na grelha não linear do S.4c (Branson por barra) pelas
  estações do S.4b, flecha de cada vão (absoluta e relativa à corda dos apoios), fluência 17.3.2.1.2 e limites da
  Tabela 13.3 com contraflecha (`estructo/vigas/servico.py`; 6 testes com Branson e elástica à mão)
- [x] V.4b2a Fissuração ao longo da viga com os diagramas frequentes (ELS-FREQ) e as barras do V.6 que passam em cada
  ponto, no arranjo real em camadas (17.3.3.2, Tabela 13.4); faces e centro dos apoios (D-288) e pontas das barras; a pior seção de
  cada trecho; VIG-07 na Central (`estructo/vigas/fissuracao.py`; 7 testes com estádio II e wk à mão)
- [x] V.4b2b Armadura real da viga para a grelha não linear: `ArmaduraBarra` de cada barra da grelha pela armação do
  V.6, a menor armadura principal de cada face no trecho da barra (`servico.armaduras_da_grelha`; 3 testes)
- [x] V.4b2c Vibração (23.3) pela grelha: mínimo entre o Rayleigh na deformada frequente da grelha e o Dunkerley de
  cada vão solto da continuidade (EI pelo trabalho virtual), D-292 aberta (hipótese conservadora sem análise modal); VIG-08 na Central
  (`servico.vibracao`; 7 testes com Rayleigh e Dunkerley à mão)
- [x] V.4b2d Vibração (23.3) pela análise modal da grelha (S.10, `analitico.modal`, D-365), como pede a norma:
  1ª frequência do pavimento, fn > 1,2·fcrit e fn ≥ 3 Hz (Emenda 1:2026), com a inércia fissurada de Branson (decisão do
  Eng. Rodrigo na D-365) (`servico.vibracao_modal`, `vibracao_fissurada`; 5 testes)
- [x] V.5 Dimensionamento ao longo da viga: seções de cálculo, envoltória decalada (18.3.2.3), redistribuição (14.6.4.3)
  (`estructo/vigas/dimensionamento.py`; 9 testes com estática à mão e Bastos p. 18; D-288 aberta: δ da viga ou
  plastificação no modelo, negativo na face do apoio). Os testes do app que usam o `viga.py` dele passam ao V.6
  (dobradas) e ao V.4b (ELS por tramo, vibração, contraflecha)
- [x] V.14 Avisos das vigas na Central de avisos e erros (P.13): `vigas.central.avisos_de_vigas`, VIG-01 (não
  dimensionada), VIG-02 (taxa acima da máxima), VIG-03 (bielas da cortante), VIG-04 (cortante com torção), VIG-05
  (flecha acima do limite), todos ERRO, e VIG-06 (avisos, AVISO); `registrar` troca a lista da origem «vigas»
  (4 testes)
- [x] V.6a Armação ao longo do eixo a partir do V.5 (regras do `armacao_continua` do VigaCalc, D26/D31 do app):
  positivos com 1/3 ou 1/4 aos apoios (18.3.2.4), corte pela envoltória decalada (18.3.2.3.1) com a capacidade pelo
  arranjo real mais ℓb, negativos longos e curtos, ganchos calculados nos apoios extremos (9.4.2.5, 18.3.2.4.1), 10φ
  além da face nos internos, porta-estribos, As′, pele e estribos por vão; marcas por forma e tabela de ferros e resumo
  só pelo `tabela_aco` (`estructo/vigas/armacao.py`; 11 testes com corte, ancoragem e estribos à mão; cobertura da decalada com aviso
  por trecho; correção da 3ª rodada do revisor sem nova revisão, bloqueio registrado no progresso)
- [x] V.6b Armação: reforço automático onde a decalada passa da capacidade (picos de sinal trocado, gravidade e vento,
  positivo no balanço), com o MRd das barras que passam em cada ponto pelo arranjo real em camadas (17.2.2), mais ℓb;
  só arranjos dúcteis (14.6.4.3) e até 4 % Ac; aviso onde não cabe ou a seção pede As′ (`armacao.capacidade`,
  `descobertos`; 3 testes à mão)
- [x] V.6c1 Armação: suspensão no apoio indireto (18.3.6), As,susp = Rd/fywd com a reação inteira em estribos somados
  aos da cortante (D-293 decidida) (`armacao.suspender`, `CargaIndireta`; 5 testes)
- [x] V.6c2 Armação: cortes da seção para o desenho, um em cada seção de cálculo do V.5, com as barras nas posições
  do arranjo real (`armacao.cortes`; 3 testes)
- [x] V.6c3a Armação: barras dobradas de suspensão (preferência do Eng. Rodrigo, D-293), na 1ª camada onde
  couberem, o resto em estribos; geometria e tensão em hipótese conservadora (D-294) (`armacao.DobradaViga`,
  `suspender`; 6 testes)
- [x] V.6c3b Armação: espaço do As′, dos porta-estribos e das dobradas de suspensão no arranjo da cobertura, da
  fissuração e no corte (`BarraViga.papel`, `arranjo_misto`, principais nas posições de menor d); As′ até o cobrimento
  no apoio extremo no lugar do porta-estribos (5 testes)
- [x] V.6c3c Armação: barras dobradas da cortante junto aos apoios (D47 do VigaCalc, `cortante.barras_dobradas`),
  opção `ParametrosViga.dobradas` (desligada; vai à tela de critérios na V.9); corte e desenho dos planos na V.7
- [x] V.6c4a Furos na viga: condições de 13.2.5.1 (com a alínea b da Emenda 1), dispensa da verificação, avisos e
  VIG-09 na Central para o furo perto da face
- [x] V.6c4b1 Furos na viga: os que não dispensam, armadura pelo modelo de dois banzos (D67 do VigaCalc), avisos e
  VIG-10 na Central quando a seção com o furo não resiste
- [ ] V.6c4b2 Furos na viga: peças do reforço em volta (barras horizontais ancoradas ℓb além das bordas, estribos
  dos banzos e de suspensão, sem 45°) e a alínea d) de novo contra as barras e camadas da armação (na V.6c4a,
  estimada com duas camadas de `phi_long`)
- [ ] V.7 Documento da viga: elevação, barras rebatidas, estribos, cortes, forma do estribo, tabela e resumo; captura
- [ ] V.8 Aplicação «Viga» no editor, aberta pelo duplo clique na viga não protendida; edição com reverificação,
  reconciliação, Verificar e cadeado (DOC-17, DOC-22), miniatura na árvore (DOC-15)
  - [ ] V.8a Botão «Diagramas» na janela de edição de armaduras da viga (Eng. Rodrigo, 18/11/2026): mostra os diagramas
    (Mk, Vk, Nk, Tk, w) junto com o detalhe de armação, alinhados ao mesmo x da viga, no padrão aprovado da tela
    «Diagramas da viga» (12 divisões por trecho com ordenadas e valores, só o valor nos extremos, sem números no eixo x,
    vista não enquadrada com zoom, opções de envoltória, reações, linhas auxiliares 1/24, escala fixa, tema claro e
    escuro). Reusar `estructo.vigas.diagramas` e o `PainelDiagramas`; registro em docs/progresso/2026-11-18-0125.
- [ ] V.9 Critérios de vigas na Central (P.8a)
- [ ] V.10 3D das barras e interferências (Fase P, G03A)
- [ ] V.11 [validação] Caso comparativo com o DXF do VigaCalc nas tolerâncias aceitas
- [ ] V.12 Memorial da viga (7.4)
- [x] V.13a Calculadora de viga de concreto armado, cálculo (D-289): entrada só da seção transversal e dos esforços
  na seção (Md, Vd, Td e o momento frequente para a fissuração), sem apoios nem vãos e sem ler o modelo; flexão com
  arranjo real e verificação, pele, cortante, torção, estribos e abertura de fissuras (`estructo/vigas/calculadora.py`
  e `detalhamento.py` do app; 5 testes à mão e 14 do app sem mudar oráculo)
- [x] V.13b Tela da calculadora de viga ligada ao botão `calculadora.viga` do menu Calculadora (P.12c) por
  `registro.definir_acao` (`estructo_ui/janelas/calculadora_viga.py`; 3 testes; captura
  `docs/capturas/V-13b-calculadora-viga.png`)
- [ ] V.13c Calculadora: seção T com torção repartida (17.5.1.4.2) e ligação mesa-alma (18.3.7); critérios na Central

## Fase W — Vigas protendidas (módulo de protensão, G13, D-280 e D-284)
Monocordoalha engraxada, sem aderência, primeiro (D-284). Pacote `estructo/protensao/`, que depende de
`estructo/vigas/` (nunca o contrário); aplicação «Viga protendida» (abas Diagramas, Cabos, Passiva, Detalhamento).
Hipóteses herdadas do app na D-285.
- [x] W.1 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Cordoalha, cabo e traçado (parábolas, edição por ponto, trecho e simetria), com oráculo à mão
- [x] W.2 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Perdas, carga balanceada e hiperestático (Lin & Burns, Naaman, testes do app)
- [x] W.3 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Tensões no ato e em serviço, ELU, número de cordoalhas, flecha
- [x] W.4 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Passiva da protendida sobre a armação da Fase V (diagrama decalado)
- [x] W.5 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Detalhe dos cabos: abertura nas pontas, placas na face, feixes (regras D50 a D58 do app como critérios)
- [x] W.6 (fatia 1, 23/11/2026) Documento: elevação dos cabos, corte das ancoragens, tabela de protensão, passiva; captura
  (tabela e resumo de protensão no modelo do TQS, só na prancha, abaixo do resumo de aço; hipóteses em D-533)
- [x] W.7 (fatia 1: biapoiada, motor do VigaCalc, 23/11/2026) Aplicação «Viga protendida», aberta pelo duplo clique na viga protendida e pela etapa Protensão (viga isolada)
- [x] W.8a (23/11/2026) Cordoalhas e ancoragens em 3D: modelo do VigaCalc (`protensao_3d`, trazido sem mudança) na
  janela «Ferros em 3D» do editor, com o concreto da viga e a verificação de colisão (cordoalhas em feixe = contato
  esperado; a ponta na face da ancoragem fora do C3); a passiva da protendida no 3D fica com a das vigas CA
- [ ] W.8b IFC (IfcTendon, IfcTendonAnchor), depois do ADR do perfil IFC (G03), como o N.6
- [ ] W.9 [validação] Caso comparativo com o DXF do VigaCalc (elevação dos cabos) nas tolerâncias aceitas
- [x] W.10 Calculadora de viga protendida (D-289): seção e esforços na seção, sem geometria de apoios, ligada ao
  botão `calculadora.viga_protendida` do menu Calculadora (P.12c) (05/12/2026: `estructo/protensao/calculadora.py`
  sobre o motor do VigaCalc, também a laje protendida numa faixa de 1 m no botão `calculadora.laje_protendida`;
  perdas como frações informadas, D-895; capturas `docs/capturas/W-10-calculadora-*-protendida.png`)
- [ ] W.10b Calculadora de viga protendida com o funcionamento do V-PRO do TQS (pedido do Eng. Rodrigo, 05/12/2026):
  viga do modelador (geometria, cargas e esforços do global) ou avulsa biapoiada; cabos por pontos e grips a cada 1/12
  do vão; etapas, seções; resultados Tensão, Flexão, Cisalhamento, Protensão; botão «Detalhar armadura passiva» no
  padrão das vigas (D-896, D-897).
  - [x] ELS-W (wk) pela NBR 6118, 17.3.3.2 (06/12/2026, D-899): frequente, estádio II αe = 15, passiva da calculadora.
  - [x] VP.7 validação na V1 do EST-VPRO (06/12/2026, D-898): perda progressiva com relaxação normal e σc,p0g com toda
    a permanente (rodadas no V-PRO); ELU sem Δσp com γf·N; normal e esforços do pórtico do ELS; tabelas por face.
  - [x] VP.6 botão «Detalhar cabos»: elevação e cortes de cada cabo pelo mesmo caminho do FNSvigas e da viga protendida
    do modelo (`vpro.documento_cabos`; captura `docs/capturas/VP6-cabos.png`).
  - [x] VP.8 passiva e cabos num detalhe só, no editor de armaduras com a aba «Protensão» (06/12/2026, pedido do Eng.
    Rodrigo): elevação do cabo e trecho reto mudam o traçado pelos grips e a calculadora recalcula; eixos, seções, cotas,
    ancoragens e curvas mudam só o detalhe; Ctrl+Z volta a ação (`vpro.documento_viga`, `vpro.aplicar_acao`,
    `estructo_ui/janelas/editor_vpro.py`; capturas `docs/capturas/VP8-*.png`).

## Fase LP — Lajes protendidas e editor de lajes protendidas (frente aberta em 05/12/2026, D-1150..D-1159)
Editor IGUAL ao Editor de Lajes Protendidas do TQS (EAGLPRO), vinculado ao pavimento; RPU e RTE só no editor, nunca no
modelador (Eng. Rodrigo, 05/12/2026). Especificação do EAGLPRO e capturas na pasta do projeto (fora do repositório).
Cabo pelo editor do `protensao/vpro.py`, verificação pelo motor do VigaCalc. Diagramas em planta no padrão já
implementado no Estructo.
- [x] LP.1a RPU e RTE no domínio do pavimento (`modelo/protensao_lajes.py`): dados da janela do TQS, contorno,
  espaçamento e posição dos cabos, consistência, comandos (criar, copiar, espelhar, desfazer) e arquivo
- [x] LP.1b Editor de lajes protendidas (janela aberta pelo pavimento, abas Geral/Planta/Elevação/Cabos), modo Planta
  com Dados/Criar/Alterar RPU, Inserir RTE, ângulo, divisão, consistência [tela]
- [x] LP.2a Diagramas em planta no editor (Geral › Visualizar › Diagramas): momento por metro das barras de laje da
  grelha na direção ativa, padrão e cores do editor de armaduras de lajes [tela]
- [x] LP.2b Extração da envoltória ao longo da RPU pela grelha, com a RTE e o ângulo [cálculo] (`lajes/esforcos_rpu.py`,
  D-1152)
- [x] LP.3a Modo Elevação: esforços da RPU, pontos notáveis, perfil parabólico (cabo do `vpro.py`), força, Mcab e
  número de cabos (20.3.2.1 e 20.3.2.3), «Detalhar outra RPU» [tela] (`lajes/elevacao_rpu.py`, D-1153)
- [x] LP.3b Modos Tensões, Armaduras (passiva), Fissuração e Perdas da elevação [tela] (#994, #1003; D-1154..D-1156)
- [x] LP.3c1 Edição do perfil (excentricidade num ponto e em faixa, escalar, parábola, transição, semi-parábola,
  espelhar, espaçamento entre pontos, inserir/apagar ponto, copiar perfil, recalcular) gravada na RPU com desfazer, e
  traçado pelos critérios de Detalhamento do TQS (apoios pela projeção dos pilares, retos de ancoragem, %A/%B/%C,
  inflexão no momento nulo, curvatura mínima, M(+)) [tela] (`lajes/perfil_cabo.py`, D-1157)
- [x] LP.3c2 Detalhar todas (3 opções e relatório), catálogo de perfis, editar diagramas (alterar/escalar ponto,
  redução de negativos) e altura da laje na RPU [tela] (`lajes/detalhar_rpus.py`, `lajes/diagramas_rpu.py`, D-1158)
- [x] LP.4 Hiperestático na grelha: caso «Hiperestático de protensão» pela curvatura livre P·e por barra
  (`contrato.EngastamentoBarra`), combinações com γp 1,2/0,9, «Calcular hiperestático» e combinação HIPER em planta
  [cálculo] (`lajes/hiperestatico.py`, D-1159; «Forças de alívio» e o hiperestático no ato ficam para depois)
- [x] LP.4b Hiperestático no ato (caso em t = 0, combinação ATOPRO com PP e γ 1,0/0,9, tensões do ato com γp·P0 e
  0,7·fckj/1,2·fctk,inf,j), forças de alívio (as forças nodais do hiperestático sem a curvatura livre: momento total),
  HIPER/ATOPRO/ALÍVIO na Geral e no modo Elevação [cálculo] (`lajes/hiperestatico.py`, D-1230)
- [x] LP.4c Igualar ao TQS (confronto da LP.4b no EST-LAJE-PROT): P·e linear por barra no hiperestático e nas forças de
  alívio (cortante nas barras, `EngastamentoBarra.momento_j`), alívio só nas flechas (e a flecha passa a levar o cabo),
  ATOPRO com P0 = P∞/(1 − perda), 1,2·fct,m,j e extremos na largura, pé da elevação só com Mcab e Mf máx/mín, Mf de ELS
  tracejado [cálculo + tela] (D-1231; fator 0,636 do TQS em cartão)
- [x] LP.5a Cabos em planta: `CaboLaje` no pavimento, «Gerar todos» (número, força e perfil da elevação de cada RPU;
  cabos com o número da RPU), ancoragens pela seta da RPU (desenho do EAGLPRO; «nC» acima de 4 cordoalhas), alongamentos por ponta pelo atrito
  (9.6.3.3.2.2), Alterar dados, Inserir ativa/passiva, Inverter ancoragens (seleção por clique, «L» linha, «W»
  janela), Parâmetros de cabos (numeração, 1 ou 2 direções), dica do cabo, consistência [cálculo + tela]
  (`modelo/protensao_lajes.py`, `lajes/cabos_planta.py`, D-1232)
- [x] LP.5b Cabos em planta, edição: Dados cabo e Inserir cabo avulso, Inserir/Remover ponto e grips dos vértices,
  Inserir/Remover intermediária, desvio em furos e pilares (20.3.2.4–20.3.2.6, também no «Gerar todos»), altura do
  cabo do fundo gravada no «Gerar todos», interferência nos cruzamentos das 2 direções e sobreposição (20.3.2.3) na
  consistência e nos Parâmetros de cabos [cálculo + tela] (`lajes/edicao_cabos.py`, D-1233)
- [x] LP.6 Planta de cabos na prancha só com os cabos (elevação a 50 cm das pontas e a cada 100 cm, cotas entre os
  pontos, cruzamentos e linhas adicionais) e tabela de cabos com o número da RPU; «Adicionar elevação e cotas»,
  «Linhas adicionais» e grip preso a 1/12 no editor [prancha + tela]
  (`lajes/cotas_cabos.py`, `aplicacoes/cabos_laje_desenho.py`, D-1234)
- [x] LP.6b Elevação dos cabos na prancha (um desenho por grupo «F5 (4X)», H 1:50 e V 1:20 pelo critério, pontas,
  fim dos retos, pontos altos e baixos, alturas e distâncias, apoios), vista frontal das ancoragens por feixe (placas
  em pé numa linha) e o «Det. Fretagem» da calculadora de vigas protendidas (21.2.3) em 1:15 [prancha]
  (`lajes/elevacao_cabos.py`, `aplicacoes/elevacao_cabos_desenho.py`, D-1235)
- [x] LP.7a Punção com protensão: σcp,x/σcp,y pelos cabos a até 2d do pilar (menor entre local e RPU espalhada),
  Σ Pk,inf·sen α dos cabos a menos de d/2 (α no C′), colapso progressivo pelos cabos dentro do pilar (20.3.2.6)
  [cálculo] (`puncao/protensao.py`, D-1236)
- [x] LP.7b Cortante ao longo da RPU com σcp e a componente vertical dos cabos (19.4.1) no relatório do «Detalhar
  todas» [cálculo] (`lajes/cortante_rpu.py`, D-1237)
- [x] LP.8 3D e IFC dos cabos de laje [tela]: «Vista espacial» da aba Cabos na janela 3D única (cordoalhas com a
  capa, abertas a 8 cm nas placas, ancoragens ativa e passiva do VigaCalc, ponta de 90 cm, colisões) e IfcTendon/
  IfcTendonAnchor no IFC com armaduras (`lajes/cabos_3d.py`, D-1238)
- [x] LP.8b Colisão dos cabos com a passiva do pavimento (positivos, negativos, barras sobre o pilar, punção): choque
  pela capa, correção proposta (abaixar, levantar, passar do outro lado, desviar em planta), Vista espacial com a
  passiva e Central de avisos (`lajes/colisao_passiva.py`, D-1270) [tela]
- [x] LP.8c Cabos das lajes protendidas no viewer G14V (com «armaduras»): cordoalhas com a capa, ponta da ativa em aço
  nu, placas por instância do bloco do VigaCalc, ficha «Protensão» por feixe na laje, «Mostrar os cabos de protensão»
  [tela]
- [x] LP.9 [validação] EST-LAJE-PROT × TQS (#1070 P0 15 tf/cordoalha e perda diferida, #1071 ø50, #1073 mola G11;
  D-1271, D-1272)
- [x] LP.10 PavPlus protendido: RPU na direção das nervuras (erro de consistência, bloqueia o detalhamento),
  cabos distribuídos nas nervuras no «Gerar todos», faixa de apoio 20.3.2.2, cabo sobre cubeta (`lajes/pavplus.py`,
  D-1273) [tela]

## Fase LP — Lajes protendidas e editor de lajes protendidas (frente aberta em 05/12/2026, D-1150..D-1159)
Editor IGUAL ao Editor de Lajes Protendidas do TQS (EAGLPRO), vinculado ao pavimento; RPU e RTE só no editor, nunca no
modelador (Eng. Rodrigo, 05/12/2026). Especificação do EAGLPRO e capturas na pasta do projeto (fora do repositório).
Cabo pelo editor do `protensao/vpro.py`, verificação pelo motor do VigaCalc. Diagramas em planta no padrão já
implementado no Estructo.
- [x] LP.1a RPU e RTE no domínio do pavimento (`modelo/protensao_lajes.py`): dados da janela do TQS, contorno,
  espaçamento e posição dos cabos, consistência, comandos (criar, copiar, espelhar, desfazer) e arquivo
- [ ] LP.1b Editor de lajes protendidas (janela aberta pelo pavimento, abas Geral/Planta/Elevação/Cabos), modo Planta
  com Dados/Criar/Alterar RPU, Inserir RTE, ângulo, divisão, consistência [tela]
- [ ] LP.2 Extração da envoltória ao longo da RPU pela grelha, com a RTE e o ângulo [cálculo]
- [ ] LP.3 Modo Elevação: cabo da RPU pelo editor do `vpro.py`, modos Tensões/Passiva/Fissuração/Perdas [tela]
- [ ] LP.4 Hiperestático na grelha (casos «Hiperestático de protensão» e «Forças de alívio», γp 1,2/0,9) [cálculo]
- [ ] LP.5 Cabos em planta (gerar todos, ancoragens, inverter, interferências) [tela]
- [ ] LP.6 Prancha de cabos e tabela de cabos [prancha]
- [x] LP.7a Punção com protensão: σcp,x/σcp,y pelos cabos a até 2d do pilar (menor entre local e RPU espalhada),
  Σ Pk,inf·sen α dos cabos a menos de d/2 (α no C′), colapso progressivo pelos cabos dentro do pilar (20.3.2.6)
  [cálculo] (`puncao/protensao.py`, D-1236)
- [x] LP.7b Cortante ao longo da RPU com σcp e a componente vertical dos cabos (19.4.1) no relatório do «Detalhar
  todas» [cálculo] (`lajes/cortante_rpu.py`, D-1237)
- [x] LP.8 3D e IFC dos cabos de laje [tela]: «Vista espacial» da aba Cabos na janela 3D única (cordoalhas com a
  capa, abertas a 8 cm nas placas, ancoragens ativa e passiva do VigaCalc, ponta de 90 cm, colisões) e IfcTendon/
  IfcTendonAnchor no IFC com armaduras (`lajes/cabos_3d.py`, D-1238)
- [x] LP.8b Colisão dos cabos com a passiva do pavimento (positivos, negativos, barras sobre o pilar, punção): choque
  pela capa, correção proposta (abaixar, levantar, passar do outro lado, desviar em planta), Vista espacial com a
  passiva e Central de avisos (`lajes/colisao_passiva.py`, D-1270) [tela]
- [x] LP.8c Cabos das lajes protendidas no viewer G14V (com «armaduras»): cordoalhas com a capa, ponta da ativa em aço
  nu, placas por instância do bloco do VigaCalc, ficha «Protensão» por feixe na laje, «Mostrar os cabos de protensão»
  [tela]
- [x] LP.9 [validação] EST-LAJE-PROT × TQS (#1070 P0 15 tf/cordoalha e perda diferida, #1071 ø50, #1073 mola G11;
  D-1271, D-1272)
- [x] LP.10 PavPlus protendido: RPU na direção das nervuras (erro de consistência, bloqueia o detalhamento),
  cabos distribuídos nas nervuras no «Gerar todos», faixa de apoio 20.3.2.2, cabo sobre cubeta (`lajes/pavplus.py`,
  D-1273) [tela]
- [x] LP.10c [validação] PavPlus e cordoalha × TQS (OBRA-4, só leitura): RPU oblíqua só é erro no trecho que atravessa
  cubeta; o TQS não leva os cabos às nervuras (Estructo mantém); área da cordoalha das lajes = 1,002 cm² (D-1273, D-1276)

## Fase T — Importação de edifício detalhado do TQS (PLANEJAMENTO 13.8, gate G11T, D-10, pedido de 16/11/2026)
Começa só depois da Fase P (editor de armaduras 2D e ferro inteligente), do detalhamento padrão de cada tipo de elemento
e do fluxo de emissão (G11A). Sem análise nem dimensionamento: as armaduras chegam verificadas do TQS e o Estructo
remonta as fôrmas, detalha as fôrmas e emite. Fontes só LDF e DXF (CLAUDE.md). Edifícios reais, LDFs e DXFs ficam em
`privado/` ou no `estructo-baselines`; no repositório só DXF e LDF sintéticos no mesmo formato. Cada leitor ganha teste
com arquivo sintético montado à mão a partir do formato documentado em `docs/desenho/PADRAO-DESENHO-ARMACAO.md`.
- [x] T.0 [validação] O Eng. Rodrigo escolhe 2 a 3 edifícios reais (um pequeno; um com nervurada, pilar de seção
  variável ou viga inclinada; um com sapatas e blocos), informa a versão do TQS e o `LAYERST.DAT` de cada um e exporta
  para `privado/IMPORT-TQS/<edifício>/`: LDF das plantas, DXFs das plantas de fôrmas e DXF de armadura de cada elemento
  (com a tabela de ferros e o resumo de aço). Aprova antes as tolerâncias do aceite (geometria da fôrma, comprimento e
  peso por bitola) (05/12/2026: escolhidos E26010-RES-RANGEL-MOD-2_0 (blocos), E26011-YARA E MOACIR_R01 (blocos) e
  E26026-RES-RONALDO_0 (sapatas), lidos direto do `C:\TQS` do Eng. Rodrigo, sem cópia; tolerâncias da resolução da
  listagem aprovadas, D-797 DECIDIDA)
- [ ] T.1 Fôrmas pelo LDF (caminho principal): generalizar `estructo/tqs/importar_ldf.py` (K.7a, K.7b, feito para o
  Mod-Padrão) a qualquer edifício, com assistente de cotas e pés-direitos e relatório do que ficou fora
  - [x] T.1a (22/11/2026) Comando BIM › TQS › «Importar do TQS»: escolhe a pasta, cotas/alturas/repetições pela listagem
    (D-520), cargas por nome, concentradas e de pilar (D-521), janela de conferência e relatório. Mod-Padrão sem erros.
    PR rascunho, aguarda o ok visual.
  - [ ] T.1b Edifício completo (D-523): viga de seção variável inteira com a seção por trecho na planta, trecho nulo,
    espelho real da escada, apoio do pilar que nasce, viga fictícia (FIC/PF), PAX conferido no E3D, pilar em sapata de planta
    intermediária no solo com a HFUN (decisão de 23/11). Os dois edifícios entram sem erros
    - [x] T.1b1 (28/11/2026) Guilherme-Anna: as cinco grelhas montam. Lajes `TRELICADA` do TQS entram como treliçadas
      com os blocos (D-792; vigotas conferidas com a TREFER.LST), nervurada unidirecional na grelha, vazio contínuo
      sem travar a Central, pilar que nasce sobre pilar (D-793)
    - [x] T.1b2 (28/11/2026) Molas G7 como o GREFOR.LST do TQS (D-794, decisão do Rodrigo): viga inclinada pelas
      cordas, pilar circular como corda × diâmetro, Σ pelos pés-direitos; 129 de 138 apoios do Guilherme-Anna a 2 %
    - [x] T.1b3 (28/11/2026) O que ainda segurava o Guilherme-Anna: G7 do pilar vinculado no solo em planta elevada (feito, D-794
      item 4), mudança de seção dentro do pilar sem nó na grelha (feito, mecanismo do ático), P1 do pórtico com viga
      inclinada e trecho curto (feito, D-795), linha da malha perto de lado quase paralelo (feito, D-796, era o
      S3-RESIDUO); o processamento global do Guilherme-Anna (pórtico e vigas) termina sem erro
  - [x] T.1c (24/11/2026) Blocos de fundação do TQS (`FUNDACAO` do LDF) viram `BlocoEstacas`: contorno, altura, DFS,
    estacas do catálogo com o número, o diâmetro e o espaçamento do TQS (D-527). Os 12 blocos do Mod-Padrão entram
  - [x] T.1d (28/11/2026) Sapatas do TQS (`FUNDACAO` do LDF com o 1º número 0) viram `Sapata`: base, altura, h0,
    colar, ângulo e DFS (D-790). As 27 sapatas do Guilherme-Anna entram e batem com a DIMSAP.LST
- [ ] T.2 Fôrmas pelo DXF (reserva e conferência): leitor da planta de fôrmas pelas camadas do `LAYERST.DAT` de fôrmas
  e pelas etiquetas (`V12 15×50`, `P5 20×60`, laje e espessura); pilares (contorno e nome, reaproveitando o
  reconhecimento do CalcPunc `importacao_tqs/`), vigas (faces paralelas e etiqueta), lajes (região fechada e etiqueta),
  eixos e níveis; entidades em OCS convertidas com `ent.ocs().to_wcs` (Lições aprendidas, 20)
- [ ] T.3 Janela de conferência por pavimento: DXF do TQS ao fundo, elementos reconhecidos por cima com grau de
  confiança, lista de pendências; aceitar e corrigir só pelos comandos de domínio (desfazer, MCP); nada entra no modelo
  sem aceite
- [ ] T.4 Planta de fôrmas do Estructo gerada do modelo importado e comparada automaticamente com a do TQS (contornos,
  cotas, etiquetas), com relatório de diferenças
  - [x] T.4a (28/11/2026) Comparação com o `FOR<nnnn>.DXF` (`tqs.formas_dxf`): contorno e camada da situação de cada
    pilar (PILARES, PILMOR, PILNASC, círculos), nome e seção dos pilares (NOMEPIL, DIMPIL), nome, seção e desnível das
    vigas (NOMEVIGA, DIMVIGA, título e fictícias pelo LDF); tolerância provisória de 1 mm (D-798). Achado: o `DFS` por
    trecho do LDF passa a ser lido. 02-TERREO do edifício de conferência: só a V209 difere (desnível em parte dos
    trechos, D-798). Pendentes: cotas, lajes, comando na tela com relatório
  - [x] T.4b (29/11/2026) Lajes (NOMELAJE, DIMLAJE: nome pelo título do LDF, espessura, nome dentro da laje certa) e
    sapatas (SAPATAS: arestas da base, do colar e das quinas; título na camada «73»). Achado: a folga do colar saía do
    «PX» do LDF, às vezes de uma seção antiga do pilar; agora sai da seção real (D-799). 18/18 sapatas do 00-TOPO-FUN
    do edifício de conferência conferem com a FOR0002
  - [x] T.4c (29/11/2026) Eixos (EIXOS, TITEIXOS) e cotas (COTAS: valor e os dois pontos medidos; a cota só é usada se o
    valor for a medida). Os dois pontos precisam cair numa face, centro de pilar ou sapata ou eixo do Estructo; sem
    eixos no Estructo, valem os da fôrma do TQS, contadas à parte (D-799). 00-TOPO-FUN: 28 de 39 conferem contra o
    Estructo, 8 medem só entre eixos do TQS e 3 de um ponto que a própria fôrma do TQS não desenha (notas, D-799)
  - [x] T.4d (29/11/2026) «TQS › Conferir a fôrma»: a pasta do edifício do TQS, uma linha por planta (o que foi
    conferido e quantas diferenças), as diferenças e as notas da planta escolhida, dois cliques levam ao elemento ou ao
    ponto da cota, «Copiar relatório» (`tqs.formas_dxf.conferir_edificio`)
  - [x] T.4e1 (29/11/2026) Faces e pontas das vigas (camada VIGAS) e bordas livres das lajes (237, BURACO) na
    conferência da fôrma: cada linha de um lado coberta pelas paralelas do outro a até 1 mm (D-798), nos dois sentidos;
    o trecho que sobra é a diferença, com o comprimento (a ponta da viga que termina antes ou depois da do TQS); trecho
    dentro ou sobre pilar, sob viga ou na divisa entre duas lajes não conta (`formas_dxf._faces_das_vigas`,
    `_bordas_das_lajes`). Pontas do Guilherme-Anna com o T.5N2d: nenhuma barra passa da viga (sobra 1 mm de
    arredondamento nos estribos da V201, V202, V212, V219)
  - [x] T.4e2 (29/11/2026) Faces das vigas e lajes conferidas na FOR0004 real do 02-TERREO do edifício de conferência
    (cópia da ponte, SHA-256 conferido): 14/14 lajes sem diferença (depois de a viga partida em vários contornos
    esconder a borda inteira); 24 vigas com 62 diferenças, sem nenhuma ponta de viga mais curta que a do TQS. A maior
    parte é a regra de desenho do encontro (J.2c: a viga de apoio por cima; o TQS desenha inteira a que segue), a
    decidir pelo Eng. Rodrigo; o resto são degraus de 1 a 3 cm (V213/V203, V208, PAR3, V212 nos pilares circulares),
    a face da V209 (desnível por trecho, D-798) e a V904 (viga do patamar), que a fôrma do TQS não desenha em VIGAS
  - [x] T.4f (29/11/2026) Desnível do topo por trecho guardado na viga (D-798, recomendação adotada): chave «dfs» do
    trecho em `Viga.secoes_trecho`, a viga continua uma só como no TQS; pórtico (barra no centroide abaixo do topo do
    trecho), 3D, planta (seção do trecho com o desnível no círculo; no trecho do título, sob a face de baixo), fôrma do
    TQS, tirante do pilar e aviso na ida ao TQS. V209 do Guilherme-Anna: S1 19/30 com DFS 20, o resto 19/50. Pendente:
    degrau do topo no detalhe da viga (aviso na Central até a fatia seguinte)
  - [x] T.4g (29/11/2026) Fôrma lida direto do `FOR<nnnn>.DWG` nativo do TQS (`estructo/tqs/formas_dwg.py`), para os
    edifícios processados no TQS de licença acadêmica, que não exporta DXF: LINE, CIRCLE, TEXT, POLYLINE pelo nível do
    TQS (o número do `LAYERST.DAT`); sem DXF na pasta, a conferência usa o DWG. Cotas (IPOCOT) não lidas. FOR0004 do
    edifício de conferência: o DWG dá as mesmas entidades e as mesmas 62 diferenças que o DXF exportado pelo TQS
  - [x] T.4h (30/11/2026) Encontros de vigas como o TQS pelos edifícios de teste EST-ENC-… (TQS V26.8.42, sem edição à
    mão): viga fora de esquadro para na linha da face da outra (alcance pelas faces paralelas), viga mais larga que o
    pilar sem traço atravessado (fenda do recorte vira anel e furo), lascas de menos de 1 mm do recorte somem
    (abertura), conferência aceita a face fora de esquadro que cobre a ponta a 1 mm. EST-ENC-CIRCULAR 16 → 0
    diferenças; EST-ENC-CANTOS 18 → 10 (com a regra da mais alta inteira do #840: 6, só a célula C); FOR0004 62 → 32
    (com o #840: 7). Testes em `tests/test_planta_encontros_tqs.py`
  - [x] T.4f2 (29/11/2026) Degrau do topo no detalhe da viga (D-798), como a V209 do TQS: `VigaEntrada.desniveis`
    (degrau na face do pilar do lado do trecho alterado); elevação com o topo de cada trecho e a face do degrau, sem
    linha dentro da peça; barra de cima que passa o degrau é interrompida (`armacao.degraus_do_topo`): o lado baixo
    segue reto ℓb,nec além do degrau sem a redução As,calc/As,ef (escolha do Eng. Rodrigo em 29/11, EST-ENC-DEGRAU do
    TQS), o lado alto começa no cobrimento com a perna de ℓb,nec (α = 0,7, As,calc/As,ef real do apoio) até h − 2c − 2φt,
    com aviso se não couber; a barra reta fica sob o topo mais baixo dela (barra do TQS também); no corte, a barra
    rebaixada sai Δ abaixo. A ida ao TQS leva b, h e DFS de cada trecho («trechos»); a ponte ainda avisa para alterar
    o trecho à mão (API a conferir no TQS)
- [ ] T.5N Armadura pelo DWG NATIVO do TQS (decisão do Eng. Rodrigo em 23/11/2026: «a partir dos DWG nativo do TQS, sem
  ser em DXF»): ler o «Ferro Inteligente» (IPOFER) direto do DWG R10 do TQS; formato em
  `docs/inventario/TQS-DWG-FERROS.md`; dúvidas na D-524
  - [x] T.5N1 Leitor do DWG e do Ferro Inteligente das vigas (`estructo/tqs/dwg_ferros.py`): posição, tipo (reto,
    estribo, grampo), quantidade, multiplicador, bitola, reto e dobras, face, seção do estribo, faixas com espaçamento,
    linhas do ferro; conferido nas 10 vigas do Mod-Padrão e contra as capturas da V1 e da V8
  - [x] T.5N2 Posições lidas viram a armação da viga importada (`tqs.armadura_vigas`, `Viga.armadura_tqs`), com os
    números do TQS, no lugar da armação calculada; opção na janela «Importar do TQS» (pasta VIGAS, NOMVIG.DAT)
  - [x] T.5N2b Trava «importado do TQS» no editor de armaduras, com «Liberar armadura do TQS» (24/11/2026)
  - [x] T.5N2c Conferência lado a lado da armadura do TQS com a armação calculada pelo Estructo («TQS › Conferir com o Estructo», 24/11/2026)
  - [x] T.5N3a Pilares pelo desenho do TQS (`<edifício>\PILAR`, NUMPIL.DAT; estribo e grampo poligonais, faixas por lance; D-525)
  - [ ] T.5N3b Blocos e sapatas pelo mesmo leitor (`FUNDAC`, NOMBLOF.DAT)
    - [x] T.5N3b1 Blocos de 2 estacas nas famílias do arranjo da prancha 007 (anel, tirante, superior, estribos; 24/11)
    - [x] T.5N3b2 Blocos de 3 estacas (malhas C=VAR, tirantes nos lados, cinta em anel) e de 4 em grade (pele, tirantes e gaiolas); D-528
    - [x] T.5N3e Sapatas pelo desenho do TQS (`FUNDAC`, NOMSAPF.DAT → `<projeto>S<nnn>.DWG`, `Sapata.armadura_tqs`): malhas
      de baixo com os números, retas e pernas do TQS, trava no editor; 27/27 iguais à DIMSAP.LST (28/11/2026, D-790)
  - [x] T.5N3c Lajes pelo mesmo leitor (ARP/ARN da planta; vertical numerada depois da horizontal, D-526)
  - [x] T.5N3d Trava «importado do TQS» também no editor do pilar, do bloco e das lajes (24/11/2026)
  - T.5N3f Escadas pelo desenho do TQS: fora da fila (Eng. Rodrigo, 28/11/2026 18h38 Cuiabá: «A escada detalhada
    no TQS não fica boa, vamos ignorar ela»); a escada importada é detalhada pelo Estructo (P.6g)
- [ ] T.5 Leitor de armadura do DXF de elemento: chamadas (TEXTs separados, `quantidade N<marca> ø <bitola> [C/<esp>]
  C=<comp>`), polilinhas das barras rebatidas e medidas dos trechos, faixas de estribos e seções; chamada ligada à barra
  por proximidade e pela soma dos trechos igual ao `C=`; saída em lista de posições com grau de confiança. Perfis de
  leitura por versão do TQS e por `LAYERST.DAT` de armaduras (níveis 200–255 do desenho de elemento ou camadas do
  escritório). Quebrar por tipo:
  - (05/12/2026) Leitor geral feito (`tqs.dxf_ferros`, formato em `docs/inventario/TQS-DXF-FERROS.md`), só como reserva
    do elemento sem DWG nativo (`tqs.reserva_dxf`, D-1016): títulos e regiões dos elementos, chamadas em textos
    soltos (com o «C=» na linha de baixo e as faixas de estribo somadas), barra rebatida ligada pela soma dos trechos,
    tabela de ferros desenhada com os grupos de iguais. Pranchas do escritório: sapatas 14/14 conferidas, blocos
    23 a 37 por prancha, vigas 13/15
  - [ ] T.5a Vigas (V_7_4, A_9_13): lidas e conferidas com a tabela do DXF; entram como desenho (T.8); falta converter
    em ferros (estribos e barras com várias dobras)
  - [ ] T.5b Pilares (P_8_5): estribos chamados por lance não conferem com a tabela; entram como desenho (T.8)
  - [x] T.5c Sapatas e blocos (Fun_4_3, Fun_4_4) (05/12/2026): a sapata conferida vira `armadura_tqs` igual à do DWG
    nativo (20/20 posições das 10 sapatas da prancha 003 do Guilherme-Anna iguais ao DWG e à `_TB.LST`; detalhes
    iguais aos nativos); blocos lidos e conferidos, entram como desenho (T.8) até a conversão pelas famílias da T.5N3b
  - [ ] T.5d Lajes positiva, negativa e cisalhamento (L_3_14, L_3_15, L_3_4)
  - [ ] T.5e Reservatórios (EE_25_1); escadas fora (pedido de 28/11/2026, ver T.5N3f)
- [ ] T.6 Conferência das posições lidas contra a tabela de ferros e o resumo de aço do próprio DXF (marca, quantidade,
  bitola, comprimento, peso por bitola); divergência vai para a Central de avisos e a posição não vira ferro
  - [x] T.6a (28/11/2026) Leitor da tabela de ferros do TQS (`<prancha>_TB.LST`, `tqs.tabela_ferros`), guardada na
    armadura importada (`armadura_tqs["tabela"]`), e conferência posição a posição (aço, ø, quantidade, C ± 1 cm) no
    «TQS › Conferir com o Estructo», agora também com as sapatas; 27/27 sapatas do Guilherme-Anna conferem
  - [x] T.6b (28/11/2026) Divergência para a Central de avisos (erro TQS-TAB por posição, origem «importação do
    TQS», pelos detalhes gravados no edifício) e posição divergente marcada (`tqs.conferencia.posicoes_divergentes`)
    para o T.7 não a converter em ferro do editor
  - [x] T.6c (28/11/2026) Resumo de aço da `_TB.LST` (por bitola da prancha e por elemento) contra o desenho
    importado, no «Conferir com o Estructo» (tolerância PROVISÓRIA da D-797, a resolução da listagem, a aprovar no
    G11T); as 27 sapatas e as três pranchas de fundação do Guilherme-Anna ficam dentro dela; lajes pelo título da
    listagem. A tabela é a da listagem `_TB.LST` do TQS, não a do DXF
- [ ] T.7 Posições conferidas (sem as de `posicoes_divergentes`, T.6b, e sem os elementos sem tabela do TQS) viram barras do editor 2D (ferro inteligente da Fase P) ligadas ao elemento importado, com
  origem «importado do TQS» e trava de cálculo (o Processar não recalcula nem apaga); tabela geral e resumo só pelo
  `estructo/desenho/tabela_aco.py`; desenho pelas pranchas do escritório
- [x] T.8 Reserva como desenho: DXF de elemento que não passou na conferência entra na folha como bloco convertido para
  as camadas do Estructo, marcado «desenho importado, sem ferro inteligente»; aço no resumo só pelo declarado na tabela
  do TQS, marcado; comando para promover a ferros depois de corrigir as pendências (05/12/2026: `tqs.reserva_dxf`;
  `desenho_tqs` no pilar, viga, bloco e sapata; o Detalhar põe o desenho no lugar do detalhe calculado, nos níveis do
  Estructo (barra azul em FERRO, título de 4 mm); relação e resumo da prancha pela tabela do DXF; sem marca na prancha
  (Eng. Rodrigo, 05/12: «Não insira a marca TQS»; a marca do desenho e do aço declarado fica só na Central e no
  memorial): origem e pendências na Central de avisos (TQS-DXF); fôrma alterada
  marca o desenho como na T.9; «TQS › Promover a ferros» relê o DXF corrigido, num desfazer; D-1016)
- [x] T.9 Emissão dos detalhes importados como os nativos (puxar por pavimento, montagem automática, lista de emissão,
  revisões); fôrma alterada depois marca o detalhe importado como desatualizado e pede confirmação; origem na prancha e
  no memorial (05/12/2026: `tqs.forma_importada`; a importação grava a fôrma de cada armadura do TQS, D-1015; fôrma
  alterada = ⚠ na árvore e no Detalhar, que não refaz e pergunta «Manter a armadura do TQS na fôrma nova?»; a
  emissão pede confirmação; pendência e observação no memorial; na prancha, sem marca: «Não insira a marca TQS», Eng.
  Rodrigo, 05/12/2026)
- [x] T.10 [validação] Aceite do G11T nos edifícios do T.0 (PLANEJAMENTO 13.8): fôrmas, posições contra as tabelas do
  TQS, fração que caiu na reserva por tipo, pranchas emitidas em DXF e PDF com capturas, tempo e ações medidos num
  pavimento. ACEITO pelo Eng. Rodrigo em 06/12/2026 («Aceitar com a L102 pendente»): OBRA-1 106/106 elementos, 0/404
  posições, fôrma 2 (V106 1 cm aceita, L102 pendente de conferência no Modelador); OBRA-2 168/169, 1/703, fôrma 0;
  OBRA-3 124/124, 0/500, fôrma 12 (VP101/V901 da fôrma do TQS desatualizada, aceita). Cotas da fôrma: 57/57, 622/637,
  389/399. Pendente: L102 da OBRA-1
  - [x] T.10a (05/12/2026) Números do aceite (`tqs.aceite`) e ferramenta `tools/aceite_g11t.py` (importar, conferir a
    fôrma, Detalhar, contar, montar as folhas de um pavimento e emitir em DXF e PDF, medindo o tempo); relatório por
    edifício em `privado/aceite-g11t/`. Achado corrigido: um pilar que não se desenha derrubava o Detalhar inteiro
  - [x] T.10b Vigas importadas detalhadas mesmo quando a grelha do pavimento não resolve (Rangel 44, Yara 58, Ronaldo
    23 vigas lidas e sem detalhe)
  - [x] T.10c Pilares do TQS: estribo do primeiro lance e arranjo das barras («sem posição estribo no lance», «o
    arranjo não dá as barras»; 61 + 15 lances nos quatro edifícios)
  - [x] T.10c2 Pilar com barra que atravessa dois lances do TQS (Ronaldo P21/P22: o N6 do lance 3 sobe pelo 4, que fica
    sem posição longitudinal). Feito: o lance de cima sem barra desenhada fica com a que vem de baixo quando ela cobre
    mais da metade dele (cotas do Estructo), as mesmas barras contadas uma vez
  - [x] T.10d Lajes: ARP/ARN sem o sufixo H/V (nenhuma planta lida nos quatro edifícios)
  - [x] T.10h Topo do pilar importado acompanha o desnível das vigas e lajes que chegam nele (Eng. Rodrigo, 05/12/2026,
    Ronaldo): o topo mais alto entre elas, com nível auxiliar, DFS e rebaixo (`Pilar.desnivel_topo`)
  - [x] T.10i Trecho excedente das vigas nos encontros (Ronaldo): o canto em L do 3D tratava como L a viga que chega
    no nó do meio de outra (T) e esticava duas vezes (toco de b/2 a b além da face, 80 no Ronaldo → 0)
  - [x] T.10k Cargas de viga faixa (Eng. Rodrigo, 05/12/2026): carga por área na viga (kN/m² × b, D-1017), «FAI» do
    LDF marca a viga faixa; V901 do Ronaldo conferida contra a grelha do TQS (FOR0004M.GRE)
  - [x] T.10j Sapatas S17 e S26 do Ronaldo giradas 180° em relação ao TQS (a conferência da fôrma já aponta 8 de 12
    arestas fora). Feito: a excentricidade do TQS é a do pilar em relação à sapata (D-790)
  - [x] T.10e Posições que faltam (06/12/2026): estribo fechado com o lado de cima sobreposto (0x114 do IPOFER,
    D-1018), furo em viga com o reforço do «Det. Fk» (T.10e2, V122 da Yara, V123 e V108 do Rangel), bloco de 1 estaca
    (T.10e3), elementos iguais da prancha («B4=B13 (X6)») com o desenho do primeiro (T.10e4, D-1019), «--VAR-» na
    tabela, entidade do DWG com o prefixo do bit 0x80. Medido: Rangel 104/106, Yara 168/169, Ronaldo 122/124 elementos
    sem divergência. Sobra: cinta em anel dos B11/B18 do Rangel (C = perímetro + 40ø da D-528 dá 542, o TQS 537: cartão
    ao Eng. Rodrigo); ø5 das pranchas de vigas ~1 kg abaixo (consequência da D-1010)
  - [ ] T.10f Fôrma: feitos (06/12) blocos fora da camada SAPATAS, fôrmas DWG com prefixo (Ronaldo FOR0003/6/7),
    encontro em T pela altura do trecho (Yara V149 × V119), bloco «0003» = B20/B21/B25/B26 pelo número, lajes com
    borda «ENG» (ático da Yara), positiva do TQS na laje treliçada, 2ª dobra no negativo de laje; «EXC» do trecho no
    LDF, degrau de altura no meio da viga (V102, V126, V109), «BURACO» do LDF como furo na laje, cotas no degrau e em
    face fora de esquadro, tabela de consumo embaixo da planta quando ao lado não cabe (Yara na A0 a 1:50). Yara 57 →
    14 diferenças. (06/12, PR #996) restos fechados: faixa junto ao pilar até 5 mm (D-1210), espinho, ponta no pilar,
    tracejado sob face vista, variação de seção (241/PILMOR), PC1nn (D-1211), sapatas e laje; fôrma 2/0/9 (sobram V106
    aceita, L102 a conferir, VP101/V901 com fôrma do TQS desatualizada). Falta: ok visual, cotas e aceite final
  - [x] T.10l Peso próprio da laje treliçada importada (achado VI.10, OBRA-1 +51 % no PP, 06/12/2026): o LDF do TQS V26
    cola a 1ª coordenada negativa no comando («VNERV-4833.94, -249.57») e o 100 na chave («ESX100.0000»); os 616
    VNERV da OBRA-1 caíam como «comando não lido» e as 14 treliçadas pesavam como maciças (D-57). Leitor aceita a
    coordenada colada em VNERV, CAPITEL e BURACO e a chave colada no número. Teste `tests/test_tqs_trelicada_t10l.py`
    (oráculo à mão: (γc − γEPS)·V por bloco)
  - [x] T.10n Cotas da fôrma importada (06/12/2026, D-1212, decisões do Eng. Rodrigo «Trazer as cotas do TQS» e «Uma
    casa só quando houver»): cotagem associativa do DWG nativo decifrada (117/117 iguais ao DXF), cotas e eixos da
    fôrma do TQS na planta do Estructo (`tqs.cotas_forma`, paramétricas nos vértices, estilo G.19), estilo de fôrma com
    uma casa só quando a medida pede (158,5 e 19) na tela, no DXF e no PDF
  - [x] T.10m2 Cobrimento das vigas que o RELGER não lista (achado C10 da VI.10b8, 07/12/2026, D-1214): ESTRIB.LST
    para as vigas fora do RELGER (que guarda só a última rodada do CAD/Vigas) e, sem listagem, o `beamCover` dos
    critérios do TQS. Teste `tests/test_tqs_cobrimento_estrib_d1214.py`
  - [x] T.10o fck do edifício do TQS sem a API (achado da 9ª rodada VI.10, OBRA-3 estribo mínimo C30 × C40, 07/12/2026,
    D-1215): vigas e lajes pelo CRITESC.DAT da raiz (conferido com GRELHANL e CRESCRIT), pilares pelo SELEC, fundações
    pela FUNDAC; janela de importação preenchida; validação por obra avisa RELGER com fck antigo. Teste
    `tests/test_tqs_criterios_pasta.py`
  - [x] T.10o2 fck das vigas por planta na comparação (10ª rodada VI.10, 09/12/2026, D-1215): o TQS da OBRA-3 dimensionou
    as vigas do 02-SUPERIOR em C40 e as das outras plantas em C30 (ESTRIB.LST); `importar(..., fck_vigas_por_planta=True)`
    na validação e na tela põe o fck da listagem em cada planta (decisão do Eng. Rodrigo, 09/12). Classe das vigas protendidas = fck da
    planta delas
  - [x] T.10g Prancha de vigas com muitos detalhes: a relação do aço cresce para baixo sem limite e cobre as
    OBSERVAÇÕES (02-SUPERIOR do Rangel depois da T.10b). Feito: tabela dupla (escolha do Eng. Rodrigo, 05/12/2026), colunas
    encostadas crescendo para a esquerda e o resumo centrado embaixo
  - [x] T.10q Fundação fictícia do TQS com apoio elástico numa planta elevada (IP.1, D-1370, 07/12/2026): o FUNDACAO
    FICTICIO com `APO 'EC' CML … ELA …` vira `Pilar.apoio_na_planta` (sem lance), nó do pórtico com as 6 molas sem
    barra de pilar nem trecho P1, apoio elástico contínuo na grelha; as vigas apoiadas só nele deixam de ser mecanismo.
    Teste `tests/test_tqs_apoio_na_planta.py`
  - [x] T.10r Pilar que nasce em laje apoiado no pórtico (IP.2, D-1371, 07/12/2026): base com apoio vertical, faixas
    da laje no plano e giros livres; a carga dele vai à barra de laje da grelha (normal do pórtico nas vigas, descida
    na transferência). Leila: γz 4,3 → 1,13. Teste `tests/test_pilar_nasce_laje_ip2.py`
  - [x] T.10r2 IP.2c/IP.2d (D-1372, 08/12/2026): rigidez da laje (grelha da planta) na base do pilar que nasce em laje e
    no apoio elástico na planta, critério `portico_mola_da_laje`; Leila: apoios 238 m → 2,3 cm no PP
  - [x] T.10r3 IP.2e (D-1373, 08/12/2026): giro da laje carregada na base do pilar que nasce nela (momento k·θ0 por
    caso), critério `portico_giro_da_laje`; Leila P302 base 0,13 → 0,63 tf·m (TQS 1,33)
  - [x] T.10r4 IP.2f (D-1374, decidida 07/12/2026): estribo do pilar com a dispensa do mínimo de cortante como o TQS
    (VSd ≤ Vc com compressão; só a 18.4.3), critério `pilares_dispensa_minimo_cortante_tqs`
  - [x] T.10r5 IP.2g (D-1375, 08/12/2026): mola e giro da laje com a rigidez da análise global (15.7.3, lajes 0,3 e
    vigas 0,4), como o Modelo VI do TQS; Leila P302 base 1,01 tf·m (TQS 1,33)
  - [x] T.10r6 IP.2h (D-1376, 09/12/2026): nó mestre com elos rígidos aos nós de laje da seção do pilar que nasce em
    laje, como as barras RIGID do TQS; Leila P303 4,9 → 11,0 cm²
  - [x] T.10r7 IP.2i (D-1377, 09/12/2026): rigidez 3 × 3 da laje com os termos cruzados na base do pilar que nasce em
    laje, critério `portico_mola_da_laje_acoplada`; Leila P302 base 1,00 → 1,33 tf·m (TQS 1,33)
  - [ ] T.10r9 Modelo VI (ADR-0016, aprovado em 10/12/2026): TODAS as lajes de TODAS as plantas dentro do pórtico,
    como o TQS, quando o edifício estiver em `modelo_estrutural = "VI"`
    - [x] VI.1 (10/12) Superelemento por condensação estática (Guyan) no solver, com recuperação dos nós internos
      (`solver/superelemento.py`, `Problema.superelementos`); oráculos: balanço à mão e pórtico com laje maciça e
      nervurada igual ao modelo completo
    - [ ] VI.2 Montagem do pórtico em VI com a grelha reduzida de cada planta (nó mestre do pilar, diafragma)
      - [x] VI.2a (10/12) `modelo_vi.incorporar_lajes`: barras de laje no pórtico, vigas divididas, base do pilar que
        nasce em laje por elos (D-1411); Leila monta e resolve
      - [ ] VI.2b Ligar ao processamento quando `modelo_estrutural = "VI"` (junto com a VI.3) e sem as aproximações IP.2
    - [ ] VI.3 Cargas das plantas direto no superelemento (sem ANA-02 em VI)
    - [ ] VI.4 Aviso «pilar nascendo em laje pede Modelo VI» no Modelo IV
    - [ ] VI.5 Comparação: Leila e edifício EST-… com laje maciça rodado no TQS em Modelo VI
  - [ ] T.10r8 IP.2k (fila, decisão do Eng. Rodrigo em 09/12/2026 de fechar a IP.2 sem ela): Leila P302–P307 com Md a
    0,76–0,93 do LISPIL do TQS; recalque da laje e diafragma rígido não explicam; resto na divisão dos giros base/topo
    (o TQS gira menos no topo; hipótese: a laje do ático dentro do pórtico, Modelo VI)
    - [x] T.10r8a IP.2k1 (10/12) Recalque da laje carregada na base (D-1410, `portico_recalque_da_laje`): uz e N da base
      iguais ao TQS (P302 −28 × −30 mm, 0,90 × 0,88 tf); momento quase igual. Resto diagnosticado: laje no pórtico do
      Modelo VI (cobertura e ático); decisão do Eng. Rodrigo
  - [x] T.10r9 BOT.1 (D-1420, D-1421, 10/12/2026): pórtico do Botanique monta. Pilar «NAS AP<pilar>» do TQS nasce sobre
    o pilar (área comum na C-05, não só o centro) e a base liga ao nó do de baixo por trecho rígido, sem vínculo de
    fundação no meio do prédio (P702 sobre o P20, como a barra 12493 do .POR); viga que cruza as duas abas de um pilar
    em U apoia em cada aba e segue contínua pela abertura (V1030 no P13, barras 13413/13414 do .POR). Pórtico resolve
    os casos verticais e o desaprumo em X
  - [x] T.10r10 BOT.2 (D-1422, D-1423, 10/12/2026): desaprumo em Y do Botanique resolve. Nervurada sem vazio inteiro
    alinha a malha pelo vazio corrente (L202, L801, L902: a grelha do TELHADO monta e P913/P914/P922/P923 ganham a mola
    da laje); o desaprumo das cargas da viga que fecha o U do P13 (duas pontas no mesmo nó) vai ao nó, sem o torçor que
    só o J simbólico (D-180) resistia. Os 7 casos do pórtico resolvem
  - [ ] T.10r11 BOT.3: grelhas que ainda não montam no Botanique: 01-TOPO-FUND1 (K3-NO-SOLTO) e 06-LAZER (L413 sem
    apoio); a lasca de 0,16 mm da 05-GARAGEM saiu na BOT.2
  - [x] T.10r12 D-1520 (10/12/2026, VI.5 OBRA-9): o topo do pilar no pórtico desce só pelo rebaixo próprio («DFT»);
    o desnível que só acompanha o DFS das vigas e a laje (T.10h) fica na planta, como o FOR0001.POR do TQS (P206 até
    7,30, não 8,00; P102 «DFT 25» até 3,83)
  - [x] T.10r13 D-1521 (10/12/2026): a viga que chega ao pilar com topo na planta vai ao pórtico sem o DFS (nós no meio
    da alma de uma viga da planta), sem o braço rígido longo (OBRA-13 Ático DFS 150: 1,60 m)
  - [x] T.10r14 D-1523 (10/12/2026, VI.5 OBRA-9): a viga cuja largura cobre o centro do pilar (eixo fora da seção)
    liga ao pilar por trecho rígido, como a barra 483 do TQS (P205 na V211, 8 cm fora do eixo); antes a base ficava solta
  - [x] T.10r15 D-1525 (10/12/2026, VI.5 OBRA-9): a viga cuja largura entra na seção do pilar (eixo fora dela) se
    apoia nele por trecho rígido, como a V207 no P26 do TQS; antes passava solta e o canto com a V209 descia 76 a 80 mm
- [ ] T.11 Caminho inverso: criar no TQS um edifício montado no Estructo (pavimentos e elementos lançados no Modelador
  Estrutural), pela ponte Python com o TQS do Eng. Rodrigo; pausado em 24/11 e retomado pelo Eng. Rodrigo em 27/11/2026
  («gerar um edifício no Estructo, rodar nele, exportar para o TQS pela ponte, processar por ele e comparar»). Gravar na
  pasta do TQS só com liberação explícita do Eng. Rodrigo (CLAUDE.md), só em pasta nova (D-656)
  - [x] T.11a (27/11) Estudo de viabilidade (`docs/inventario/TQS-PONTE-PYTHON.md`): o pacote `TQS` 3.0.23 cria edifício,
    plantas, pilares, fundações, vigas, lajes e cargas e processa em lote; roda em 32 bits (dois processos) e não se
    distribui; sonda só de leitura `tools/tqs_ponte/sondar_v22.py` para as funções da V22 (D-657). D-656..D-658
  - [x] T.11b (27/11) Pacote de ida no Estructo (`estructo/tqs/ida.py`): JSON neutro em cm/tf (pavimentos, materiais,
    pilares, vigas, lajes, cargas, casos); oráculo à mão
  - [x] T.11c (27/11) Caminho escolhido pelo Eng. Rodrigo (D-657): V22 com o DWG de fôrmas. Como o Modelador só usa o
    DWG como referência e o lançamento é à mão, «TQS › Enviar ao TQS» grava numa pasta nova (fora do TQS) o DXF de
    fôrmas de cada planta, o roteiro de lançamento em cm e tf (`estructo/tqs/ida_roteiro.py`) e o pacote
  - [x] T.11d1 (27/11) «TQS › Conferir a montagem» (`estructo/tqs/conferir_ida.py`): lê a pasta do edifício montado no
    TQS (LDF, importador do K.7b), passa os dois edifícios pelo pacote de ida e compara plantas, pilares (centro e seção),
    vigas (b, h, DFS, eixo, carga linear) e lajes (espessura, rebaixo, contorno, cargas), 1 mm (item 1); translação
    comum da planta descontada e informada (D-680)
  - [x] T.11e (27/11) Montagem automática na V26 (pedido do Eng. Rodrigo: «para a V26», «o mais fácil possível,
    utilizando um modelo padrão»): `tools/tqs_ponte/montar_no_tqs.py`, roda no Python do TQS; ensaio por padrão,
    `--gravar` cria o edifício NOVO a partir do modelo padrão (`MODELO-PADRÃO-ESTRUCTO`) e lança plantas, pilares,
    vigas, lajes e cargas; vai junto na pasta do «Enviar ao TQS» (D-681). Falta a primeira rodada na V26
  - [x] T.11f (27/11) Ciclo com o mínimo esforço (pedido do Eng. Rodrigo: «o mínimo esforço na transição entre os
    dois programas e na coleta dos dados»): «Enviar ao TQS» grava o `MONTAR-NO-TQS.bat` (ensaio, pergunta, monta e
    processa em lote na V26, `--tudo`); o script grava `tqs_edificio.json` na pasta da ida; «TQS › Trazer do TQS» acha
    a última ida sozinho, confere a montagem, roda o global do Estructo se faltar e abre o «Comparar resultados» já na
    pasta do edifício montado (D-682)
  - [ ] T.11d2 Processar no TQS e fechar o ciclo com «Comparar resultados» no edifício montado; o lote automático
    (`TQS.EXE -CMD:`, grava `GERENCIADOR.DAT` na pasta do edifício) só com a liberação do Eng. Rodrigo
- [ ] T.12 Ponte de RESULTADOS com o TQS (pedido do Eng. Rodrigo em 26/11/2026: «facilitar as análises dos resultados»):
  ler as listagens de resultados do TQS e comparar com o Estructo por elemento, com as tolerâncias v1 e o quadro das
  hipóteses dos dois programas (o TQS é referência de comparação, não gabarito). A ponte Python do escritório
  (`TQSW\EXEC\_ponte_v22`, pacote `TQS` 3.0.23) não lê resultados: eles vêm das listagens em texto
  - [ ] T.12a Vigas: VGESFS (envoltória Mk/Vk em 13 pontos por vão, reações) e RELGER (As, estribos, hipóteses);
    «TQS › Comparar resultados» com valores, envoltórias sobrepostas, hipóteses e CSV (fecha também o V.1c2 na parte
    de leitura)
  - [ ] T.12b Comparar também só as ações verticais (grelha do TQS por caso), para separar o efeito do pórtico e do vento
    - [x] T.12b1 (27/11) Ler o `VIGAS\PRJ-nnnn.TEV`: origem (pórtico/grelha), combinações da envoltória, vento, GAMAZ e
      Nk por vão; hipóteses «Modelo» e «Ações» marcadas iguais/diferentes; aviso na planta quando o TQS inclui vento.
      Conclusão: o TQS não grava em texto os esforços por caso nas vigas (VGESFS = TEV = envoltória do pórtico com vento;
      os resultados da grelha por caso estão só em binário, FOR*M.RSX/GRX).
    - [ ] T.12b2 Rodar no TQS uma CÓPIA do Mod-Padrão com as vigas recebendo os esforços da grelha (só verticais) e
      comparar com ela (o TEV de grelha é reconhecido sozinho); depende do Eng. Rodrigo processar a cópia
  - [x] T.12c (27/11) Pilares: `PILAR\SELEC.LST` (armadura e estribo escolhidos), `PILAR\LISPIL.LST` (bitolas que
    passam, ASnec, λ, esforço que selecionou a armadura, critérios do lance) e `ESPACIAL\CARPIL.LST` (caso 1 do pórtico,
    só verticais, N no topo e no pé por piso); comparação lance a lance de baixo para cima (D-590) com o N das verticais
    do Estructo (pórtico guardado no processamento); escolha Vigas / Pilares na janela «Comparar resultados»; D-655
  - [x] T.12d (27/11) Fundações, blocos sobre estacas: `FUNDAC\BLOCO.LST` (casos Dim/Rmin/TEst, geometria, FEq/Fmx/Fmn,
    armaduras, avisos) e `ESPACIAL\PORLID.TXT` (FZ máx e mín da envoltória que o TQS passa às fundações, pelo
    cabeçalho); geometria (item 1) e Nk máx/mín no bloco × combinações características do Estructo (item 5); estaca
    mais solicitada e armaduras informativas (Blévot × treliça); opção «Fundações» na janela. Sapatas ficam para
    quando houver um edifício do TQS com sapatas
  - [x] T.12e (27/11) Equilíbrio global: soma das reações por caso do pórtico (`ESPACIAL\FORnnnn.Lst`, «SOMA REACOES»
    de cada NC) × reações do pórtico do Estructo; Peso Próprio ↔ PP, Cargas permanentes ↔ Permanente, Cargas acidentais
    ↔ Variável, Todas ↔ a soma; item 4 (0,1 %); vento informativo; opção «Equilíbrio» na janela
- [ ] T.13 Ponte Estructo ↔ TQS completa e sem perda (pedido do Eng. Rodrigo em 05/12/2026: o edifício lançado no
  Estructo processado no TQS e vice-versa, «sem perda de dados e informações»; levantamento em
  `docs/validacao/PONTE-TQS-SEM-PERDA.md`). Tudo que a API do TQS V26 aceita vai e volta; o que um lado não representa
  fica no lado de origem e aparece no balanço da ponte; a volta de um edifício que saiu do Estructo o atualiza
  - [x] PB.1 (05/12/2026) Critérios e cargas na ida: fck de vigas e lajes, de pilares (base e variações por piso,
    D-1114) e de fundações, CAA de projeto e cobrimentos (D-1112); casos de carga do usuário como casos adicionais do
    TQS com o γf do modelo padrão e os ψ do Estructo, cargas no caso de grelha próprio (D-1111); FX, FY, MX e MY da
    carga concentrada (D-1113); carga por área numa região, carga da cobertura e do reservatório. Falta a rodada no
    TQS para confirmar as hipóteses (D-1110 a D-1114)
  - [x] PB.2 Fundações na ida: sapatas e blocos sobre estacas (`FoundationData`), viga alavanca (D-1116, D-1117)
  - [x] PB.3 Leitura do TQS pela API (`volta.json`): materiais, CAA, cobrimentos, vento, desaprumo, casos adicionais
  - [x] PB.2b Correções da rodada PB.2: viga sem número «V<n>» numerada (FXEXTME), bloco fora da malha no formato 1, vigia das caixas de erro do TQS no lote (D-1116, D-1117)
  - [x] PB.2c Correções da rodada PB.2b: pasta da ida com janelas.py e ler_do_tqs.py, casos EST<k> lidos pelo prefixo (D-1116, D-1117, D-1118)
  - [x] PB.2d FXEXTME da Fundação parava com pilar marcado para nascer em fundação sem fundação embaixo: montagem troca para vinculado no solo, com aviso (D-1116)
  - [x] PB.4 (06/12/2026) Volta como atualização do edifício original: ids na ida, fusão de três vias (ida × TQS ×
    original), pilares/vigas/lajes por comando de domínio (um Ctrl+Z), criados e apagados, critérios com o volta.json,
    botão «Atualizar o original» (D-1119). Rodada no TQS feita (EST-PB4-ORIGINAL, D-1119)
  - [x] PB.4b (06/12/2026) Fundações (sapatas, blocos) e viga alavanca na volta como atualização: fusão de três vias
    no sistema local do original, base/excentricidade/alturas/colarinho da sapata, caixa/altura/estacas do bloco, b/h/DFS
    da alavanca, fundações criadas e apagadas no mesmo Ctrl+Z (D-1170). Rodada no TQS feita (EST-PB4B): 7 de 7 mudanças
  - [x] PB.4c (06/12/2026) Correções da rodada PB.4b: embutimento e comprimento das estacas lidos do LDF, espaçamento do
    bloco triangular no SY, caixa do bloco poligonal do TQS não comparada na volta (D-1171)
  - [x] PB.5 (06/12/2026) Seção e DFS por trecho, abertura, furo em viga, carga em trecho, viga e pilar inclinados:
    ida pela API do TQS V26 (geometria por trecho, carga linear sobre o eixo, CreateBeamOpening, CreateSlabOpening,
    columnSloped com uma seção por planta; rampa horizontal com aviso, a API não cria viga inclinada); volta de
    trechos, carga em trecho e aberturas (BURACO do LDF) como atualização (D-1172). Rodada no TQS pendente
  - [ ] PB.5b Volta do furo em viga (lido do modelo pela API, D-1173), carga em trecho cortada no pilar, inserção
    pelo centro em cada seção do pilar inclinado. Código feito; falta a rodada EST-PB5/EST-PB5-INC confirmar.
  - [x] PB.5c (06/12/2026) Volta do pilar inclinado: a importação lê «INCLINADO» do LDF (base no nascimento, topo
    na última planta, D-576); a volta compara base e topo e deixa a inclinação mudada no TQS para a mão
  - [x] PB.6 (06/12/2026) FIC/PF, PAX e escadas nos dois sentidos: FIC gerada pelo TQS não entra e a escada apoia na
    viga real; pilar fictício guardado (`Pilar.ficticio`) e devolvido (isFictitious); níveis auxiliares como pisos
    auxiliares (no TQS vão como rebaixo no nível da planta: o FXEXTME para com PAX gravado pela API); escada como
    metade da carga em cada ponta (a API do TQS V26 não cria lance inclinado), G e Q do trecho num objeto só,
    descontada na volta (D-1174). Rodada EST-PB6E no TQS V26.8.42 CONFERE (volta sem diferença)
  - [x] PB.7 Muros, cortinas e empuxo nos dois sentidos (06/12/2026, D-1175, PR #1025): muro como viga-cortina
    (simulatesCurtain, contato com o solo) com a carga de empuxo do TQS por par de plantas (trapézio equivalente ao
    diagrama do pórtico, caso EMPU = grelha 5), linha afastada meia largura + 15 cm para o lado do aterro (no eixo o
    FXEXTME para), viga de coroamento da cortina, «CORTINA»/«EMCONTSOL»/«EMPUXO» do LDF lidos, volta pareada com o
    muro/cortina. Rodadas EST-PB7A–F: EST-PB7F CONFERE; empuxo de 58,65 tf empurra do aterro para dentro (+x)
  - [x] PB.7b Reações das lajes da cortina de estacas como carga horizontal no TQS; pilar «simula cortina» (06/12/2026,
    D-1176, PR #1034): reações por planta repartidas pelos pilares como corpo rígido, concentradas só FX/FY no caso
    EMPU (FOR0001 caso 5 FY −224,55 tf = soma do LDF); pilar «CORTINA» nos dois sentidos (exposição do pilar não existe
    na API); viga da contenção nos cruzamentos e na divisão das lajes; LDF lê FX/FY/MX/MY das concentradas
  - [x] PB.8 [validação] Ida e volta do edifício-modelo completo e de uma obra real sem diferença fora do balanço
    (06/12/2026, D-1177, D-1178, PR #1038; `docs/validacao/PB8-IDA-E-VOLTA.md`): EST-PB8-MODELO5 e EST-PB8-OBRA-1L
    CONFEREM; regressão com as 3 obras do T.10 (#1055, D-1179): modelo, OBRA-1 e OBRA-2 CONFEREM, OBRA-3 para (V304 × P103
    com a V310 de seção por trecho, na fila PB.8b); gate ACEITO pelo Eng. Rodrigo em 06/12/2026 23h29 UTC («Aceitar,
    OBRA-3 na PB.8b»)
  - [x] PB.8b OBRA-3 (V304 × P103 com trecho na V310; V902 com trechos sobrepostos) e o que o balanço ainda guarda (lasca/vértice repetido na importação, bloco sob pilar poligonal
    girado, TOR/FLE, DFT, COMPAT, treliçada não retangular, carga em pilar que nasce em viga) (07/12/2026, PR #1060,
    D-1250..D-1253, D-1176, D-1117): EST-PB8B-OBRA-3F, MODELO7, OBRA-1Q e OBRA-2E CONFEREM, lote até o fim nas quatro;
    P103 no eixo do P2 só no TQS (D-1253, decidida); B18 a 270° com fictício; TOR/FLE/DFT/COMPAT iguais ao original
  - [x] PB.8c Fundações iguais ao original no LDF (07/12/2026, D-1254; `tools/tqs_ponte/linhas_ldf.py`): ANG do bloco
    pelo LDF, pilar fictício (B × H do pilar, o lido volta como estava), EMCONTSOL (columnExposure do pilar-fundação), SY do
    triângulo, bloco excêntrico inserido no centro das estacas com fictício (B4, B12, B19, B30, B18), título próprio do
    pilar (PB1, BC1…). Rodadas EST-PB8C2: modelo e OBRA-1/2/3 CONFEREM, lote até o fim; linhas de fundação iguais ao
    original (só o nó de amarração do bloco de 4 pilares e a numeração 89xx diferem, sem mudar a posição)
  - [x] PB.8d Treliçadas, número e nó das fundações e ângulo do bloco (07/12/2026, D-1255): as treliçadas lidas do TQS
    voltam com os VNERV, o enchimento do ENCHTRE.DAT da obra e a linha TRELICADA (antes as 53 das 3 obras iam maciças);
    não retangular do Estructo vai com os blocos distribuídos; número do «pilar» da fundação (o lido ou 8000 + pilar;
    o TQS soma 8000 ao objectNumber) e ordem dos RP do bloco de vários pilares (nó no P25); fundação sob pilar em que
    nasce outro pilar vai sem número (com treliçadas, o número fixo parava o FXEXTME da OBRA-3); bloco importado fica no
    ângulo da busca (a planta do detalhe não gira) e vai ao TQS no ANG do original. Rodadas EST-PB8D2 (modelo, OBRA-1,
    OBRA-2) e EST-PB8D4-OBRA-3 CONFEREM, lote até o fim, fundações 0 diferenças no LDF (números iguais)
  - [x] PB.8e Ângulo dos VNERV, anel com corte de fechadura e fck por planta (10/12/2026, D-1256, D-1257): o ângulo de
    cada VNERV lido do TQS volta (`rotationAngle`; OBRA-2 com 283 a 270° como o original); laje com corte de fechadura
    (L203 da OBRA-1) vai ao TQS com o corte num contorno auxiliar só; só o fck do edifício vai (fck por planta derrubava
    o FXEXTME da OBRA-3 e o original não tem). Ficam no Estructo, medido: carga no ponto de pilar que nasce em viga (o
    TQS não a liga ao pilar e a CON derrubou a OBRA-2) e a laje com lasca (L102). Rodadas EST-PB8E4 (modelo, OBRA-1,
    OBRA-2, OBRA-3) CONFEREM, lote até o fim, fundações 0 diferenças no LDF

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
  - [x] G.10a Folha «Perspectivas da estrutura» no Gerar detalhamento: quatro quinas isométricas renderizadas (VTK) no PDF e no DXF, estilos Esquemático (prancha 001) e Realista (sol, sombras, oclusão, textura), janela «Estilo das perspectivas» (27/11/2026, D-595)
  - [ ] G.10b Chamadas automáticas, perspectiva isolada de pavimento, detalhes ampliados em moldura tracejada, QR code e o mesmo estilo na janela 3D
    - [x] G.10b1 Chamadas automáticas nas quatro quinas (fachadas com o nome da rua, reservatório, contenções, escadas), fora da silhueta e sem sobreposição (28/11/2026, D-800)
    - [x] G.10b2 Perspectiva isolada de pavimento com título e escala (28/11/2026, D-801)
    - [x] G.10b3 Detalhes ampliados em moldura tracejada ligados ao ponto da figura geral
    - [x] G.10b4 QR code do modelo 3D e instruções
    - [x] G.10b5 Estilo único tela × prancha: invertido pelo Eng. Rodrigo (28/11/2026), a prancha usa o estilo Trimble da tela (padrão)
    - [x] G.10b6 Reabrir o detalhe 3D da prancha (Detalhe BIM enviado, cópia de salvo ou salvo nos Detalhes típicos) na janela 3D única com o mesmo estado, editar e «Atualizar na prancha» no mesmo lugar (05/12/2026)
- [ ] G.11 (G11A) Relatório de compatibilização exportado das anotações escolhidas e relatórios por disciplina (ANO-03, ANO-04); anotações entram na auditoria final (ANO-02, PLANEJAMENTO 7.5)
- [ ] G.12 (G10) Memorial de cálculo gerado do modelo e editável, com dados, capturas e informações do projeto (MEM-01, PLANEJAMENTO 7.4)
- [ ] G.13 (15.2) Aba BIM com sobreposição e manipulação de plantas e IFC de várias disciplinas (BIM-01)
- [ ] G.14 (G13) Geotecnia (sondagens, muros de arrimo pelo MuroCalc, cortinas de estacas) e Protensão de vigas isoladas (VigaCalc/FNSvigas), depois do inventário E.1 (TIP-02, TIP-03)
- [x] G.15 (G01, feito no H.5) Compactar e restaurar modelo, depois do ADR de persistência (FER-01)
- [x] G.15a (pedido de 09/11/2026, FER-02) Seletor do conteúdo ao compactar: Backup, Envio para conferência e Completo; listagens e desenhos entram nas categorias quando o G08/G11 definir os arquivos
- [x] G.15b (pedido de 09/11/2026, FER-03) Ferramentas vira a etapa 11 da ribbon (Modelo, Editores, Modelos de desenho) e sai da barra superior
- [x] G.16 (G11A, pedido de 16/11/2026, PLANEJAMENTO 13.4) Título automático da planta de fôrmas no canto superior
  esquerdo (pavimento, nível e escala), regenerado quando o pavimento muda; hoje o título fica embaixo (P.7n3). Posição,
  texto e camada nos critérios; estilo pelas plantas do escritório quando o modelo chegar
- [ ] G.17 (G11A, pedido de 16/11/2026, PLANEJAMENTO 13.4) Cotagem automática das plantas de fôrmas e de locação: cadeia
  entre os eixos dos pilares e cadeia acumulada dos eixos a partir da origem, nas duas direções, associativa ao modelo e
  sem sobreposição com elementos, textos e outras cotas; distâncias, lados, arredondamento e o que cotar nos critérios;
  teste com planta sintética (soma das parciais igual à acumulada) e captura
  - Reforçado pelo Eng. Rodrigo em 05/12/2026 (PLANEJAMENTO 13.4, [v0.21]): a cotagem automática das plantas de fôrmas
    entra nas automatizações do Estructo. Quebra, na ordem:
  - [x] G.17a Cadeias de eixos: parcial entre eixos de pilares e acumulada a partir do eixo de origem, nas duas
    direções, por cima das cotas paramétricas do J.12 (presas aos vértices, acompanham mudança de seção e movimento).
    Aceite: planta sintética com 4 × 3 pilares, soma das parciais igual à acumulada nos dois sentidos, cotas sem
    sobreposição com elementos e textos, mover um pilar atualiza as duas cadeias
  - [x] G.17b Cotas dos elementos: faces dos pilares aos eixos, larguras de vigas, furos e aberturas de laje e
    dimensões totais do contorno; o que cotar, distâncias das linhas e lados nos critérios (categoria Desenho de
    fôrmas). Aceite: teste com oráculo à mão das distâncias numa planta sintética com pilar excêntrico ao eixo e furo
  - [x] G.17c Comando «Cotar automaticamente» (pavimento atual ou todos) com regeneração que preserva o que o usuário
    fez: cota movida ou editada à mão fica travada e não é refeita; cota automática apagada fica lembrada e não volta;
    um passo de desfazer por comando, nome estável para o MCP. Aceite: teste de regeneração (mover, apagar, regenerar,
    desfazer) e captura de uma planta do edifício-modelo cotada, lado a lado com uma planta de fôrmas do escritório
  - Feito em 05/12/2026 (D-1123, hipótese): faces dos pilares vistos da linha de cota, com o eixo de locação entre as
    faces do pilar excêntrico (face ao eixo); eixos (de locação ou alinhamentos), acumulada, total e vazios (aberturas e
    furos de laje). Critérios na categoria Formas (= «Desenho de fôrmas»)
  - [x] G.17d Vigas internas (pedido do Eng. Rodrigo, 05/12/2026 17h41): cadeia de través com vão livre e largura
    em cada trecho interno (D-1124)
  - [ ] G.17e Captura lado a lado com uma planta de fôrmas do escritório (a pasta compartilhada não tem planta de
    fôrmas com malha de pilares; aguarda uma do Eng. Rodrigo)
- [x] G.18 (G11A, pedido do Eng. Rodrigo de 05/12/2026, PLANEJAMENTO 13.4 [v0.21]) Títulos de fôrma automáticos em
  todos os pavimentos: o usuário insere um título numa planta de fôrmas e o Estructo cria o mesmo título, na mesma
  posição em planta (mesmas coordenadas X, Y do modelo), em todas as outras plantas de fôrmas; cada um pode ser apagado
  individualmente. Mesmo mecanismo do G.16 (o título automático do canto superior esquerdo vira o primeiro grupo,
  criado por padrão). Quebra, na ordem:
  - [x] G.18a Domínio: `GrupoTitulosPlanta` (texto, estilo, camada TITULOS, posição X, Y, instâncias por pavimento com
    o estado vinculada, desvinculada ou apagada); texto com campos ({pavimento}, {nivel}, {escala}) resolvidos em cada
    planta, texto fixo igual em todas; uma instância por planta (pavimento tipo com várias ocorrências tem uma só);
    comandos de domínio criar, mover, editar texto, apagar neste pavimento, apagar em todos, desvincular, com nome
    estável e um passo de desfazer cada; arquivo de projeto. Aceite: teste com 4 pavimentos (inserir no 1º gera 4
    instâncias na mesma posição; apagar no 2º deixa 3 e regenerar não recria; mover uma vinculada move as vinculadas;
    a desvinculada fica onde está; desfazer volta cada passo; gravar e ler o arquivo preserva tudo)
  - [x] G.18b Planta: inserir pelo comando Título (ou Texto com a opção «Em todos os pavimentos»), Delete apaga só a
    instância da planta aberta, botão direito com «Apagar em todos os pavimentos» e «Desvincular deste pavimento»,
    grips de posição; pavimento criado depois recebe as instâncias dos grupos vinculados. Aceite: capturas de duas
    plantas com o título na mesma posição e de uma planta com a instância apagada
  - [x] G.18c Pranchas de fôrmas (DXF e PDF) levam os títulos de cada planta, na camada TITULOS; a folha marcada
    «atualizar» quando o grupo muda. Aceite: teste da cena da folha (título presente, ausente onde foi apagado)
  - Hipóteses a confirmar na implementação (registrar como D-xxx na faixa da frente que pegar o item): mover ou editar
    uma instância vinculada propaga a todas as vinculadas (é o que mantém a «mesma posição»); apagar nunca propaga sem
    o comando «Apagar em todos os pavimentos»
- [x] G.19 (pedido do Eng. Rodrigo de 06/12/2026) Estilo padrão de cotas, reutilizado em todo o Estructo: um para a
  planta de fôrmas (`estilos_cota.FORMA`, os valores de fábrica do estilo de cota do projeto) e um para os detalhes de
  armadura e demais detalhes (`estilos_cota.DETALHE`, a cota da seção do pilar: linha contínua, texto verde, tique a
  45°). Ponto único em `estructo/desenho/estilos_cota.py`; pilar, viga, protensão e as cotas-objeto dos documentos
  (tela, DXF e PDF) migrados; D-1200. Aceite: ok visual das capturas antes/depois. Fila: apps portados (FundaCalc,
  CalcPunc, VigaCalc), croquis das janelas de entrada, chave nos critérios.

## Fase VI — Validação independente do TQS (PLANEJAMENTO 19.5, gate G-VI proposto, pedido de 26/11/2026)

Plano em `docs/validacao/PLANO-VALIDACAO-INDEPENDENTE.md`. Nenhum item abaixo começa antes do VI.0.

- [x] VI.0 [validação] Aprovação do plano de validação independente: princípios (duas naturezas de oráculo, regra
  do TQS vira critério, oráculo antes do código), classes de fonte A/B/C/P (notas do Bastos como C), camadas C1 a
  C10, gate G-VI com níveis N0 a N4, dependências de teste (Hypothesis, mutmut, PICT/allpairspy, Lean 4 + Mathlib),
  livros e programas disponíveis no escritório, três edifícios executados para o C10, piloto Lean
- [x] VI.1 Infraestrutura: gerador pairwise determinístico com restrições, Hypothesis com semente fixa, rodada longa
  no Predator fora do CI do PR, relatório de cobertura normativa (itens citados × fichas × fronteiras). Feito em
  27/11/2026: `tools/validacao/` (pairwise.py, cobertura_normativa.py, rodada_longa.cmd), workflow `validacao-longa`,
  perfis do Hypothesis em `tests/conftest.py`, propriedades-piloto dos empuxos, levantamento de fontes (D-659)
- [x] VI.2 Pilares: fichas C1 e fronteiras (e1,mín, λ1, α_b, ρ), exemplos A de flexo-compressão normal e oblíqua
  (Araújo v. 3, Carvalho e Pinheiro v. 2, IBRACON), propriedades da envoltória. Feito em 27/11/2026: 13 fichas em
  `matriz-normativa/NBR-6118.md`, 19 testes de fronteira, 40 casos dos dois livros com cálculo independente, 7
  propriedades; D-660. IBRACON pendente (VI.2b)
- [x] VI.2b Pilares, 2ª parte: esbelto com fluência e κ aproximado (Carvalho e Pinheiro ex. 5.4 e 5.5); pilares
  intermediário, de extremidade e de canto (Araújo cap. 7, ex. 1 a 3 e Tabela 7.4.1; Carvalho e Pinheiro 5.11 e 5.12).
  Feito em 27/11/2026: 15 testes em `tests/test_vi2b_pilares_extremidade_canto.py`, cálculo independente de N-M-1/r e
  de oblíqua em qualquer retângulo, cadeia completa pela norma atual, 3 fichas novas (15.8.3.3.3, 15.8.3.3.4, 15.8.4);
  D-661. O Anexo 1 do Carvalho e Pinheiro é punção (fica para a frente de lajes)
- [x] VI.2c Pilares, 3ª parte: Carvalho e Pinheiro 5.10; seções L/U/vazadas (Araújo, Tabelas 5.4.2 a 5.4.4);
  fronteiras da 15.8.4 (Nsg → Ne) e do N-M-1/r. Feito em 27/11/2026: 31 testes em
  `tests/test_vi2c_pilares_secoes_compostas.py`, cálculo independente por células em união de retângulos (I, caixão,
  L, U), propriedades da L e da U à mão, relações metamórficas (simetria da L, vazado = cheio − miolo); recusa da
  fluência com Nsg colado em Ne (antes `OverflowError`); D-662
- [ ] VI.2d Pilares, 4ª parte: IBRACON, *Comentários e exemplos* (falta o livro), com fonte A para L e U; CT-D6 (TQS)
- [x] VI.3a Vigas com fonte A: IBRACON v. 1 (B07 flexão, B08 cortante, B09 torção) contra o motor de vigas, ao lado do
  Bastos. Feito em 27/11/2026: 18 testes em `tests/test_vi3_vigas_ibracon.py`; fichas 17.2.2, 17.4.2 e 17.5.1;
  D-664 (arredondamentos e erros do livro; TRd2 sem sen 2θ)
- [x] VI.3b Sapatas com fonte A: IBRACON v. 2, B14 (14.3.2.4 e 14.3.2.5) contra o motor de sapata. Feito em
  27/11/2026: 11 testes em `tests/test_vi3b_sapatas_ibracon.py` (contato, momento em S1, armadura, contorno C);
  fichas 19.5.2 e 22.6; D-665 (o livro não desconta a reação sob o pilar; arredondamentos; ábaco sem equilíbrio)
- [x] VI.3c Lajes com fonte A: IBRACON v. 1, B07 ex. 9 (vigota), 10 (balanço com γn) e 12 (Tabelas 7.13 e 7.14).
  Feito em 27/11/2026: 16 testes em `tests/test_vi3c_lajes_ibracon.py`; fichas 13.2.4.1, 14.6.2.2 e 19.3.3.2; D-667
  (mínima do negativo de continuidade pela maior espessura, decidida e aplicada; γn fica para a L.7c)
- [ ] VI.4 Propriedades gerais da análise: equilíbrio, simetria da rigidez, invariância, superposição, determinismo,
  convergência de malha
- [ ] VI.5 Pairwise por elemento (pilares, vigas, lajes, blocos, sapatas, muros) com relações metamórficas; mesmo
  conjunto rodado no TQS
- [ ] VI.6 Testes de mutação nos módulos de dimensionamento (meta ≥ 80 % dos mutantes mortos)
- [ ] VI.7 Piloto Lean 4: 5 a 10 lemas (parábola-retângulo e retangular simplificado, Coulomb → Rankine,
  As,mín ≤ As,máx, monotonicidade de MRd com As), pasta `formal/`, CI separado
- [ ] VI.8 Outros programas: FTOOL e OpenSees na análise, CAST nos blocos em grade, modelo sólido dos casos VF
- [ ] VI.9 Edifícios reais executados (C10, ampliação do CT-17b) e aceite do G-VI
- [ ] VI.10 Obras reais já calculadas no TQS × Estructo (pedido do Eng. Rodrigo de 30/11/2026): importar a obra pela
  Fase T, processar no Estructo e gerar pela ponte TQS um comparativo automático por obra (γz e estabilidade global,
  reações de apoio, esforços de pilares e vigas, aço por elemento), com faixas de tolerância e as divergências
  classificadas como na C10. Obra com detalhamento editado à mão (ex.: Guilherme-Anna) vale só para cálculo, não para
  detalhe. As 2 ou 3 obras iniciais são indicadas pelo Eng. Rodrigo; saídas do TQS e dados das obras só no repositório
  privado. Complementa a VI.9 (que compara com o projeto executado) usando a rodada do TQS como referência.
  Objetivo: reduzir a diferença entre os resultados a cada obra. Cada divergência acima da faixa vira fatia de correção
  na frente dona (critério como o TQS, com dúvida registrada) até cair dentro da tolerância ou ficar explicada e
  aceita; o comparativo guarda a evolução por obra (diferença antes × depois de cada correção)
  - [x] VI.10a Comparativo consolidado por obra (05/12/2026): `estructo/tqs/obra_real.py` junta equilíbrio (T.12e),
    vigas de todas as plantas (T.12a), pilares (T.12c), blocos (T.12d) e aço por elemento (T.5N2c, item 17) num
    relatório por obra com resumo por grupo, divergências classificadas (suspeita pelo grupo, a confirmar) e evolução
    entre rodadas; `tools/validar_obra.py` roda importação → global → comparativo sem tela. Obras sem vento (as três
    primeiras, edificações baixas): γz e vento «não se aplica», ficam para uma obra alta indicada pelo Eng. Rodrigo
  - [x] VI.10b Primeira rodada das três obras e fila de correções por divergência (frente dona de cada uma)
    (06/12/2026): as três obras rodam inteiras (D-1220..D-1225 no pórtico, na grelha e na transferência); cargas
    totais a ≤ 1,2 % do TQS nas OBRA-2/3; a OBRA-1 carrega as treliçadas importadas sem blocos (fila da T.10).
    Comparador: reação no apoio extremo e com a barra do pórtico começando dentro do pilar
  - [x] VI.10b5 Processamento determinístico (achado C9, 06/12/2026): resultado igual bit a bit com qualquer
    PYTHONHASHSEED e independente dos UUIDs (desempates pela geometria e pelo nome, D-1226); importação do TQS com ids
    reproduzíveis no `validar_obra.py`
  - [x] VI.10b6 7ª rodada das três obras, duas vezes com a main e4ade5d (06/12/2026): rodadas A e B iguais bit a bit
    (C9 fechado); OBRA-1 PP +51 % → +1,35 %; OBRA-2 sem o γz 5,1 e sem pilares recusados; vigas de 14 cm da OBRA-3
    processam com o cobrimento de 2,0 cm; relatório com o hash do commit (C11)
  - [x] VI.10b7 Reações ≈ 0 que restavam (C1b: OBRA-2 34 no térreo e no ático, OBRA-3 16 no térreo, OBRA-1 V108/V14),
    06/12/2026: leitura da reação pela soma dos saltos do cortante dentro do apoio (D-1227), no comparador com o TQS e
    na tela «Diagramas da viga»; o pórtico e a importação estavam certos
  - [x] VI.10b8 Vigas estreitas recusadas por torção A/u > bw − 2·c1 que o TQS processa (C10: OBRA-3 16, OBRA-1 3,
    OBRA-2 18), 07/12/2026: he = A/u ≤ bw − 2·c1 lido como limite de he, como o TQS V26 (D-1228), e TSd < 5 % de TRd2
    desprezado como o VC8_LIMDMT do CAD/Vigas (critério `vigas_torcao_limite_trd2`, D-1229)
  - [x] VI.10b9 Torção das vigas maior que a do TQS (C12): a) nervuras de travamento da treliçada pelo desenho dos
    blocos (D-1280); b) leitura do TSd em 13 pontos por vão entre as faces, como o TQS (D-1281, decisão 09/12)
  - [x] VI.10b9c Torção da V902 (OBRA-3) 11,2 × 1,1 kN·m do TQS: mesmo diagrama serrilhado nos dois programas (vigotas
    desencontradas); |T| pela média numa faixa de 2h antes da leitura (D-1282, decisão do Eng. Rodrigo 10/12)
  - [ ] VI.10b2 R mín das vigas: envoltória ELU1 do TQS × mínimo do Estructo com permanente favorável (achado C2)
  - [ ] VI.10b3 Casos isolados grandes de vigas (achado C8) e Mk+ do Estructo 10–14 % acima (C3, engastamento
    viga-pilar, ligar ao A2 do CT-D4)
  - [ ] VI.10b4 Normal dos pilares por lance depois das reações corrigidas (C5)
  - [ ] VI.10c Comparação de sapatas com o TQS (SAPATAS.REP) e γz numa obra alta com vento
  - [ ] VI.10d OBRA-4, obra alta (22 pisos, 61 m) com lajes protendidas PavPlus (pedido do Eng. Rodrigo de 06/12/2026):
    importar, processar e comparar com o TQS a obra inteira e as lajes protendidas (perfis, perdas, hiperestático,
    RPU/RTE, cabos); o detalhamento editado à mão não é oráculo de aço (pode vir uma versão «crua»). Dúvidas D-1260..D-1269.
    - [x] VI.10d1 Cotas dos pisos com título «TIPO 1»: a regex da «Definição de Pisos» tomava o «1» do título por cota
      (OBRA-4 ia com cotas 1, 2, 3, 4 m e 13 repetições de 3,95 m); Seção passa a ser inteiro isolado. Pórtico: nó do pilar ao lado
      da ponta da viga deixou de ser «offset cruzado» (só > 120°, D-1260).
    - [x] VI.10d2a Leitor dos binários das RPUs do TQS (`RPU-<nnnn>.DAT` + índice `FOR<nnnn>.RPP` + `RPU2..5`):
      registro vivo pelo índice, geometria, cabos, força e 43 vetores por ponto; conferido com as listagens de perdas
      das 8 plantas da OBRA-4 (D-1261 para os campos em hipótese).
    - [x] VI.10d2b Importar as RPUs para o editor de lajes protendidas na importação pela pasta do TQS (eixo, largura,
      direção, cabos, cordoalhas, ancoragem e perfil; RTE e cabos em planta ficam para o editor, D-1261)
    - [x] VI.10d2c Importar as RTE (contorno e divisão de esforços por RPU) do índice `.RPP` (D-1261)
    - [x] VI.10d3a Transferência das lajes ao pórtico por planta: a grelha que não resolve (ou cuja transferência
      deixa erro) fica de fora sozinha, com o aviso S3-GRELHA-FORA na planta e em pilares, sapatas e estabilidade; antes
      uma grelha recusada tirava as lajes de TODAS (OBRA-4: ΣFZ 39 % do TQS). Cálculo isolado do muro continua estrito
      (D-1262).
    - [x] VI.10d3b Grelhas recusadas da OBRA-4, G1 e G2: ponta de viga dentro de um pilar não apoia no pilar
      justaposto (D-1263); «ARE/ARD ENG f» no eixo da viga do LDF (D-1264). ΣFZ 96 % do TQS.
    - [x] VI.10d3c ROOFTOP/RESERVA: lance girado 90° troca b e h (P20, D-1265); seção que muda com um canto fixo
      importa com inserção no canto (P12 × V609, D-1266). O «resíduo alto» do 06-TIPO vinha do P12 fora do lugar
      (resíduo máximo 2e-8 depois da correção): critério do solver mantido. Nenhuma grelha fora; ΣFZ 96,1 % do TQS.
    - [x] VI.10d7 Desempenho dos pilares-parede: a faixa da 15.9.3 que recusou um arranjo é testada antes das seções
      nos arranjos seguintes do lance (mesma armadura; motivo da faixa nos descartados, D-1267); teto de entradas da
      memória dividida das seções (~250 MB por processo).
    - [x] VI.10d4 Perdas imediatas das RPUs × TQS conferidas à mão: o lado −1 da listagem é a ativa no FIM do perfil
      (importação corrigida, D-1268); com o lado certo o motor bate com o TQS (mediana 0,7–1,8 %); motor sem mudança

## Fase R — Apresentação dos resultados (pedido do Eng. Rodrigo de 28/11/2026; referências em privado/REF-RESUMO)

- [x] R.1 Janela única de Relatórios: validação por grupo com aceite do engenheiro (cartão de 28/11), página de
  pilares (grupo → pilar → lance → combinações) com σd, ν, λ, ρ e aproveitamento com barras, croqui do arranjo e
  método de 2ª ordem por lance; item «Relatório» nas pastas dos grupos; botão Análise › Relatórios
- [x] R.2 Relatório de vigas (grupo → viga → vão), ρs, ρsw, H/L, flecha L/Δ, VSd/VRd2 por faixa
- [x] R.3 Relatórios de blocos (modelo do TQS: FEqk, Fmáx, Fmín, As x/y, taxa) e de sapatas
- [ ] R.4 Relatórios de lajes, muros e cortinas
- [x] R.1b Emissão avisa grupo não conferido
- [x] R.5 Resumo estrutural do edifício (modelo RESEST), com consumo, custo estimado e comparação entre edifícios
- [x] R.6 Resumo de materiais por pavimento (modelo RESDES: aço por bitola, concreto, fôrma, cordoalhas, índices); página
  «Resumo de materiais» na janela de Relatórios com concreto por classe, aço por bitola e pavimento, cordoalhas por tipo e
  diâmetro (peso + 4 %) e custo estimado com o critério «custo_cordoalha» (29/11/2026)
- [x] R.7 Relatórios em PDF: relatório completo do edifício (capa com a conferência dos grupos, sumário com as folhas,
  validação por grupo, resumos estrutural e de materiais, um capítulo por grupo com a página de cada elemento conforme
  o nível Básico/Intermediário/Completo, anexo das ocorrências), A4 paginado sem cortar linha de tabela, títulos de
  4 mm; a exportação da página aberta usa a mesma diagramação (29/11/2026)

## Fase PS — Piscinas de concreto armado (pedido do Eng. Rodrigo de 28/11/2026)

Lançada no modelador como paredes e lajes, com desnível, escadas e enchimentos (volumes sem função estrutural, como
alvenarias, para bancos); paredes dimensionadas ao empuxo do solo com a piscina vazia e com ela cheia; tensões na base
sobre o solo (laje sobre apoio elástico). Dúvidas D-810 a D-819.

- [x] PS.1 Motor de análise da piscina em cascas (ADR-0012) sobre apoio elástico: casos PP, água interna, solo em
  repouso (seco e com NA), lençol e subpressão, sobrecarga; combinações vazia/cheia; tensões no solo; flutuação
  (D-810 a D-816)
- [x] PS.2 Dimensionamento das paredes e lajes: flexo-tração com Wood e Armer, cortante (VRd1), fissuração ELS-W da
  estanqueidade e armadura de deformação imposta (D-817, D-818)
- [x] PS.3a Domínio: elemento Parede (concreto), Piscina como conjunto de paredes e lajes (desnível pelo rebaixo),
  escadas e enchimentos com peso (volumetria com γ, D-819); tradutor do modelo para o motor
- [x] PS.3b Modelador: comando de lançar parede, «Criar piscina» pela seleção, planta, 3D, painel de propriedades e
  pasta Piscinas da árvore
- [x] PS.4a Calcular piscina: janela com o veredito (σ no solo × σadm, tração, flutuação, flexão, wk, cortante), mapa
  das tensões no solo na base por combinação característica e tabela das armaduras por face
- [x] PS.4b Esforços por superfície (mapas de m e n das paredes e do fundo) e memória de cálculo da piscina
- [ ] PS.5 Detalhamento: cortes das paredes e do fundo, plantas de armação, tabela de ferros e emissão
  - [x] PS.5a Armação: posições N do fundo e das paredes (forma, pernas, quantidades; D-830), teste à mão
  - [x] PS.5b Documento de desenho: cortes A-A e B-B, croquis, tabela de ferros, resumo, notas (DXF)
  - [x] PS.5c Piscina no «Detalhar elementos» e no processamento global (pasta Contenções), captura
  - [x] PS.5d Fundo detalhado como laje (pedido de 28/11 15h48): plantas positiva e negativa no padrão da planta de lajes
  - [x] PS.5e Emissão: detalhes nas folhas (Armação de fundações e de lajes) e relação do aço igual à armação; croquis das paredes fora da seção como no muro
  - [x] PS.5f Memorial: memória da piscina (verificações globais, flexão, fissuras e cortante por face, armadura adotada) no memorial
  - [x] PS.5g Borda infinita: parede marcada separa tanque e calha, nível d'água por bacia (D-832), teste à mão
  - [x] PS.5h Prainha: plantas por laje do fundo, corte com o degrau, emenda das horizontais no degrau (D-833)
  - [x] PS.5i Planta de fôrmas da piscina, cotada e com níveis, em 1:25; cortes do detalhe nas posições escolhidas em planta (28/11/2026)
  - [x] PS.6a Piscina elevada: cascas sobre as vigas e pilares, reações nos apoios (D-834)
  - [x] PS.6b Piscina elevada: reações como cargas no edifício, fundo fora da grelha, opção «Elevada» na tela
  - [x] PS.6c Piscina elevada: vigas de apoio no corte do detalhe

## Fase IU — Interface e usabilidade (pedido de 28/11/2026; levantamento em `/mnt/project-files/estructo/usabilidade-28-11/`)

- [x] IU.1 Ribbon abre nos comandos da etapa: edifício, pavimento, material e seção selecionados mostram a aba
  «Modificar | <tipo>» à direita sem tirá-la da frente; elementos e comandos de colocar continuam trazendo a aba
- [x] IU.2 Textos de bastidor fora da tela (Fase, G, gate, item, ADR, D-xxx); teste que barra texto
  novo com essas referências
- [x] IU.3 Tamanho do texto da interface (Pequeno / Médio / Grande) nas Configurações, sem reiniciar; combos e campos
  da barra superior sem cortes
- [x] IU.4 Central de critérios legível: coluna Valor sempre visível, árvore sem cortes, sobrescritas recolhidas
- [x] IU.5 Ajuda F1 com a explicação própria de cada comando e a situação real; teste contra explicação genérica
- [x] IU.6 Defeitos de janelas e tema: título do corte nos Dados do edifício, ícones próprios das etapas, contraste do
  tema escuro, Materiais vazio com orientação, tela inicial
- [x] IU.7 Pavimento de trabalho num lugar só (proposta, depende do ok do Eng. Rodrigo)
- [x] IU.8 Avisos e pendências das janelas de entrada sem o código da dúvida («(D-450)»): o código fica na mensagem do
  domínio e na memória; a tela mostra o texto (`estructo_ui/textos_tela.sem_codigos`)
- [x] IU.9 Trocar o tema com o programa aberto recolore tudo, sem reabrir (`estructo_ui.tema.qt.pintar`)
- [x] IU.10 Edifício-modelo abre com os materiais cadastrados (biblioteca padrão no domínio,
  `estructo/modelo/biblioteca_materiais.py`)
- [x] IU.10b Prévia da planta do pavimento na janela principal como a planta do modelador (zoom e arrasto), não
  imagem estática (pedido de 29/11/2026)

### IU.F Interface fluida (pedido do Eng. Rodrigo, 04/12/2026: «a interface do Estructo deve ser extremamente fluida»; tudo que demora mostra andamento)

Regra: otimização só com resultado igual à main (teste contra a conta original); o que muda o desenho vai com captura
antes/depois para o ok visual.

- [x] IU.F1 Folha de fôrmas: zoom e arraste fluidos. A linha de nível pontilhada do corte esquemático virava ~29 mil
  traços (293 mil itens na folha, 2 s por passo de zoom, 23 s para abrir): escala do tipo de linha levada a mm e os
  traços de uma linha num caminho só do Qt; triangulação das lajes com furos sem testar os pares mais longos (abrir o
  projeto)
- [x] IU.F2 Janela de andamento com barra de progresso em tudo que demora (Gerar detalhamento, abrir e salvar projeto,
  Perspectivas, emissão), com teste que barra comando lento sem andamento
- [x] IU.F3 Varredura das operações de edição (planta, editores de armadura, 3D) com o arquivo do Rodrigo: medir e
  tirar da linha da interface o que passar de 100 ms
- [x] IU.F4 Corte esquemático da folha a 60 % do tamanho atual, textos legíveis (pedido de 04/12/2026)
- [x] IU.F5–IU.F9 caixa de seleção na folha, Dados do edifício, hash das revisões, visualizador de esforços, F5 e
  Salvar, resultados gravados em segundo plano (#899–#917, ver HANDOFF «Interface fluida»)
- [x] IU.F10 Visualizador de esforços reaproveita o pórtico: o do último global ou da última abertura, pela chave do
  conteúdo do modelo; sem ele, grelhas da transferência nos processos de trabalho (PG.16) e sem enrijecido/VTN;
  valores bit a bit iguais (pedido de 05/12/2026: monitoramento contínuo com a vigia)
- [x] IU.F11 Partida: scipy e VTK carregados numa linha à parte enquanto a janela se monta (o 1.º «Abrir» parava
  7 s no notebook; partida 3,3 → 1,5 s com o disco quente)
- [x] IU.F13 Estabilidade global parte do pórtico carregado e transferido que o global ou o visualizador guardaram
  (sem refazer as grelhas): 38,6 → 12,5 s no edifício-modelo, relatório bit a bit igual
- [x] IU.F14 Hash do snapshot por pedaços (tuplas de elementos guardadas) e matriz local das cascas guardada pelo
  conteúdo: estabilidade global sem pórtico guardado 41,1 → 33,5 s, mesmo relatório bit a bit

### CD Chamada de detalhe ampliado (pedido do Eng. Rodrigo, 04/12/2026: retângulo na região do desenho da folha → detalhe ampliado vivo; o mesmo desenho nunca entra duas vezes)

- [x] CD.1 Chamada de detalhe na folha: dois cliques (botão «Chamada de detalhe» ou menu da vista) marcam a região da
  planta de fôrmas ou do detalhe de armadura; o ampliado (2× por critério `ampliacao_chamada`, escala usual) entra na
  mesma folha no lugar livre mais perto, vinculado ao original (recorte vivo por XCLIP, textos com a altura impressa
  do original, D-1100); marca na planta no padrão do escritório (retângulo, linha de chamada com seta, hexágono com a
  letra e o número da folha do detalhe) e título «DET. A - [DESCRIÇÃO]» com círculo letra/folha e «1:N»; descrição
  pedida ao criar e editável pelo menu; editor do ampliado mostra o original ao fundo com snap
- [x] CD.2 Tag inteligente no editor do ampliado: clicar num pilar, viga, laje ou ferro e inserir a descrição dele
  (como a tag do Detalhe BIM da vista 3D). Botão «Tag inteligente» (aba Desenhar, Anotações) em todo editor de
  desenho; reconhece o ferro do desenho, o ferro do original no ampliado, pilar/viga/laje da planta do pavimento e o
  elemento do detalhe pelo traço (`estructo/desenho/tag_inteligente.py`, D-1101)
- [x] CD.2b Tag inteligente comum a todos os editores (pedido de 05/12/2026 03h08 UTC): no modelador (aba Desenho ›
  Chamadas, pilar/viga/laje do pavimento) e na vista 3D (a tag do sólido sugere a descrição do elemento); viga e laje
  com a dimensão na 2ª linha (03h09)
- [x] CD.3 Linha de interrupção também no editor do ampliado (hoje o editor mostra o limite reto): o editor troca o
  retângulo do limite pela mesma linha da folha (`chamada_detalhe.contorno_de_interrupcao`), cinza médio, sem seleção;
  some com o nível do limite; sem o original no projeto volta o retângulo (05/12/2026)
- [x] CD.4 Tag viva: a descrição acompanha o elemento ou o ferro quando o modelo muda (hoje é texto fixo, editável):
  vínculo na anotação (`DesenhoPlanta.vinculo`), o histórico troca o texto na mesma diferença (desfazer junto), a
  quebra do engenheiro fica, editar as palavras solta; vale no editor, no ampliado, na «Tag do ferro» e no modelador
  (05/12/2026)
- [x] CD.5 Título do elemento levado pelo grip respeita a escala: o deslocamento fica gravado em 1:50 e vale N/50 na
  vista 1:N (`planta.figura_na_escala`), como o da dimensão; título e dimensão juntos em qualquer escala (D-1102)
  (05/12/2026)
- [x] CD.6 Tag viva também na vista 3D (Detalhe BIM): a tag com a descrição sugerida guarda o vínculo
  (`Chamada3D.vinculo`); a janela 3D troca o texto quando o modelo muda; o detalhe salvo (e a cópia na folha) troca na
  mesma diferença do comando, nos textos vetoriais e no estado que reabre; numa linha; texto livre fica fixo
  (05/12/2026)

## PG. Processamento global mais rápido (pedido do Eng. Rodrigo, 28/11/2026: «o mesmo edifício no TQS não passa de 5 min», sem travar o uso do PC)

Regra: só entra o que der resultado igual bit a bit à main (Guilherme-Anna e edifício-modelo, floats em hexadecimal).

- [x] PG.1 J da torção do polígono guardado por polígono (`geometria.secoes.j_integracao_numerica`): a mola do P1 e as
  mesas do pórtico refaziam a malha de elementos finitos a cada geração do pórtico e de cada grelha
- [x] PG.2 Leitura dos esforços da viga sem somar a grelha inteira (`combinacoes.conferir`): `esforco_do_solver`, os
  momentos das lajes e o visualizador da grelha chamavam `combinar` só pelas recusas e pelos avisos
- [x] PG.3 Tensão e tangente do concreto numa passada só pelos lados da seção (`integracao.esforcos`): o método
  geral dos pilares (circulares e poligonais) integrava a mesma geometria duas vezes; 30 % mais rápido por chamada
- [x] PG.4 Sapatas isoladas em paralelo no processamento global (`sapatas.processamento.processar(processos=)`), a
  mesma chamada do serial em cada processo
- [x] PG.5 Pilares: os lances de seção não retangular entram primeiro na fila dos processos (só a ordem de envio muda)
- [x] PG.6 Processos de trabalho na prioridade ociosa (D-980, cartão do Eng. Rodrigo em 28/11/2026): só usam o
  processador que os outros programas deixam livre
- [x] PG.7 Pórtico das mesas das grelhas gerado uma vez por processamento global (`grelha.mesas_guardadas`)
- [x] PG.8 Grelhas e vigas de cada planta em paralelo com 3 processos ou mais; a armação das vigas volta do processo
  de trabalho com as marcas (N1, N2, ...) ligadas às peças recriadas
- [x] PG.10 Método geral: menos operações por integração (sem cópia por máscara, barras do cache da seção, cada soma
  da tangente uma vez); `integracao.esforcos` 44 % mais rápido que antes do PG.3 na seção circular
- [x] PG.12 Opção «Não calcular (estudo rápido)» das flechas pela grelha não linear no global (critério
  `grelha_nl_flechas`, padrão «Calcular»; pedido do Eng. Rodrigo, 29/11/2026): cada viga fica com o aviso
- [x] PG.13 Uniformização da armadura entre lances nos processos de trabalho (mesmo resultado) e a opção de não
  uniformizar (critério `pilares_uniformizar_lances`, padrão ligado)
- [x] PG.14 Opção do pilar circular pela curvatura aproximada (15.8.3.3.2, λ ≤ 90; critério
  `pilares_circular_segunda_ordem`, padrão «Método geral»; D-981)
- [x] PG.15 γz sem refazer o mapa dos offsets a cada barra (pontas e deslocamentos uma vez por barra): no edifício de
  teste do TQS, a 2ª ordem global das 136 combinações de 74 para 14 s, mesmo resultado
- [x] PG.16 Cada grelha gerada, carregada e resolvida uma vez no global (a transferência ao pórtico e as vigas usam a
  mesma); com processos, as grelhas da transferência nos processos de trabalho antes do pórtico; hash do snapshot numa
  passada só
- [x] PG.17 Detalhamento das lajes: momentos de cada barra com as cargas locais montadas uma vez e o ponto da estação
  pelo índice; nome da laje posto na posição livre mais perto em ordem de distância (edifício de teste: 43 para 8 s,
  mesmo resultado)
- [x] PG.18 Busca do arranjo do pilar retangular: o arranjo que falha para na primeira seção que não passa, sem
  calcular os aproveitamentos seguintes do mesmo N (10 lances do edifício de teste sem vento: 129 para 62 s, mesmo
  resultado)
- [x] PG.19 Opção da envoltória mínima do pilar retangular pelos 8 vértices do octógono circunscrito à elipse
  (critério `pilares_envoltoria_minima_pontos`; D-982): 10 lances de 55 para 31 s. PADRÃO desde 29/11/2026 (decisão
  do Eng. Rodrigo); a elipse com 24 pontos fica como opção
- [x] PG.20 Voltas da torção do pilar: a busca do arranjo começa pelo da volta anterior (decisão do Eng. Rodrigo,
  29/11/2026); ESBELTO-15 com 2 processos: pilares 2230 → 1412 s, armadura igual em todos os lances
- [x] PG.21 Uniformização de cada pilar assim que os lances dele ficam prontos, na frente dos lances que faltam:
  medida no ESBELTO-15 (3 processos) sem ganho (906 s contra 870 s da main); descartada
- [x] PG.22 Lances refeitos pela uniformização entre lances: o motivo de cada arranjo já recusado com os mesmos
  argumentos fica guardado no processo; ESBELTO-15 com 3 processos: pilares 870 → 809 s, armadura igual nos 90 lances
- [ ] PG.11 Pilares retangulares (flexão oblíqua, `elu.aproveitamentos_n_constante`): a memória dividida entre seções
  iguais foi medida sem ganho e descartada (29/11); falta outra ideia que não mude nenhum bit

## Fase FR — Procedimentos França (pedido do Eng. Rodrigo; planejada em 30/11/2026, liberada em 05/12/2026; D-1060..D-1069, usadas até D-1068)

Referência externa do escritório (D-1060), sem nada do material no repositório; cada regra vira critério ou item de
conferência com a nossa redação. Uma fatia por PR, na ordem.

- [x] FR.1a Conferência automática dos pilares (checklist 9301): `estructo/conferencia` com os itens FR-PIL-01 a
  FR-PIL-10 (OK / ALERTA / NÃO VERIFICÁVEL), avisos na Central (origem «conferência do projeto») e a tabela
  «Conferência do projeto» no anexo do memorial; D-1060 a D-1067 gravadas; D-1068 (trecho do reservatório)
- [x] FR.1b Conferência automática das lajes (checklist 9501): FR-LAJ-01 a FR-LAJ-10 (laje fora das plantas, positivo
  nas duas direções, barra até 12 m, negativo em toda continuidade entre maciças; 05 a 10 NÃO VERIFICÁVEL)
- [x] FR.1c Conferência fôrma × armação (9999): FR-CON-01 detalhe sem elemento na fôrma, 02 viga/sapata/bloco/escada
  sem detalhe, 03 relação de ferros × desenho (`relacao_ferros.conferir`), 04 carimbo; 05 a 08 NÃO VERIFICÁVEL
- [ ] FR.2 Critérios de detalhamento de pilares do 9300, em fatias:
  - [x] FR.2a acréscimo no 1º lance sobre sapata (critério `pilares_acrescimo_sapata`, padrão 0, D-1063; barras e ℓe) e
    pilar que morre no fundo do reservatório (critério `pilares_traspasse_reservatorio`, padrão 1,00 m, estribos até o
    nível, D-1069); liga FR-PIL-07 e FR-PIL-08
  - [x] FR.2b emenda alternada (pé-direito ≥ 6,5 m, taxa > 8 % ou folga < 5 cm; ℓ0 + máx(20 cm; 0,2·ℓ0), D-1160)
  - [x] FR.2c1 2·ℓb em pilar em balanço/travado numa só direção (β ≥ 2), tracionado ou de compatibilização
    (FR-PIL-09); arranque do pilar que nasce em viga = mín(40φ; altura − cobrimento) (D-1161)
  - [x] FR.2c2 bloco ou sapata > 2 m: cantos e metade das intermediárias até o fundo com gancho, as outras retas com
    máx(40φ; ℓb,nec) (critérios `pilares_arranque_bloco_alto` e `_altura`, D-1162); prumada, prancha-modelo e 3D
  - [ ] FR.2c3 pilar que morre em bloco de transição, barras 10 cm abaixo do topo (FR-PIL-10: o modelo não tem esse
    bloco; espera o elemento)
- [x] FR.3 Balancim, gancho de fachada e impacto em viga e laje (9074, D-1064)
  - [x] FR.3a cálculo: m_d e As por metro de borda (`vigas.acao_local`), soma a um ramo do estribo sem a mínima de
    cortante, bitola sobe com s < 10 cm, estribo fechado, memorial e 14 critérios `vigas_acao_local_*` (D-1163)
  - [x] FR.3b1 tela da viga: grupo «Ações na borda» no painel Propriedades (ação e inversão); rótulo que quebra com
    largura mínima no inspector (sumia ao lado de campo largo)
  - [x] FR.3b2 laje: a viga da borda com a ação leva o negativo de borda ao maior entre o momento da grelha e o da
    ação, reto ≥ 1,40 m (balancim, gancho) ou além da face ≥ ℓx/4 (impacto); faixa do negativo longo a 0,3 do trecho
    na planta (D-1163 decidida). Gaiolas de estribos da borda: calibração
- [x] FR.4 Desníveis de laje (9504, D-1065)
  - [x] FR.4a grelha: engastamento pelo desnível entre as lajes da viga (padrão contínuo como o TQS; opção França:
    ≤ 20 cm articulado, acima δ = 0,70 por mola de Monforton e Wu), critérios `grelha_desnivel_*` (D-1164)
  - [x] FR.4b conferência: taxa da armadura no trecho rebaixado (≤ 1,0 % OK; até 1,2 % consultar; acima rever) (#1013)
  - [x] FR.4c detalhe: negativo de cada lado ≥ ℓx/4 ancorado na viga e estribo da viga de desnível somando As
    - [x] FR.4c1 laje: sobre a viga de desnível o negativo de continuidade vira duas barras, cada uma ≥ ℓx/4 na sua
      laje e ancorada na viga (dobra ≥ 15 cm e ≥ ℓb,nec − trecho horizontal na viga); critérios
      `lajes_desnivel_negativo_*` (D-1166)
    - [x] FR.4c2 viga: estribo da viga de desnível somando o As da laje a um ramo (As(bw) + Asw,ramo + AsT) (#1016)
- [x] FR.5 Regras de detalhamento de lajes (9503, D-1062)
  - [x] FR.5a conferência: FR-LAJ-12 a 17 e 09 (positivo 16–20, complementar, faixas ≥ 200 cm, negativo mínimo só
    aviso, ø8 sobre pilar, ø6,3 em garagem, casa de máquinas com malha dupla), critérios `lajes_conferencia_*` (D-1168)
  - [x] FR.5b opções no dimensionamento: ø6,3 no positivo da garagem e ø8 sobre pilar ligados, positivo 16–20
    desligado (D-1169)
  - [x] FR.5c casa de máquinas com malha dupla (positivo e malha de cima ø12,5 c/10, o negativo de borda que ela atende
    sai; `lajes_casa_maquinas_malha_dupla`) e momento volvente junto a cortina, muro ou pilar-parede (canto com o As do
    maior positivo em ℓx/3; `lajes_volvente_cortina*`, `lajes/volvente.py`), as duas opções desligadas por padrão (D-1240)
- [x] FR.6 Furos em vigas: regras de detalhamento do 9452 sobre os dois banzos (D-1067): banzo sem altura para estribo
  passa a cortante ao outro, suspensão de 4 ramos com bw > 35 cm (ligados); estribos pela largura do furo e ancoragem
  50φ como opção (D-1241)
- [x] FR.7 Punção: armadura mínima e conferência ACI opcionais (9552, D-1066, D-1242)
- [x] FR.8 Calculadora de chumbamento de barras em concreto existente (9406, D-1243): `concreto/chumbamento.py`,
  `janelas/calculadora_chumbamento.py`, botão `calculadora.chumbamento` (Calculadora › Ligações)
- [x] FR.9 Estroncas e painel de avaliação prévia (9505, 9503, D-1244): sugestão da estronca pela reação da laje por
  metro de cortina na janela «Calcular contenção» (`fundacoes/cortinas/estroncas.py`, critérios `cortinas_estronca_*`,
  `cortinas_vh_*`, `cortinas_vl_secao`) e página «Avaliação prévia» nos Relatórios (picos por pavimento, taxa × quantitativo
  preliminar, pavimentos semelhantes; `avaliacao_previa.py`, critérios `avaliacao_*`)

## Fase ID — Elementos impossíveis de dimensionar (pedido do Eng. Rodrigo, 07/12/2026; D-1290..D-1299)

- [x] ID.1 Tarja «IMPOSSÍVEL DIMENSIONAR» a 45° (estilo da «IGUALADO») no detalhe só com a geometria dos elementos
  recusados: vigas, pilares, sapatas, blocos, muros e lajes (na planta); crivo da recusa na D-1290 (07/12/2026)
- [x] ID.1b selecionar e apagar a tarja (IGUALADO e IMPOSSÍVEL DIMENSIONAR) no editor de armaduras (07/12/2026).
- [x] ID.2 Viga alavanca, escadas, piscinas e cortinas recusadas com a mesma tarja; nome da laje recusada na planta
  (10/12/2026, D-1291)

## Fase BR — Estaca broca (pedido do Eng. Rodrigo, 09/12/2026; D-1400..D-1409)

Broca = estaca escavada à mão, de pequeno diâmetro, 2 a 2,5 m, só para apoio de viga baldrame. Caso real: OBRA-3 R02,
P904/P905 («PB4=PB5» na entrega). Detalhe = o da estaca pelo FundaCalc (D-254), como o «BROCA Ø30 - ESCAVADA» da
biblioteca do escritório.

- [x] BR.1 Domínio (`Pilar.estaca_broca`), comprimento do fundo do baldrame à base (D-1401), detalhe pelo FundaCalc na
  prancha de fundações (detalhador «brocas»), fora da folha de pilares, importação do TQS reconhece a broca (D-1402) e
  lê o «DFS» da base; critérios `brocas_tipo` e `brocas_diametro_maximo`.
- [x] BR.2 Ferramenta «Estaca broca» na aba Fundações do modelador (clique sobre a viga baldrame; diâmetro e
  profundidade na janela; comando de domínio `inserir_broca`, D-1403) e marca «Estaca broca» nas propriedades do pilar.
- [x] BR.3 Carga da broca pela reação do pórtico (maior compressão característica na base) contra a admissível do
  FundaCalc: estrutural (NBR 6122:2022, tabela 4) e geotécnica pela sondagem mais próxima (escavada sem fluido);
  passo «Estacas broca» no processamento global e avisos BR-01 a BR-05 na Central (D-1404, D-1405). A armadura do
  detalhe fica a do FundaCalc para a Padm estrutural, que cobre toda carga aceita (Nk acima dela é erro BR-01).
- [x] BR.4 Ponte de volta ao TQS: o `rebaixo_base` da broca volta como «DFS» na planta em que ela nasce
  (`ColumnDetailing.baseRecess`, D-1406); a volta traz o DFS mudado no TQS. Conferida no TQS (EST-BR4-BROCA, 10/12).

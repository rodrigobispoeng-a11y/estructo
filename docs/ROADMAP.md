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
- [ ] D.3 [validação] Aceite da interface: roteiro de teste em `docs/TESTAR.md` (o que clicar e conferir), capturas de todas as janelas, lista do que ainda falta em relação ao Conceito A. Tag `ui-a-aceito`

## Fase E — Inventário, protocolo TQS e decisões de base (restante do G00)
- [ ] E.1 Inventário dos projetos da família, um arquivo por projeto em `docs/inventario/` (origem e versão conferidas, módulos, unidades, sinais, testes rodados, dependências, cópias divergentes, segredos apenas apontados, veredito). Quebrar em sub-itens por projeto: FNSvigas (com protensão), CalcPunc (com `importacao_tqs/` e `exportar_tqs.py`), Nokkentved, SapCalc, FundaCalc e BlocoCalc, MuroCalc e ProCalc
- [ ] E.2 Matriz consolidada de reaproveitamento em `docs/inventario/README.md`
- [ ] E.3 Hardware de referência: `tools/sistema.py` grava `docs/hardware/<maquina>.md`
- [ ] E.4 [validação] Lista de dispositivos alterados da NBR 6118 entre a 2014 e a 2023 com a emenda de 2026 (`docs/normas/delta-6118-2014-2023.md`), só itens, tema e efeito, sem texto da norma. Ponto de partida: diferenças entre os perfis 2014 e 2023 da instalação do TQS (`docs/inventario/TQSW.md` 2.1)
- [ ] E.5 Protocolo TQS (`docs/validacao/PROTOCOLO-TQS.md`) e esquema do manifesto de caso em código (`estructo/validacao/manifesto.py`) com testes em manifestos fictícios
- [ ] E.6 Mapa dos parâmetros de calibração do TQS (`docs/validacao/parametros-calibracao.md`), partindo da árvore de critérios e dos arquivos de casos e combinações da instalação (`docs/inventario/TQSW.md` 2.2 e 2.7)
- [ ] E.7 [validação] Proposta de tolerâncias por grandeza (`docs/validacao/TOLERANCIAS.md`)
- [ ] E.8 [validação] Roteiros dos casos CT-C1 a CT-C5 e CT-01 a CT-04 para o Eng. Rodrigo modelar no TQS V22. Avaliar antes os edifícios de exemplo do TQS em `C:\TQSW\USUARIO\TESTE` como casos prontos (`docs/inventario/TQSW.md` 2.9)
- [ ] E.9 Extratores das listagens do TQS em `estructo/tqs/`, com testes em listagens sintéticas
- [ ] E.10 [validação] Aceite do G00 e proposta detalhada do G01 e do G02 neste ROADMAP. Tag `g00-aceito`

## Fase F — Padrão de desenho de armação (preparação do G10A/G11A)
Especificação em `docs/desenho/PADRAO-DESENHO-ARMACAO.md` (05/11/2026). Sem código de desenho antes do ADR do motor vetorial 2D; esta fase prepara dados e testes.
- [ ] F.1 [validação] O Eng. Rodrigo confere a especificação e responde DUVIDAS D-05 a D-08 (remapeamento de níveis, perdas no peso, `RD=`, escala do pilar pela referência Eberick)
- [ ] F.2 Catálogo de categorias semânticas e estilos de texto (mm de papel) em arquivo de configuração do Estructo, com os valores da seção 3.2 e 4.1 como padrão e teste de carga
- [ ] F.3 Formatador da chamada de barra e da tabela de ferros/resumo de aço (texto puro, sem desenho), com oráculo manual (massa linear NBR 7480) e casos do exemplo reescritos como dados sintéticos
- [ ] F.4 Pedir ao Eng. Rodrigo os DXFs de exemplo no repositório privado `estructo-baselines` para os testes de importação de camadas (G04T)

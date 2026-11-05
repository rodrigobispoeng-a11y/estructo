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
- [x] C.9 Janela "Dados do edifício" (pedido do Eng. Rodrigo em 05/11/2026, inspirada na configuração de edifício do TQS, sem copiar ícones ou textos): uma janela com abas que substitui a do C.3 e abre também ao criar um edifício novo. Quebrado em:
  - [x] C.9.1 Domínio: `Edificio.modelo_estrutural` (Modelo IV = grelhas dos pavimentos + pórtico de vigas e pilares; Modelo VI = lajes no modelo global; PLANEJAMENTO 8, linha 243), padrão Modelo IV (primeiro a ser validado, R3), validação e arquivo provisório (arquivos antigos abrem com o padrão). Só dado de entrada: nenhuma análise existe ainda
  - [x] C.9.2 Tela (redação final após os pedidos do Eng. Rodrigo de 05/11/2026): janela larga com o corte esquemático fixo à esquerda (desenho provisório até o modelo do Eng. Rodrigo, D-07; zoom) e abas Gerais (identificação, norma do projeto com avisos, tipo de estrutura informativo), Modelo (IV/VI com aviso "análise ainda não implementada"; corpos e juntas), Pavimentos (tabela sincronizada com o corte; adicionar acima/abaixo, remover, recalcular cotas; instâncias), Materiais e Cobrimentos e incêndio (do projeto, reaproveitando C.4 e C.6), Cargas (vento C.12 e redução de sobrecarga C.13 "em construção"), Critérios (resumo por tipo de elemento e atalho) e Gerenciamento (somente leitura). OK num só passo de desfazer; comando Novo edifício. Prints em `docs/capturas/C9/`
  - [x] C.9.3 Domínio (decisões do Eng. Rodrigo em 05/11/2026): (a) edifício novo sempre começa com o pavimento "Fundação", tipo Fundação, pé-direito 0,00 m (altura zero permitida só para o tipo Fundação); (b) campos novos: título do edifício (separado do nome), descrição em texto livre, datas de criação e de alteração do edifício, número do projeto; (c) definir a cota absoluta do nível osso da estrutura (N.O) de um pavimento (ou de uma repetição dele): todas as cotas do edifício se deslocam do mesmo valor, alturas mantidas; a cota absoluta é a coordenada Z global do modelo do edifício e será respeitada na exportação IFC (elevação dos pavimentos); relação com `Projeto.cota_referencia` registrada em DUVIDAS. Corpos e juntas confirmados na aba Modelo
  - [x] C.9.4 Tela: botão "Definir cota" no corte esquemático (clique sobre uma cota → informa o valor absoluto → as demais cotas se atualizam, um passo de desfazer); campos novos nas abas Gerais e Gerenciamento; edifício novo com Fundação. Prints em `docs/capturas/C9/` (continuação da numeração)
  - [x] C.9.5 Classe de consequência e vida útil (decisão do Eng. Rodrigo em 05/11/2026, a partir da NBR 6118:2023/Em1:2026 5.3, tabela 5.1, 6.2.2 e 6.2.4): no edifício, classe de consequência CC1, CC2 ou CC3 (padrão CC3, que a norma manda adotar na dúvida, 5.3.3), responsável pela avaliação técnica de projeto (ATP) e registro de dispensa da ATP (só CC1 e CC2, por acordo formalizado, 5.3.5); vida útil de projeto (padrão 50 anos, 6.2.4; outro valor gera aviso). Domínio, arquivo provisório e validação; tela na aba Gerais com os casos típicos resumidos em palavras próprias (sem texto da norma). Prints em `docs/capturas/C9/`
- [ ] C.10 Aba "Critérios" no ribbon (pedido do Eng. Rodrigo em 05/11/2026): abre a janela de critérios dividida por tipo de elemento (Gerais, Estabilidade global, Vigas, Pilares, Lajes, Fundações, Reservatórios, Muros de arrimo). Cada critério do catálogo ganha uma identificação única e permanente (código por tipo de elemento, nunca reaproveitado), mostrada na janela em coluna própria; o texto de origem do valor não muda (o pedido do Eng. Rodrigo é a identificação única; "na origem" era redação do agente, corrigida em 05/11/2026 após a revisão). Quebrado em:
  - [x] C.10.1 Domínio: `codigo` e `tipo_elemento` em cada definição do catálogo de `estructo/criterios.py`; teste de unicidade, formato e de que os códigos já publicados não mudam
  - [ ] C.10.2 Tela: aba Critérios no ribbon e janela com uma seção por tipo de elemento (mantém valor efetivo, padrão, faixa, unidade, item, escopo e origem do C.7); captura e prints em `docs/capturas/C10/`
- [ ] C.11 Abas "Reservatórios" e "Muros de arrimo" no ribbon (pedido do Eng. Rodrigo em 05/11/2026), na ordem do PLANEJAMENTO 3, com comandos de lançamento identificados "em construção" como as demais; atalho de cada uma para os critérios do seu tipo de elemento
- [ ] C.12 Vento (pedido do Eng. Rodrigo em 05/11/2026): editor e janela própria, aberta pela aba Cargas da janela Dados do edifício. Entrada de dados da NBR 6123 (V0, fator topográfico S1, rugosidade e classe para S2, fator estatístico S3, coeficientes de arrasto e ângulos de incidência por direção), cada valor com origem. Cálculo de forças só com oráculo independente (exemplo resolvido de livro ou cálculo manual). Quebrar em sub-itens antes de começar (domínio, cálculo, tela)
- [ ] C.13 Redução de sobrecarga (pedido do Eng. Rodrigo em 05/11/2026): janela de definição dos redutores das cargas variáveis em pilares e fundações conforme a NBR 6120 (edição a confirmar; conferir o item e a tabela da edição vigente antes de transcrever, registrar em DUVIDAS), aberta pela aba Cargas da janela Dados do edifício

## Fase D — Configurações do programa
- [ ] D.1 Janela de configurações: unidades de apresentação, idioma dos rótulos, tema (claro padrão), atalhos, pastas padrão, recuperação automática
- [ ] D.2 Tabelas de conversão de camadas para exportação CAD: importar os arquivos `LAYERST.DAT` (formas e armaduras, formato no PLANEJAMENTO 13.5), mostrar a tabela, uma por tipo de desenho. Teste com arquivo sintético no mesmo formato (o real fica fora do repositório)
- [ ] D.3 [validação] Aceite da interface: roteiro de teste em `docs/TESTAR.md` (o que clicar e conferir), capturas de todas as janelas, lista do que ainda falta em relação ao Conceito A. Tag `ui-a-aceito`

## Fase E — Inventário, protocolo TQS e decisões de base (restante do G00)
- [ ] E.1 Inventário dos projetos da família, um arquivo por projeto em `docs/inventario/` (origem e versão conferidas, módulos, unidades, sinais, testes rodados, dependências, cópias divergentes, segredos apenas apontados, veredito). Quebrar em sub-itens por projeto: FNSvigas (com protensão), CalcPunc (com `importacao_tqs/` e `exportar_tqs.py`), Nokkentved, SapCalc, FundaCalc e BlocoCalc, MuroCalc e ProCalc
- [ ] E.2 Matriz consolidada de reaproveitamento em `docs/inventario/README.md`
- [ ] E.3 Hardware de referência: `tools/sistema.py` grava `docs/hardware/<maquina>.md`
- [ ] E.4 [validação] Lista de dispositivos alterados da NBR 6118 entre 2014 e 2026 (`docs/normas/delta-6118-2014-2026.md`), só itens, tema e efeito, sem texto da norma
- [ ] E.5 Protocolo TQS (`docs/validacao/PROTOCOLO-TQS.md`) e esquema do manifesto de caso em código (`estructo/validacao/manifesto.py`) com testes em manifestos fictícios
- [ ] E.6 Mapa dos parâmetros de calibração do TQS (`docs/validacao/parametros-calibracao.md`)
- [ ] E.7 [validação] Proposta de tolerâncias por grandeza (`docs/validacao/TOLERANCIAS.md`)
- [ ] E.8 [validação] Roteiros dos casos CT-C1 a CT-C5 e CT-01 a CT-04 para o Eng. Rodrigo modelar no TQS V22
- [ ] E.9 Extratores das listagens do TQS em `estructo/tqs/`, com testes em listagens sintéticas
- [ ] E.10 [validação] Aceite do G00 e proposta detalhada do G01 e do G02 neste ROADMAP. Tag `g00-aceito`

# D.3 — Capturas de todas as janelas (aceite da interface)

Estado do ramo em 05/11/2026 (962 testes passando, com as correções C1, V7 e C2). Geradas de uma vez por
`python tools/capturar.py --lote-d3 docs/capturas/D3` (Qt offscreen, Linux; a fonte no Windows será a
Segoe UI e o tamanho dos textos pode mudar um pouco). Cada captura roda num processo próprio, com as
preferências do usuário isoladas num arquivo temporário (nenhum layout, atalho ou caminho real é lido
ou gravado).

- Janela principal, Modelador e janelas grandes: 1366×768. Diálogos menores: tamanho de abertura
  (todos cabem em 1366×768), indicado na tabela.
- Todos os dados são de **exemplo** ("Residencial Exemplo", "Torre (exemplo)"). Camadas CAD e isopletas
  usam só os arquivos **sintéticos** de `tests/dados/` (as isopletas sintéticas ficam no oceano, lon 10
  a 11, por isso o 45 mostra o Brasil sem linhas e o ponto fora das UFs). Os resultados de vento e de
  redução que aparecem vêm do domínio, validados só contra os oráculos dos testes (as faixas âmbar
  dizem isso na tela).
- O roteiro de teste correspondente está em `docs/TESTAR.md`, seção "Roteiro de aceite da interface
  (D.3)". As diferenças em relação ao Conceito A estão em `docs/interface/pendencias-conceito-a.md`.

| Nº | Arquivo | Tela | Tamanho | Origem |
|---|---|---|---|---|
| 01 | `01-janela-principal-sem-projeto.png` | Janela principal ao abrir, sem projeto (aba Modelagem) | 1366×768 | B.2 |
| 02 | `02-janela-principal-com-projeto-exemplo.png` | Janela principal com projeto: árvore, vistas "em construção", Ocorrências com aviso | 1366×768 | B.2, C.2 |
| 03 | `03-ribbon-projeto.png` | Aba Projeto (Arquivo, Dados, Critérios, Biblioteca, Programa) | 1366×768 | B.2, C.9, C.8, D.1 |
| 04 | `04-ribbon-criterios.png` | Aba Critérios (por tipo de elemento) | 1366×768 | C.10.2 |
| 05 | `05-ribbon-modelagem.png` | Aba Modelagem (Abrir Modelador, Elementos, Eixos, Cargas, Capturas, Verificar) | 1366×768 | B.2, C.14 |
| 06 | `06-ribbon-vigas.png` | Aba Vigas | 1366×768 | B.2 |
| 07 | `07-ribbon-pilares.png` | Aba Pilares | 1366×768 | B.2 |
| 08 | `08-ribbon-lajes.png` | Aba Lajes | 1366×768 | B.2 |
| 09 | `09-ribbon-fundacoes.png` | Aba Fundações | 1366×768 | B.2 |
| 10 | `10-ribbon-reservatorios.png` | Aba Reservatórios (com atalho para os critérios) | 1366×768 | C.11 |
| 11 | `11-ribbon-muros-de-arrimo.png` | Aba Muros de arrimo (com atalho para os critérios) | 1366×768 | C.11 |
| 12 | `12-ribbon-protensao.png` | Aba Protensão | 1366×768 | B.2 |
| 13 | `13-ribbon-analise.png` | Aba Análise | 1366×768 | B.2 |
| 14 | `14-ribbon-detalhamento.png` | Aba Detalhamento (com Exportação CAD) | 1366×768 | B.2, D.2.2 |
| 15 | `15-ribbon-bim.png` | Aba BIM | 1366×768 | B.2 |
| 16 | `16-inspector-projeto.png` | Projeto selecionado na árvore → inspector com grupos e Aplicar/Cancelar | 1366×768 | B.6, C.2 |
| 17 | `17-menu-paineis.png` | Menu "Painéis" (mostrar/ocultar cada painel) | 1366×768 | B.3 |
| 18 | `18-comando-em-construcao.png` | "Lançar viga": aviso "em construção" no painel Comandos e na barra de estado | 1366×768 | B.4 |
| 19 | `19-pesquisa-lista-de-sugestoes-sem-acento.png` | Pesquisa "criterios" (sem acento) com a lista de sugestões aberta | 1366×768 | B.4, correção C1 |
| 20 | `20-pesquisa-enter-executa-sem-acento.png` | "consistencia" + Enter executa "Consistência do modelo" (sem acento) | 1366×768 | B.4 |
| 21 | `21-novo-projeto-1-identificacao.png` | Assistente Novo projeto, página 1 | 560×440 | C.2 |
| 22 | `22-novo-projeto-2-local.png` | Assistente, página 2 (local) | 560×440 | C.2 |
| 23 | `23-novo-projeto-3-unidades-norma.png` | Assistente, página 3 (unidades, norma, norte, origem) | 560×440 | C.2, C.9.6 |
| 24 | `24-novo-projeto-4-resumo.png` | Assistente, página 4 (resumo com pendências) | 560×440 | C.2 |
| 25 | `25-edificio-gerais.png` | Dados do edifício — Gerais (identificação, norma, classe de consequência, ATP, vida útil) | 1366×768 | C.9.2, C.9.4, C.9.5 |
| 26 | `26-edificio-modelo.png` | Dados do edifício — Modelo (IV/VI, corpos e juntas) | 1366×768 | C.9.1, C.9.2 |
| 27 | `27-edificio-pavimentos-corte.png` | Dados do edifício — Pavimentos com o corte esquemático e as instâncias | 1366×768 | C.3, C.9.2 |
| 28 | `28-edificio-materiais.png` | Dados do edifício — Materiais | 1366×768 | C.4, C.9.2 |
| 29 | `29-edificio-cobrimentos-incendio.png` | Dados do edifício — Cobrimentos e incêndio | 1366×768 | C.6, C.9.2 |
| 30 | `30-edificio-cargas.png` | Dados do edifício — Cargas (vento e redução já informados) | 1366×768 | C.12.2, C.13.2 |
| 31 | `31-edificio-criterios.png` | Dados do edifício — Critérios (resumo por tipo e atalho) | 1366×768 | C.9.2, C.10.2 |
| 32 | `32-edificio-gerenciamento.png` | Dados do edifício — Gerenciamento (somente leitura, datas) | 1366×768 | C.9.4 |
| 33 | `33-edificio-definir-cota-modo.png` | "Definir cota" ligado: clicar sobre uma cota do corte | 1366×768 | C.9.4 |
| 34 | `34-edificio-cota-absoluta-aplicada.png` | Térreo em 812,400 m; as demais cotas acompanham | 1366×768 | C.9.3, C.9.4 |
| 35 | `35-edificio-novo-com-fundacao.png` | Novo edifício: começa com "Fundação" de pé-direito 0,00 m | 1366×768 | C.9.3 |
| 36 | `36-materiais.png` | Janela Materiais (valores efetivos com origem) | 1366×768 | C.4 |
| 37 | `37-secoes.png` | Janela Seções (prévia, propriedades, "substituir por") | 1366×768 | C.5 |
| 38 | `38-durabilidade-incendio.png` | Janela Durabilidade e incêndio | 1366×768 | C.6 |
| 39 | `39-criterios-vigas.png` | Janela Critérios, tipo Vigas, CR5 com sobrescritas | 1366×768 | C.7, C.10.2 |
| 40 | `40-criterios-pesquisa.png` | Janela Critérios, pesquisa "flecha" | 1366×768 | C.10.2 |
| 41 | `41-biblioteca-comparacao.png` | Aplicar biblioteca: antes/depois e resultados invalidados | 955×480 | C.8 |
| 42 | `42-vento-dados-e-resultados.png` | Editor de vento: dados com origem, direções, resultados por pavimento | 1366×768 | C.12.2 |
| 43 | `43-vento-forcas-por-direcao.png` | Editor de vento: forças por direção | 1366×768 | C.12.2 |
| 44 | `44-vento-mapa-sem-arquivo-brasilia.png` | Mapa de isopletas sem arquivo; clique em Brasília → DF, sem sugestão | 1366×768 | C.12.3b |
| 45 | `45-vento-mapa-isopletas-sinteticas.png` | Isopletas sintéticas importadas; V0 sugerido com origem e "Usar este V0" | 1366×768 | C.12.3b |
| 46 | `46-reducao-padrao-desligada.png` | Redução de sobrecarga no padrão (desligada, tabela vazia) | 1366×768 | C.13.2 |
| 47 | `47-reducao-ligada-quadro.png` | Redução ligada, tabela conferida, quadro por ocorrência | 1366×768 | C.13.2 |
| 48 | `48-configuracoes-geral.png` | Configurações — Geral (unidades, idioma, tema) | 900×620 | D.1 |
| 49 | `49-configuracoes-atalhos.png` | Configurações — Atalhos | 900×620 | D.1 |
| 50 | `50-configuracoes-pastas.png` | Configurações — Pastas | 900×620 | D.1 |
| 51 | `51-configuracoes-recuperacao.png` | Configurações — Recuperação automática | 900×620 | D.1 |
| 52 | `52-recuperacao-aviso-na-abertura.png` | Aviso de cópias de recuperação na abertura (cópias fictícias) | 720×360 | D.1 |
| 53 | `53-camadas-cad-sem-tabelas.png` | Camadas CAD sem tabelas | 1000×680 | D.2.2 |
| 54 | `54-camadas-cad-formas.png` | Camadas CAD — Formas importada (sintético) | 1000×680 | D.2.2 |
| 55 | `55-camadas-cad-armaduras.png` | Camadas CAD — Armaduras importada (sintético) | 1000×680 | D.2.2 |
| 56 | `56-camadas-cad-problemas-da-leitura.png` | Arquivo com linhas recusadas aceito: problemas com número da linha | 1000×680 | D.2.2 |
| 57 | `57-modelador-planta-e-3d-lado-a-lado.png` | Modelador (F11): ribbon própria, seletor de pavimento, planta + 3D lado a lado | 1366×768 | C.14.1 |
| 58 | `58-modelador-so-planta.png` | Modelador, só planta | 1366×768 | C.14.2 |
| 59 | `59-modelador-empilhados.png` | Modelador, planta + 3D empilhados | 1366×768 | C.14.2 |
| 60 | `60-modelador-3d-destacado.png` | Modelador com o 3D em janela própria (a principal fica só com a planta) | 1366×768 | C.14.2 |
| 61 | `61-janela-3d-propria.png` | A janela 3D própria (movível para outro monitor) | 1000×640 | C.14.2 |
| 62 | `62-correcao-c1-antes-pesquisa-sem-lista.png` | Etapa antiga (era a 19): texto digitado e nenhuma lista (defeito C1) | 1366×768 | D.3 |
| 63 | `63-correcao-c1-depois-lista-de-sugestoes.png` | Correção C1: "consistencia" mostra "Consistência do modelo — Modelagem" | 1366×768 | D.3 |
| 64 | `64-correcao-v7-cabecalhos-dos-paineis-fechar-visivel.png` | Correção V7: cabeçalhos de Projeto e Propriedades com destacar e fechar (ampliado 2×) | recorte | D.3 |
| 65 | `65-correcao-c2-barra-de-estado-completo-com-avisos.png` | Correção C2: barra de estado "completos, com 1 aviso(s)" com ícone de aviso (ampliado 2×) | recorte | D.3 |
| 66 | `66-correcao-c2-resumo-do-assistente-com-avisos.png` | Correção C2: resumo do assistente com a linha de situação e sem "Tudo certo" | 560×440 | D.3 |

Total: 66 capturas. As de 01 a 61 foram regeradas depois das correções (a barra de estado e os
cabeçalhos dos painéis mudaram em todas as da janela principal); a 62 é a etapa antiga guardada.

Não capturáveis em modo offscreen (conferir no Windows pelo roteiro do TESTAR): janela flutuando
sobre outro monitor, arrastar painéis, escala de tela 125/150 %, barra de título nativa do Windows,
diálogos de arquivo do Windows, caixas de confirmação padrão do Qt e o fechamento forçado do programa.

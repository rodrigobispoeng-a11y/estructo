# Roadmap do Estructo

Fila de trabalho dos agentes. **Um arquivo por frente** em `docs/roadmap/` (C1 da revisão do código, 10/12/2026); este
índice é GERADO por `python tools/roadmap.py --gerar` e não se edita à mão.

Regra: pegar o **primeiro** `[ ]` na ordem dos arquivos abaixo (`python tools/roadmap.py --proximo` mostra qual), fazer
só ele, marcar `[x]` no arquivo da frente com teste verde e registrar em `docs/progresso/`. Itens grandes podem ser
quebrados no próprio arquivo antes de começar. Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO:` e só são marcados
`[x]` depois da resposta do Eng. Rodrigo, registrada no diário. Frente nova: arquivo novo `NN-<código>.md` com o
próximo número, começando por `## <título>`, e depois `python tools/roadmap.py --gerar`.

Ordem escolhida pelo Eng. Rodrigo em 05/11/2026: **interface primeiro** (janelas, botões, layout,
janelas de entrada de dados e configurações); inventário, protocolo TQS e análise depois.
Enquanto não houver cálculo, nenhuma tela mostra resultado de engenharia: só entrada de dados.
Referência: `docs/PLANEJAMENTO.md` seções 3 (Conceito A), 4.2 (cadastro), 7.2 (critérios) e 16.

| Ordem | Arquivo | Frente |
|---|---|---|
| 01 | [01-a.md](roadmap/01-a.md) | Fase A — Base do repositório |
| 02 | [02-b.md](roadmap/02-b.md) | Fase B — Shell Conceito A (PLANEJAMENTO 3.1 a 3.3) |
| 03 | [03-c.md](roadmap/03-c.md) | Fase C — Janelas de entrada de dados (PLANEJAMENTO 4.2) |
| 04 | [04-d.md](roadmap/04-d.md) | Fase D — Configurações do programa |
| 05 | [05-e.md](roadmap/05-e.md) | Fase E — Inventário, protocolo TQS e decisões de base (restante do G00) |
| 06 | [06-h.md](roadmap/06-h.md) | Fase H — G01: elementos, comandos, desfazer e arquivo de projeto (proposta de 08/11/2026) |
| 07 | [07-i.md](roadmap/07-i.md) | Fase I — G02: renderer 3D e vista 3D do modelo |
| 08 | [08-j.md](roadmap/08-j.md) | Fase J — G05A: modelador de pavimento com 3D simultâneo |
| 09 | [09-k.md](roadmap/09-k.md) | Fase K — G05: modelo analítico, pórtico espacial e grelhas (sem esforços) |
| 10 | [10-s.md](roadmap/10-s.md) | Fase S — G04: kernel linear de barras espaciais (PLANEJAMENTO, tabela de gates) |
| 11 | [11-m.md](roadmap/11-m.md) | Fase M — Controle por IA via MCP (PLANEJAMENTO 10.1, D-08) |
| 12 | [12-n.md](roadmap/12-n.md) | Fase N — Objetos de volumetria (PLANEJAMENTO 15.4, pedido de 10/11/2026) |
| 13 | [13-p.md](roadmap/13-p.md) | Fase P — Editor gráfico e de armaduras (ADR-0007, PLANEJAMENTO 11.5, pedido de 12/11/2026) |
| 14 | [14-l.md](roadmap/14-l.md) | Fase L — Lajes: dimensionamento e detalhamento (PLANEJAMENTO 11.6, gate G10L, pedido de 12/11/2026) |
| 15 | [15-q.md](roadmap/15-q.md) | Fase Q — Blocos sobre estacas (PLANEJAMENTO 11.7, ADR-0010, gate G10B, pedido de 12/11/2026) |
| 16 | [16-u.md](roadmap/16-u.md) | Fase U — Pilares: solver, dimensionamento e detalhamento (PLANEJAMENTO 11.8, ADR-0011, gate G10P, pedido de 12/11/2026) |
| 17 | [17-v.md](roadmap/17-v.md) | Fase V — Vigas de concreto armado (gate G10V, D-280 a D-284, pedido de 13/11/2026) |
| 18 | [18-w.md](roadmap/18-w.md) | Fase W — Vigas protendidas (módulo de protensão, G13, D-280 e D-284) |
| 19 | [19-lp.md](roadmap/19-lp.md) | Fase LP — Lajes protendidas e editor de lajes protendidas (frente aberta em 05/12/2026, D-1150..D-1159) |
| 20 | [20-t.md](roadmap/20-t.md) | Fase T — Importação de edifício detalhado do TQS (PLANEJAMENTO 13.8, gate G11T, D-10, pedido de 16/11/2026) |
| 21 | [21-f.md](roadmap/21-f.md) | Fase F — Padrão de desenho de armação (preparação do G10A/G11A) |
| 22 | [22-g.md](roadmap/22-g.md) | Fase G — Pedidos de 07/11/2026 que dependem de motor |
| 23 | [23-vi.md](roadmap/23-vi.md) | Fase VI — Validação independente do TQS (PLANEJAMENTO 19.5, gate G-VI proposto, pedido de 26/11/2026) |
| 24 | [24-r.md](roadmap/24-r.md) | Fase R — Apresentação dos resultados (pedido do Eng. Rodrigo de 28/11/2026; referências em privado/REF-RESUMO) |
| 25 | [25-ps.md](roadmap/25-ps.md) | Fase PS — Piscinas de concreto armado (pedido do Eng. Rodrigo de 28/11/2026) |
| 26 | [26-iu.md](roadmap/26-iu.md) | Fase IU — Interface e usabilidade (pedido de 28/11/2026; levantamento em `/mnt/project-files/estructo/usabilidade-28-11/`) |
| 27 | [27-pg.md](roadmap/27-pg.md) | PG. Processamento global mais rápido (pedido do Eng. Rodrigo, 28/11/2026: «o mesmo edifício no TQS não passa de 5 min», sem travar o uso do PC) |
| 28 | [28-fr.md](roadmap/28-fr.md) | Fase FR — Procedimentos França (pedido do Eng. Rodrigo; planejada em 30/11/2026, liberada em 05/12/2026; D-1060..D-1069, usadas até D-1068) |
| 29 | [29-id.md](roadmap/29-id.md) | Fase ID — Elementos impossíveis de dimensionar (pedido do Eng. Rodrigo, 07/12/2026; D-1290..D-1299) |
| 30 | [30-br.md](roadmap/30-br.md) | Fase BR — Estaca broca (pedido do Eng. Rodrigo, 09/12/2026; D-1400..D-1409) |
| 31 | [31-gd.md](roadmap/31-gd.md) | Fase GD — Fluxo global × «Gerar detalhamento» por etapas (pedido do Eng. Rodrigo, 11/12/2026; D-1990..D-1999) |
| 32 | [32-em.md](roadmap/32-em.md) | EM. Folhas e emissão rápidas (pedido do Eng. Rodrigo, 11/12/2026: «Continue verificando oportunidades de otimização») |
| 33 | [33-pc.md](roadmap/33-pc.md) | PC. Planta de cargas como a do TQS (pedido do Eng. Rodrigo, 13/12/2026: «vamos reproduzir os casos de carga que o TQS dispõe e a forma de geração de tabela de cargas (planta de cargas)»; «a tabela de cargas pode ser gerada na documentação e inserida como tabela desenhada na prancha de locação») |
| 34 | [34-at.md](roadmap/34-at.md) | AT. Articulação em trecho de viga como no TQS (pedido do Eng. Rodrigo, 14/12/2026: «aproximar o mouse das extremidades de uma viga ativa um brilho de seleção próximo ao apoio [...] particularmente útil ao se utilizar a ferramenta de articulação em trecho, em que é possível definir o nível de restrição nos apoios (flexão, flexão lateral, torção e translação)») |
| 35 | [35-rr.md](roadmap/35-rr.md) | RR. Fluxo rápido na OBRA-3 (pedido do Eng. Rodrigo, 15/12/2026: global de mais de 45 min no notebook, «Diagrama» do detalhamento de lajes resolvendo a grelha logo depois do global, «Gerar detalhamento» de mais de 5 min) |
| 36 | [36-ja.md](roadmap/36-ja.md) | JA. Janelas, menus e calculadoras dentro da meta (pedido do Eng. Rodrigo, 15/12/2026: «verifique os tempos de abertura dos menus e configurações, abertura de calculadoras») |
| 37 | [37-pv.md](roadmap/37-pv.md) | PV. Produtos do pavimento no navegador (pedido do Eng. Rodrigo, 15/12/2026: «ao selecionar um pavimento na árvore, quero ver armaduras de lajes, grelha ELU e ELS do pavimento», «a prancha da emissão e os relatórios de quantitativos do pavimento», «mostre com a miniatura») |
| 38 | [38-pl.md](roadmap/38-pl.md) | PL. Relatórios de pilares como os do TQS (pedido do Eng. Rodrigo, 15/12/2026 11h50 UTC: «relatórios idênticos ao TQS para pilares, além dos que já definimos; mantenha o mesmo layout dos relatórios do TQS e disponibilize na pasta do pavimento») |
| 39 | [39-gr.md](roadmap/39-gr.md) | GR. Desenho da grelha do pavimento como o do TQS (pedido do Eng. Rodrigo, 15/12/2026: «Quero o desenho da grelha por pavimento, idêntico ao do TQS»; «a grelha que o TQS monta, com as barras, ligação com pilares, propriedades das barras») |
| 40 | [40-ve.md](roadmap/40-ve.md) | VE. Visualizador de esforços rápido (pedido do Eng. Rodrigo, 16/12/2026: «VERIFIQUE o desempenho do visualizador de grelha ELU/ELS dos pavimentos»; «notei grandes gargalos no visualizador de grelha e pórtico espacial, principalmente com transparência»; «a grelha não linear fica sendo refeita toda vez que tento verificar a flecha») |
| 41 | [41-cn.md](roadmap/41-cn.md) | CN. Cancelar sem travar (pedido do Eng. Rodrigo, 16/12/2026: «ao clicar em cancelar no editor de armaduras, ou em alguma calculadora, às vezes o programa trava e não fecha»; «verifique o botão cancelar de forma geral aonde ele existir») |
| 42 | [42-le.md](roadmap/42-le.md) | LE. Limpar edifício completo (pedido do Eng. Rodrigo, 16/12/2026: «o botão de limpar o edifício não está fazendo a limpeza completa: ainda ficam resquícios de relatórios, os detalhamentos de armaduras; a lista de emissão ainda fica preenchida com as pranchas (sem desenho); listas de materiais ainda ficam disponíveis») |
| 43 | [43-sf.md](roadmap/43-sf.md) | SF. Sincronizar as folhas geradas com o modelo (pedido do Eng. Rodrigo, 19/12/2026: «depois que as pranchas são geradas pelo botão de gerar detalhamento, elas recebem cotas, acabamento etc.; gostaria que modificações salvas (seja nas fôrmas ou armaduras) resultem em um status da prancha como desatualizado; ao atualizar o detalhamento, as modificações feitas no modelador ou armaduras são refletidas nas pranchas geradas») |
| 44 | [44-cb.md](roadmap/44-cb.md) | CB. Carimbo editável na emissão (pedido do Eng. Rodrigo, 19/12/2026: «eu gostaria de poder editar livremente o carimbo das pranchas na emissão; os dados preenchidos ou modificados manualmente ficam com uma cor vermelha na tela (mas são pretos na impressão)» e «deixe um campo de texto editável para todos os dados do carimbo; ao clicar duas vezes em cima do carimbo abre a edição do mesmo (ou clicar com o direito e editar dados do carimbo)») |
| 45 | [45-ly.md](roadmap/45-ly.md) | LY. Layers do DXF das plantas no modelo do escritório (pedido do Eng. Rodrigo, 20/12/2026, com o «LAYERS-DXF.dxf»: «quero que as layers do DXF saiam exatamente nesse modelo, com as mesmas cores, espessura e layers como padrão») |
| 46 | [46-ct.md](roadmap/46-ct.md) | CT. Catálogos do TQS (pedido do Eng. Rodrigo, 22/12/2026: «trazer exatamente os mesmos catálogos de cargas, enchimentos de lajes, tipo de vigotas, do TQS») |
| 47 | [47-mf.md](roadmap/47-mf.md) | MF. Calculadora de elementos finitos 2D e 3D (pedido do Eng. Rodrigo, 23/12/2026: «calculadora específica para análise estrutural em 2D e 3D por meio de MEF no mesmo estilo do SAP2000», isolada, com campo de tensões, vinculações, exemplos do livro do CSFM e comparação com o SAP2000) |
| 48 | [48-rs.md](roadmap/48-rs.md) | RS. Reservatórios enterrados, semienterrados, apoiados e suspensos (pedido do Eng. Rodrigo, 23/12/2026: «disponibilize a opção de reservatórios enterrados, semi enterrados, reservatórios suspensos») |
| 49 | [49-pre.md](roadmap/49-pre.md) | PRE. Edifício pré-moldado (pedido do Eng. Rodrigo, 23/12/2026: «adicionar o modelo de edifício como pré-moldado é possível, aproveitando a interface hoje do Estructo?») |
| 50 | [50-se.md](roadmap/50-se.md) | SE. Interação solo-estrutura e módulo de fundações (pedido do Eng. Rodrigo, 24/12/2026: «implementação do SISEs idêntico ao TQS», com radier, radier estaqueado, blocos sobre estacas, sapatas e tubulão) |
| 51 | [51-re.md](roadmap/51-re.md) | RE. Relatórios e memoriais mais enxutos (pedido do Eng. Rodrigo, 24/12/2026) |
| 52 | [52-met.md](roadmap/52-met.md) | MET. Perfis metálicos laminados, soldados e formados a frio (pedido do Eng. Rodrigo, 25/12/2026: «Implemente o dimensionamento de perfis metálicos, ligações com análises por MEF igual ao idea statica ou cype connect») |
| 53 | [53-tk.md](roadmap/53-tk.md) | TK. Ponte com o Tekla Structures (pedido do Eng. Rodrigo, 25/12/2026: «Vamos criar uma ponte com o tekla, para que um modelo feito nele seja lido no estructo e vice versa») |
| 54 | [54-lf.md](roadmap/54-lf.md) | LF. Elementos de cada folha na lista de emissão (pedido do Eng. Rodrigo, 25/12/2026: «no gerenciador de folhas de emissão, cada folha terá um submenu recolhido que apresenta os elementos que fazem parte daquela folha») |
| 55 | [55-mt.md](roadmap/55-mt.md) | MT. Fluidez das funcionalidades novas (pedido do Eng. Rodrigo, 25/12/2026) |
| 56 | [56-bp.md](roadmap/56-bp.md) | BP. Biblioteca de perfis e materiais (pedido do Eng. Rodrigo, 26/12/2026: «crie uma central para editar biblioteca de perfis padrão e perfis de usuário, separando em categorias de perfis») |
| 57 | [57-vn.md](roadmap/57-vn.md) | VN. Vento em edificações, como o Notus (pedido do Eng. Rodrigo, 26/12/2026: «Vamos incorporar uma ferramenta igual no estructo», só no edifício metálico) |
| 58 | [58-ifc.md](roadmap/58-ifc.md) | IFC. Edifício a partir do IFC (pedido do Eng. Rodrigo, 01/01/2027: «Crie uma opção de montar um edifício inteiro no estructo a partir de uma importação de um IFC») |
| 59 | [59-ma.md](roadmap/59-ma.md) | MA. Manual do Estructo (pedido do Eng. Rodrigo, 02/01/2027: «redigir um manual completo com todas as funcionalidades do estructo, com figuras e exemplos de aplicação», num menu da «Sobre») |

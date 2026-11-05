# Pendências da interface em relação ao Conceito A (material do D.3)

Situação em 05/11/2026, ao fim das Fases B a D (962 testes passando após as correções C1, V7 e C2). Consolida:
(1) as diferenças entre as capturas atuais (`docs/capturas/D3/`) e as imagens do Conceito A
(`design/conceitos/`), e (2) as pendências de interface registradas no `docs/PROGRESSO.md`, com o
item de origem. Itens marcados **[D.3]** foram achados agora, ao gerar as capturas do aceite.

No D.3 foram corrigidas só C1, V7 e C2 (pedido do coordenador, antes do teste do Eng. Rodrigo); as demais continuam abertas. A ordem dentro de cada
grupo é de importância, a mais alta primeiro. Pendências só de domínio ou de documentação (sem efeito
visível na tela) ficam fora desta lista; continuam no PROGRESSO e no DUVIDAS.

## 1. Bloqueado por ADR ou por etapa futura (não é defeito da Fase B–D)

| # | O que falta (Conceito A) | Depende de | Origem |
|---|---|---|---|
| A1 | Planta de lançamento desenhada (eixos A–D / 1–4, cotas, vigas e pilares com nome e seção, laje com h, seleção destacada em verde-petróleo). Hoje: aviso "Planta em construção — aguarda ADR do motor vetorial 2D (G02)". | ADR do motor vetorial 2D (G02) | B.2, C.14 |
| A2 | Vista 3D sincronizada (estrutura, elemento selecionado destacado, indicador de eixos XYZ no canto, ferramentas órbita / cubo de vistas / visibilidade). Hoje: aviso "aguarda ADR do renderer 3D (G02)". | ADR do renderer 3D (G02) | B.2, C.14 |
| A3 | Seleção sincronizada árvore ↔ planta ↔ 3D ↔ inspector ↔ tabelas e câmeras 2D/3D independentes (PLANEJAMENTO 3.3 itens 1–3). Só o estado (pavimento e seleção) existe no `ContextoVistas`. | A1, A2 | C.14.2 |
| A4 | Marcadores das ocorrências do Verificar na planta e no 3D (3.3 item 12). | A1, A2 e o Verificar | PLANEJAMENTO 3.3 |
| A5 | Lançamento de elementos (Pilar, Viga, Laje, Abertura, Fundação, Reservatório, Muro, Eixos, Cargas pontual/distribuída, Combinações, Capturas, Verificar, Consistência, Conectividade). Hoje respondem "comando em construção". | Modelo de elementos e kernel geométrico (ADR) | B.2, C.11, C.14 |
| A6 | Inspector de elemento (ex.: "Viga V12" com grupos Geral, Seção, Material, Outros, unidade fora do campo, valores calculados em texto e "Aplicar" largo). O inspector genérico existe, mas só o nó do projeto tem propriedades. | A5 | B.6 |
| A7 | Escopo "elemento" dos critérios na tela (existe no domínio). | A5 | C.7 |
| A8 | Ribbon de Análise do Conceito A (Gerar modelo, Atualizar, Parâmetros, Conectividade, Vínculos, Diafragmas, Offsets, Processar, Log) e o painel inferior "Consistência do modelo" em tabela Tipo / Categoria / Descrição. | ADR do solver e modelo analítico | B.2 |
| A9 | Ações e combinações: elevação com as setas de vento por nível, casos WX+/WY+ e tabela de casos × combinações com caixas de marcar; inspector "Ação de vento". O editor de vento existe (C.12), mas sem a elevação e sem casos de carga. | Modelo de ações e combinações (ainda sem item) | C.12.2 |
| A10 | Estado do modelo na barra de estado como no Conceito A ("Modelo alterado • análise pendente", com ícone âmbar) e o painel Processamento com execuções. Hoje só há "Dados do projeto completos/incompletos". | Análise (A8) | B.2 |
| A11 | "Por quê?" em todo valor calculado (3.3 item 11). Hoje a origem aparece em coluna ou texto, sem o comando. | Memória de cálculo (PLANEJAMENTO 7.3) | — |
| A12 | Resultados, armaduras/IFC e plantas/pranchas (`estructo-resultados-…-v02`, `estructo-armaduras-ifc-v01`, `estructo-plantas-pranchas-…-v01`): nenhuma tela existe. | Gates posteriores (solver, detalhamento, DWG/IFC) | — |
| A13 | Abas de vista com botão de fechar (×) e vistas múltiplas (cortes, elevações). Retirado de propósito até haver vistas reais. | A1, A2 | Revisão do lote B |
| A14 | Arquivo de projeto definitivo. O atual é o JSON **provisório**, identificado como tal. | ADR de persistência (G01) | C.1 |

## 2. Melhoria visual

| # | Pendência | Onde | Origem |
|---|---|---|---|
| V1 | Barra de título: no Conceito A a faixa azul-marinho É a barra de título (logotipo, obra, ambiente e os botões minimizar/maximizar/fechar). Hoje a barra nativa do Windows fica acima da faixa. | Janela principal | B.2 |
| V2 | Comandos grandes do ribbon sem a seta de menu (▼) do Conceito A (Pilar ▼, Viga ▼, Laje ▼, Abertura ▼, Eixos ▼, Cargas ▼, Capturas ▼, Verificar ▼). Os menus dependem das variantes de cada comando (A5). | Ribbon Modelagem | B.2 / [D.3] |
| V3 | Grupo "Capturas" do ribbon: no Conceito A tem Ponto, Extremidade, Interseção, Perpendicular empilhados; hoje é um botão só (as caixas ficam na barra de estado). | Ribbon Modelagem | [D.3] |
| V4 | Abas Vigas, Pilares, Lajes, Fundações, Protensão, Análise e BIM com um grupo só e poucos comandos. | Ribbon | B.2 |
| V5 | Ícones próprios mais simples que os do Conceito A (pilar e viga isométricos, etc.); ícones de reservatório e muro emprestados de outros comandos. | Ribbon, árvore | B.2, C.11 |
| V6 | Árvore: no Conceito A os pavimentos aparecem direto sob "Pavimentos" (Cobertura → Térreo, Fundações), com o pavimento ativo destacado em verde-claro. Hoje: Pavimentos → edifício → pavimento ×N (vários edifícios) e o pavimento ativo do Modelador não é destacado na árvore. Decidir se fica assim. | Painel Projeto | [D.3] |
| V7 | ~~Botão de fechar dos painéis invisível (`titlebar-close-icon: none` no tema).~~ **CORRIGIDO no D.3**: o tema usa os ícones da família própria (`fechar.svg` para fechar, `janela.svg` para destacar) no cabeçalho de todos os painéis; teste em `tests/test_correcoes_d3.py`, captura D3-64. Fica do Conceito A só o alfinete (fixar) no Propriedades. Os ícones saem claros na captura offscreen (janela inativa); conferir o contraste no Windows. | Painéis | [D.3] |
| V8 | Inspector estreito em 1366×768 (painel de 280 px): campos cortados ("Residencial Exemp…") e rolagem horizontal. (D3-16) | Inspector | [D.3] |
| V9 | Texto da árvore cortado no painel padrão de 240 px ("Durabilidade e incên…"). (D3-02) | Painel Projeto | [D.3] |
| V10 | Barra de estado: a mensagem temporária (ex.: "Lançar viga: comando em construção") é desenhada por cima do texto do estado e do rótulo "Comando:" (D3-18, D3-20). Confirmar no Windows; se repetir, mostrar a mensagem em lugar próprio. | Barra de estado | [D.3] |
| V11 | Resumo do assistente Novo projeto: a lista de pendências tem rolagem horizontal e corta o texto longo (aviso da ATP). (D3-24) | Assistente | [D.3] |
| V12 | Em 1366×768 a coluna Origem da tabela editável da redução fica cortada e a coluna da esquerda pede rolagem. (D3-47) | Redução de sobrecarga | C.13.2 |
| V13 | Colunas cortadas na aba Materiais e rolagem na aba Cobrimentos em 768 px; textos antigos "Durabilidade e incêndio" na janela do edifício. | Dados do edifício | C.9.2 |
| V14 | Setas do campo de vida útil mal desenhadas (QSpinBox sem estilo no tema); aba Gerais larga demais em 1920×1080. | Dados do edifício — Gerais | C.9.5 |
| V15 | Corte esquemático provisório, aguardando o desenho-modelo do Eng. Rodrigo (D-07). | Dados do edifício | C.9.2 |
| V16 | Terceira coluna do grupo "Por tipo de elemento" desalinhada; resumo da aba Critérios mostra "—" para tipos sem critérios. | Ribbon Critérios; Dados do edifício | C.10.2 |
| V17 | Origens longas cortadas nas colunas das tabelas (texto completo só na dica). | Materiais, critérios, durabilidade | C.6–C.8 |
| V18 | Marcador do ponto cobre a sigla da UF no mapa de isopletas. | Editor de vento — mapa | C.12.3b |
| V19 | Espaçamentos fixos fora dos tokens (`addSpacing(12)`) na janela de camadas CAD e na barra do mapa de isopletas. | Camadas CAD, mapa | D.2.2 / [D.3] |
| V20 | Aba de camadas diz "(sem tabela)" quando o arquivo não tem regra válida (deveria dizer que foi recusado). | Camadas CAD | D.2.2 |
| V21 | Prints antigos a refazer: C9/31 (seta "▶" no nível errado); D2/08 e D2/10 iguais. | `docs/capturas/` | C.9.4, D.2.2 |
| V22 | Capturas geradas no Linux (offscreen) sem a Segoe UI; a conferência final de tipografia, nitidez e escala 125/150 % é no Windows (TESTAR, seção 13). | Todas | B.1 |

## 3. Comportamento

| # | Pendência | Onde | Origem |
|---|---|---|---|
| C1 | ~~Pesquisa de comandos sem lista de sugestões; filtro do completador sem ignorar acento.~~ **CORRIGIDO no D.3**: o modelo da lista tem dono (`JanelaPrincipal.modelo_pesquisa`) e é preenchido a cada tecla pela mesma busca do Enter (`RegistroComandos.pesquisar`: sem acento, sem caixa, prefixo primeiro); escolher na lista executa uma vez só (o Enter com a lista aberta não repete o comando); lista com borda e item escolhido destacado pelo tema. Testes em `tests/test_correcoes_d3.py`; capturas D3-19 e D3-63 (antes: D3-62). | Barra superior | [D.3] (B.4) |
| C2 | ~~"Dados do projeto completos" e "Tudo certo para criar o projeto" com avisos listados.~~ **CORRIGIDO no D.3**: barra de estado diz "Dados do projeto completos, com N aviso(s) em Ocorrências" com ícone de aviso (e "Projeto incompleto • N pendência(s) e M aviso(s)" quando há os dois); o resumo do assistente ganhou a linha de situação com ícone + texto e não diz mais "Tudo certo" quando há aviso. Regra única em `janela_principal_util.situacao_dos_dados`. Testes em `tests/test_correcoes_d3.py`; capturas D3-65 e D3-66 (e D3-02, D3-24 regeradas). | Barra de estado, assistente | C.9.5 / [D.3] |
| C3 | Inspector: campos numéricos sempre no perfil padrão (TQS); não seguem o perfil de unidades do projeto (as janelas de materiais e seções já seguem). | Inspector | B.6 (ficou para D.1 e não entrou) |
| C4 | Caixas padrão do Qt em inglês (falta carregar a tradução `qtbase_pt_BR` no `app.py`); ex.: "Press shortcut" no editor de atalho (D3-49). | Todas as caixas padrão | D.1 / [D.3] |
| C5 | A pesquisa de comandos lista dois comandos para os mesmos critérios (aba Critérios e aba Reservatórios/Muros). | Pesquisa | C.11 |
| C6 | Teclas P/V/L (atalhos de `modelagem.pilar/viga/laje`) em ids diferentes dos de lançamento das abas e do Modelador; unificar quando houver lançamento real. | Atalhos | C.14 |
| C7 | OK da janela Dados do edifício não bloqueia com erro de validação; renomear um corpo desfaz a ligação das juntas. | Dados do edifício — Modelo | C.3, C.9 |
| C8 | Revisão do projeto sobe 3–4 vezes por OK da janela do edifício. | Dados do edifício | C.9 |
| C9 | Cota/altura inteira no arquivo vira pendência falsa; sugestão de cota de pavimento novo deveria vir do domínio; mensagem de altura negativa na Fundação a melhorar. | Dados do edifício — Pavimentos | C.9, C.9.4 |
| C10 | Ao abrir os critérios, não avisa quando a norma escolhida na janela do edifício difere da gravada. | Critérios | C.9 |
| C11 | Abrir arquivo com cota de referência descartada não marca o projeto como alterado (o arquivo mantém o campo até salvar). | Abrir projeto | C.9.6 |
| C12 | Avisos de origem do vento ficam na tela (deveriam vir da validação do domínio); não há como apagar o vento de um edifício; área de exposição só em m². | Editor de vento | C.12.2 |
| C13 | Importar um arquivo de isopletas recusado troca os avisos do arquivo em uso pelos do recusado. | Mapa de isopletas | C.12.3b |
| C14 | Aviso "Modelo… carregado" permanece depois de o usuário trocar as origens. | Redução de sobrecarga | C.13.2 |
| C15 | Reler ou reabrir um LAYERST que passou a ter linhas recusadas não avisa na barra de estado. | Camadas CAD | D.2.2 |
| C16 | Diálogo de fechar poderia dizer que a cópia aberta volta a ser oferecida; rever a validade da "presença" quando houver processamento longo na linha principal. | Recuperação automática | D.1 |
| C17 | Faixas de critérios permitem valor abaixo do padrão da norma sem aviso; sobrescritas órfãs ao excluir edifício/pavimento. | Critérios | C.6–C.8 |
| C18 | Idiomas além do português e tema escuro: "em construção" nas configurações. | Configurações — Geral | D.1 |
| C19 | Decisões adotadas como recomendação, aguardando o Eng. Rodrigo: F11 para o Modelador, entrar no Modelador maximiza, pavimento padrão = ocorrência mais baixa, fechar a janela 3D devolve à divisão (C.14); D-14 (configurações e camadas CAD). | Modelador, configurações | C.14, D.1, D.2.2 |

## O que já está igual ao Conceito A

Faixa azul-marinho com logotipo, "ESTRUCTO | obra | ambiente", salvar, desfazer/refazer e pesquisa;
ribbon claro com aba ativa em negrito e sublinhado verde-petróleo, comandos grandes e pequenos
empilhados em até 3 linhas, grupos nomeados com separador; painel Projeto com barra novo/abrir/salvar
e árvore com ícones; duas vistas lado a lado com aba e barra de ferramentas própria; inspector à
direita com grupos recolhíveis, unidade fora do campo e Aplicar/Cancelar; painel inferior com
Ocorrências por severidade (ícone + texto); barra de estado com estado do modelo, campo Comando,
X/Y/Z, unidades e Capturas (Ponto, Extrem., Interseção, Perpend., Ortog.); avisos âmbar para tudo
que é provisório ou não validado; estado sempre com ícone e texto. Diferenças aceitas por decisão: 13
abas (Critérios, Reservatórios e Muros de arrimo acrescentadas pelo Eng. Rodrigo); verde-petróleo do
botão principal escurecido para contraste 4,5:1 (B.1).

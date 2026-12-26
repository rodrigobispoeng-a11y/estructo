# Inventário dos critérios configuráveis

**13/11/2026 • Item P.8b do ROADMAP • PLANEJAMENTO 7.2 [v0.17] • Base: `estructo/criterios.py` do P.8a (39 critérios)**

## Resumo

- **Parte A, 148 valores configuráveis fora do catálogo:** Projeto e norma 11; Interface e aparência 31; Modelagem e análise 18; Elementos 26 (vigas 1, pilares 7, fundações 8, muros 7, escadas 3); Desenho e detalhamento 47; Layout e emissão 11; Preferências do usuário 4.
- **Parte A, onde estão:** 61 já se editam, ao menos em parte, numa janela, num arquivo próprio ou no próprio elemento; 87 são constantes só no código. Cinco repetem um valor que já tem lugar próprio (A10, A79, A81, A111, A113).
- **Parte B, 354 linhas de critérios do TQS:** Projeto e norma 14; Modelagem e análise 116 (modelagem 12, análise 104, das quais 12 de casos e combinações); Elementos 115 (vigas 33, protensão 7, pilares 31, lajes 11, fundações 24, muros 0, escadas 9); Desenho e detalhamento 71 (fôrmas 19, armações 43, desenho 9); Layout e emissão 15 (layout 1, plotagem 6, emissão 8); Interface, aparência e preferências 23 (14 de unidades).
- **Parte B, cobertura:** 29 arquivos do TQS lidos; todas as 136 folhas do gerenciador (`NGERCRIT.DAT`) e as 139 chaves do perfil NBR 6118:2023 estão citadas; 41 linhas já têm equivalente no catálogo (algumas só em parte); 6 arquivos posicionais (vigas, pilares, lajes, blocos, sapatas, formatos de folha) só se leem com print.
- **Pedido ao Eng. Rodrigo:** 9 prints (seção final; o último só se a licença tiver o módulo de vigas protendidas) e 4 decisões (escopos usuário e projeto, categoria Protensão, arquivos próprios como categoria, versão dos prints). O arquivo do VPRO não existe em `SUPORTE`.

## Como ler

A regra geral do Eng. Rodrigo de 13/11/2026 (PLANEJAMENTO 7.2, parágrafo [v0.17]) diz que todo valor com mais de uma
configuração possível, por norma ou por decisão do engenheiro, vira critério editável na Central de critérios. Este
inventário tem duas partes:

- **Parte A:** os valores configuráveis que já existem no código do Estructo e ainda não estão no `CATALOGO`. Cada linha
  tem um código (A01, A02...) para o P.8c e o P.8d citarem.
- **Parte B:** os critérios do TQS V22, lidos dos arquivos de padrão copiados para `/mnt/user-data/uploads/SUPORTE/`,
  organizados pelas categorias do Estructo, com o equivalente no catálogo quando existe.

Convenções das tabelas:

- **Grupo e categoria** são os de `GRUPOS` em `estructo/criterios.py`; cada seção é um grupo e cada subseção, uma
  categoria. Quando nenhuma categoria atual serve, a seção diz qual categoria nova se propõe.
- **Tipo** é um dos tipos do P.8a (número, escolha, sim/não, lista, texto, cor, fonte). "Arquivo próprio" marca os
  conjuntos que já vivem num arquivo do Estructo (`.LAYER`, `.ESTANOT`, `.DWGCFG`, JSON) e que o P.8d mostra como
  categoria sem mudar o arquivo de origem.
- **Escopo** usa os escopos de `ESCOPOS` (escritório, edifício, pavimento, elemento). Dois escopos que o catálogo ainda
  não tem aparecem marcados: **usuário\*** (preferência da máquina, hoje gravada em QSettings) e **projeto\*\*** (valor
  guardado no `Projeto`, acima do edifício). A falta desses dois escopos é um ponto de decisão (fim do documento).
- Arquivo:linha é relativo à raiz do repositório. As linhas foram conferidas em 13/11/2026 no ramo
  `claude/project-thread-2sxsfc`.
- Na Parte B, "L12" quer dizer a linha 12 do arquivo citado; "NGE" é o `NGE/NGERCRIT.DAT` (árvore do gerenciador de
  critérios, com o nó pai entre parênteses) e "NBR" é o perfil `NORMAS/NBR-6118-2023.DAT` (com o grupo). Os rótulos curtos
  podem coincidir com os do gerenciador do TQS (são nomes de ajuste); nenhum texto de ajuda do TQS nem de norma ABNT foi
  copiado. Os arquivos do TQS não entram no repositório.

---

# Parte A: o que já é configurável no Estructo e ainda não está no catálogo

## A.1 Projeto e norma › Gerais

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A01 | Edição da NBR 6118 do edifício | `estructo/modelo/__init__.py:74`, `:197` | NBR 6118:2023 + Emenda 2026 | escolha | edifício | Dados do edifício |
| A02 | fck de vigas e lajes | `estructo/modelo/__init__.py:200` (classes em `:69`) | 30 MPa | escolha | edifício, pavimento (`Pavimento.fck`) | Dados do edifício |
| A03 | fck de pilares | `estructo/modelo/__init__.py:201` | 30 MPa | escolha | edifício, pavimento | Dados do edifício |
| A04 | fck de fundações | `estructo/modelo/__init__.py:202` | 30 MPa | escolha | edifício, elemento (bloco e muro têm `fck` próprio) | Dados do edifício; propriedades do elemento |
| A05 | Classe de agressividade ambiental | `estructo/modelo/__init__.py:204`, `:422` | II | escolha | edifício (e região de durabilidade) | Durabilidade e incêndio |
| A06 | Controle rigoroso de execução (Δc) | `estructo/modelo/__init__.py:205`, `:423` | não | sim/não | edifício | Durabilidade e incêndio |
| A07 | Cobrimento nominal por tipo de elemento (tabela 7.2 como padrão; substituição com justificativa) | `estructo/normas/durabilidade_6118.py:30-41`; `estructo/modelo/__init__.py:206`; por elemento em `estructo/modelo/elementos.py:141`, `:194`, `:328` e `estructo/modelo/muros.py:88` | CAA II: laje 25, viga e pilar 30, solo 30 mm | número (um por elemento) | edifício, elemento | Durabilidade e incêndio; propriedades do elemento |
| A08 | Aço padrão das armaduras passivas | `estructo/modelo/blocos.py:18`; `estructo/aplicacoes/sapata.py:135`; `estructo/aplicacoes/alavanca.py:66`; `estructo/aplicacoes/muro.py:63` | CA-50 (50A) | escolha | escritório, edifício, elemento | Janelas Sapata e Alavanca (por peça); bloco e muro não |
| A09 | Linha da tabela de cobrimentos usada no bloco | `estructo/modelo/blocos.py:19` | em contato com o solo | escolha | escritório | Não |
| A10 | Peso específico do concreto armado em cópias soltas | `estructo/fundacoes/blocos/contrato.py:22`; `estructo/normas/materiais_6118.py:35` | 25 kN/m³ | número | escritório, edifício | Não; deve ler `peso_especifico_concreto_armado` do catálogo |
| A11 | Funcionalidades ligadas em projeto novo | `estructo/funcionalidades.py:34` | incêndio | lista | escritório | Funcionalidades do projeto (por projeto; o padrão de projeto novo não) |

## A.2 Interface e aparência › Interface

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A12 | Idioma | `estructo_ui/preferencias.py:31` | pt-BR | escolha | usuário\* | Configurações do Estructo |
| A13 | Pastas de projetos e de bibliotecas | `estructo_ui/preferencias.py:33-34` | vazias | texto | usuário\* | Configurações do Estructo |
| A14 | Recuperação automática: liga, intervalo e pasta | `estructo_ui/preferencias.py:35-37` | sim; 5 min; pasta do usuário | sim/não, escolha, texto | usuário\* | Configurações do Estructo |
| A15 | Salvamento automático: liga, intervalo e versões guardadas | `estructo_ui/preferencias.py:40-42` | sim; 10 min; 5 | sim/não, escolha, escolha | usuário\* | Configurações do Estructo |
| A16 | Servidor MCP ao abrir e nível inicial da sessão | `estructo_ui/preferencias.py:44-45` | não; Proposta | sim/não, escolha | usuário\* | Configurações do Estructo |
| A17 | Atalhos de teclado e abreviaturas de comando | `estructo_ui/comandos.py:46`, `:65` | tabela de fábrica | lista | usuário\* | Configurações (atalhos); abreviaturas não |
| A18 | Capturas (snaps) ligadas por padrão | `estructo_ui/janela_principal.py:81`; `estructo_ui/planta/vista.py:90`; `estructo_ui/desenho2d/documento_vista.py:35` | Extremidade, Inserção, Centro, Centro geométrico, Quadrante, Nó, Interseção (a planta soma No eixo) | lista | usuário\* | Barra de capturas, só na sessão |
| A19 | Raio de captura, raio de clique e arrasto mínimo | `estructo_ui/desenho2d/captura.py:19`; `estructo_ui/desenho2d/selecao.py:20-21` | 10 px; 5 px; 3 px | número | usuário\* | Não |
| A20 | Ímã da viga no pilar e alcance do canto do pilar | `estructo_ui/planta/vista.py:93-94` | 14 px; 8 px | número | usuário\* | Não |
| A21 | Tamanho do grip | `estructo_ui/desenho2d/grips.py:18` | 9 px | número | usuário\* | Não |
| A22 | Linhas da dica na barra de comando | `estructo_ui/janela_principal.py:83` | 3 | número | usuário\* | Não |
| A23 | Etapa aberta ao iniciar | `estructo_ui/janela_principal.py:166` | Modelo | escolha | usuário\* | Não |
| A24 | Arranjo inicial das janelas do modelador | `estructo/vistas.py:12` | Planta e 3D | escolha | usuário\* | Muda na sessão; o padrão não |
| A25 | Edifícios recentes guardados | `estructo_ui/recentes.py:23` | 24 | número | usuário\* | Não |
| A26 | Resultados por grupo na busca | `estructo_ui/busca.py:17` | 8 | número | usuário\* | Não |
| A27 | Atraso para abrir e fechar ao passar o mouse | `estructo_ui/expandir_ao_passar.py:14-15` | 350 ms; 450 ms | número | usuário\* | Não |
| A28 | Tamanho da miniatura no navegador | `estructo_ui/navegador.py:70` | 72 px | número | usuário\* | Não |
| A29 | Unidades de apresentação: perfil, unidade por grandeza e casas decimais | `estructo/unidades.py:60-88`; `estructo/modelo/__init__.py:449-452` | perfil TQS; 14 grandezas | arquivo próprio (escolha e número por grandeza) | projeto\*\* | Unidades do projeto |

## A.3 Interface e aparência › Aparência

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A30 | Tema da interface | `estructo_ui/preferencias.py:32`; `estructo_ui/tema/__init__.py:91` | claro | escolha | usuário\* | Configurações (só o claro existe) |
| A31 | Cores do tema (cerca de 40 tokens: barra de título, painéis, texto, principal, seleção, aviso, erro) | `estructo_ui/tema/__init__.py:14-56` | `#122E4E`, `#1E7F78`, `#0BC8AF`... | cor | escritório | Não |
| A32 | Fonte e tamanhos da interface | `estructo_ui/tema/__init__.py:61-64` | Segoe UI; 9, 11 e 10 pt | fonte, número | usuário\* | Não |
| A33 | Fundo escuro nas vistas e as duas cores de fundo | `estructo_ui/preferencias.py:38`; `estructo_ui/desenho2d/vista.py:40`; `estructo_ui/tema/__init__.py:21-22` | não; `#FFFFFF` e `#15191E` | sim/não, cor | usuário\* | Configurações (liga); cores não |
| A34 | Cores de seleção e de objeto travado no editor de desenho | `estructo_ui/desenho2d/documento_vista.py:29-30` | `#2F80ED`; `#9AA3AB` | cor | usuário\* | Não |
| A35 | Brilho do pilar e do título sob o mouse; pilar que nasce | `estructo_ui/planta/vista.py:138-142`, `:153` | ciano `#00E5FF`, transparência 90 e 150; branco | cor, número | usuário\* | Não |
| A36 | Modelos de vista (fundo, detalhe, elementos visíveis, nomes, seções, cotas, notas, hachuras) | `estructo/vistas.py:43-51` | Modelagem, Fôrmas e Verificação | arquivo próprio | projeto\*\* | Modelos de vista |
| A37 | Parâmetros de visualização da planta (33 itens em 4 abas; Predefinido 1 e 2; padrão do usuário) | `estructo/desenho/parametros_visualizacao.py:17-65` | conforme o estado da vista | sim/não por item | usuário\* | Parâmetros de visualização |
| A38 | Esquema de plotagem nos estados modelador e verificação: nível (cor), hachura, transparência, padrão de hachura, estilo e espessura em px de cada parte | `estructo/desenho/dados/esquema-plotagem-padrao.LAYER:5-1594`; `estructo/desenho/esquema_plotagem.py:91-99` | 59 partes de 21 objetos, 2 estados, 7 propriedades | arquivo próprio (`.LAYER`) | escritório, edifício (`Edificio.esquema_plotagem`) | Esquema de plotagem |
| A39 | Estilo 3D: cor e opacidade por tipo, fundo, perfis prontos | `estructo/estilo3d.py:17`, `:32-42`, `:94-97`, `:140-149` | Pilar, Viga e Laje em cinza quente; opacidade 1; fundo automático | cor, número, escolha | projeto\*\* | Estilos de visualização |
| A40 | Estilo da seção cortada no 3D | `estructo/estilo3d.py:68-73` | cinza 0,62; Diagonal; 5 cm; contorno ligado | cor, escolha, número, sim/não | projeto\*\* | Estilos de visualização |
| A41 | Opacidade do botão Transparência | `estructo/cena3d.py:118` | 0,35 | número | usuário\* | Não |
| A42 | Cores do visualizador de blocos (bloco, pilar, estaca, carga, reação; compressão, tração, neutro) | `estructo_ui/blocos/vista3d_bloco.py:17-21`; `estructo/fundacoes/blocos/vista.py:25-27` | cinzas; vermelho e azul | cor | escritório | Não |

## A.4 Modelagem e análise › Modelagem

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A43 | Seção de pilar novo | `estructo/modelo/elementos.py:90-91` | 20 × 40 cm | número (2) | escritório, edifício | Não (muda no lançamento; o padrão não) |
| A44 | Seção de viga nova | `estructo/modelo/elementos.py:169-170` | 14 × 40 cm | número (2) | escritório, edifício | Não |
| A45 | Espessura de laje nova | `estructo/modelo/elementos.py:248` | 10 cm | número | escritório, edifício | Não |
| A46 | Pavimento Fundação criado com o edifício: cota e altura | `estructo/modelo/__init__.py:38` | −1,0 m; 1,0 m | número (2) | escritório | Não |
| A47 | Altura do sólido de volumetria novo | `estructo/modelo/volumetria.py:259` | 1,0 m | número | escritório | Não |
| A48 | Padrão de títulos: prefixo, sufixo, dígitos, número inicial, nota | `estructo/modelo/titulos.py:15`, `:22-27` | P, V, L, F; 1 dígito; início 1 | texto, número | projeto\*\* | Padrão de títulos dos elementos |
| A49 | Tolerância de alinhamento na numeração automática | `estructo/modelo/numeracao.py:29` | 0,10 m | número | escritório, edifício | Não (D-35) |
| A50 | Ligação automática viga com viga: folga além da meia largura e ângulo mínimo | `estructo/geometria/ligacao_vigas.py:16-17` | 0,20 m; 75° | número (2) | escritório, edifício | Não (D-43) |
| A51 | Alcance da ponta da viga até o apoio; distância que ainda conta como apoiada no pilar | `estructo/planta.py:334-335` | 1,0 m; 0,05 m | número (2) | escritório, edifício | Não |
| A52 | Folga em que o lado da laje ainda conta como apoiado na viga | `estructo/modelo/contorno_lajes.py:34` | 0,02 m | número | escritório, edifício | Não (parecido com `grelha_folga_laje_viga`) |

## A.5 Modelagem e análise › Análise

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A53 | Modelo estrutural do edifício | `estructo/modelo/__init__.py:196` | IV | escolha (IV, VI) | edifício | Dados do edifício |
| A54 | Molas padrão de apoio na base do pórtico | `estructo/analitico/portico.py:44` | 50 000 (unidade do TQS) | número | escritório, edifício | Não |
| A55 | Lance do pilar fictício abaixo da planta em que o pilar nasce, na grelha | `estructo/analitico/grelha.py:50` | 1,0 m | número | escritório, edifício | Não (D-183) |
| A56 | Alcance do apoio elástico da laje no pilar, em espessuras da laje | `estructo/analitico/grelha.py:52` | 1,5 | número | escritório, edifício, pavimento | Não (D-186) |
| A57 | Pedaço máximo da carga linear sobre a laje na grelha | `estructo/analitico/cargas.py:43` | 0,05 m | número | escritório, edifício | Não |
| A58 | Excentricidade padrão do vento | `estructo/modelo/vento.py:34` | 15 % | número | edifício | Aba Vento |
| A59 | Ângulos padrão dos casos de vento | `estructo/modelo/vento.py:35` | 90°, 270°, 0°, 180° | lista | edifício | Aba Vento |
| A60 | ψ0, ψ1 e ψ2 padrão por natureza de ação nos blocos | `estructo/fundacoes/blocos/cargas.py:41` | variável 0,5; 0,4; 0,3. Vento 0,6; 0,3; 0 | lista | edifício | Não (deveria vir dos casos e combinações) |

## A.6 Elementos

### Vigas

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A61 | Dimensões do furo em viga novo | `estructo/modelo/elementos.py:542-543` | 20 × 20 cm | número (2) | escritório | Não (muda no furo) |

O detalhamento de vigas ainda não existe; os demais valores de vigas estão no catálogo (torção, seção T, flecha).

### Pilares

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A62 | Esbeltez-limite dos processos aproximados | `estructo/pilares/pilar_padrao.py:13` | 90 | número | escritório, edifício | Não |
| A63 | Esbeltez-limite do método acoplado | `estructo/pilares/pilar_padrao.py:152` | 140 | número | escritório, edifício | Não |
| A64 | Caso d do αb: só o extremo maior ou qualquer extremo abaixo do mínimo | `estructo/pilares/esbeltez.py:45-46`, `:50` | maior extremo | escolha | escritório, edifício | Não (D-227) |
| A65 | M1d,mín altera MB, como no TQS | `estructo/pilares/esbeltez.py:50` | não | sim/não | escritório, edifício | Não |
| A66 | Método padrão da flexão composta oblíqua | `estructo/pilares/obliqua.py:34-38`, `:92` | κ iterativo | escolha | escritório, edifício, elemento | Não |
| A67 | γf da combinação quase permanente na fluência | `estructo/pilares/fluencia.py:24` | 1,4 | número | escritório, edifício | Não (D-229) |
| A68 | Padrões da verificação de arranjo: Dmáx do agregado, cobrimento, Ø do estribo | `estructo/pilares/verificacao.py:80-81` | 19 mm; 0,03 m; 5 mm | número (3) | edifício, elemento | Não (deveriam vir do edifício) |

### Lajes

Nenhum valor solto além da espessura padrão (A45) e dos critérios de grelha, que já estão no catálogo.

### Fundações

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A69 | Altura de bloco novo | `estructo/modelo/elementos.py:321` | 0,60 m | número | escritório | Não |
| A70 | Cobrimento padrão da sapata isolada | `estructo/aplicacoes/sapata.py:134` | 0,04 m | número | escritório, elemento | Janela Sapata (por sapata) |
| A71 | Lastro de concreto magro sob a sapata, no desenho, e o máximo | `estructo/aplicacoes/sapata_desenho.py:50`, `:613` | 0,05 m; 0,50 m | número | escritório, elemento | Janela Sapata |
| A72 | Viga de equilíbrio: Ø das barras de topo e fundo, da costura e dos estribos; ramos | `estructo/aplicacoes/alavanca.py:42`, `:68`, `:73-74` | 16; 10; 8 mm; 2 ramos | número | escritório, elemento | Janela Alavanca |
| A73 | fck e cobrimento padrão do contrato de blocos | `estructo/fundacoes/blocos/contrato.py:107`, `:109` | 25 MPa; 0,05 m | número | edifício (deviam vir dele) | Não |
| A74 | Armadura de pele de blocos: consumo de cimento, abertura de fissura, Ø | `estructo/fundacoes/blocos/complementares.py:37-39` | 400 kg/m³; 0,2 mm; 10 mm | número | escritório, edifício, elemento | Não (D-241) |
| A75 | Pele por retração térmica: relação h2/h1 da fôrma, tipo de cimento, restrição, armadura construtiva | `estructo/fundacoes/blocos/pele.py:23-27` | 0,365; 0,25; 0,5; 2 cm²/m | número, escolha | escritório | Não |
| A76 | Espaçamento mínimo entre estacas que gera aviso; folga do eixo da estaca à borda | `estructo/fundacoes/blocos/geotecnia.py:25-26` | 3,0 D; 0,15 m além de D/2 | número (2) | escritório, edifício | Não |

### Muros

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A77 | Geometria do muro novo (H, t no topo, t na base, h, B, a, dente) | `estructo/modelo/muros.py:76-86` | 3,0; 0,20; 0,20; 0,30; 2,0; 0,30 m; dente 0,30 × 0,30 | número | escritório | Por muro; o padrão não |
| A78 | Arranjo padrão das armaduras do muro | `estructo/modelo/muros.py:52-58` | aterro Ø10 c/15; livre Ø8 c/20; base Ø10 c/15; distribuição Ø6,3 c/20; emenda contínua | número, escolha | escritório | Por muro; o padrão não |
| A79 | Bitolas do muro | `estructo/modelo/muros.py:32` | 5,0 a 40 mm | lista | escritório | Não (repete `bitolas_disponiveis`) |
| A80 | Cobrimentos do detalhamento (solo e face livre) e fck | `estructo/aplicacoes/muro.py:60-62`; `estructo/modelo/muros.py:87-88` | sem padrão próprio; vazio usa o do edifício | número | edifício, elemento | Por muro (fck e cobrimento); o detalhamento ainda não lê (P.8c) |
| A81 | γc e γs do detalhamento | `estructo/aplicacoes/muro.py:64-65` | 1,4; 1,15 (cópia) | número | escritório, edifício | Não (deve ler `gama_c` e `gama_s`) |
| A82 | α0t das emendas por traspasse | `estructo/aplicacoes/muro.py:41` | 2,0 (todas na mesma seção, conservador) | número | escritório, elemento | Não |
| A83 | Faces tracionadas padrão da base | `estructo/aplicacoes/muro.py:51` | ponta embaixo, talão em cima | lista | elemento | Não |

### Escadas

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A84 | Escada nova: largura, espessura, espelho, piso | `estructo/modelo/elementos.py:285-288` | 1,20; 0,10; 0,175; 0,28 m | número (4) | escritório | Não (muda na escada) |
| A85 | Espelho de partida no lançamento por dois cliques | `estructo/modelo/escadas.py:146` | 0,175 m | número | escritório | Não |
| A86 | Espessura mínima da escada plissada | `estructo/modelo/elementos.py:57` | 0,12 m | número | escritório | Não (D-116) |

## A.7 Desenho e detalhamento › Formas

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A87 | Escala padrão da vista da planta e escalas oferecidas | `estructo/planta.py:1046-1047` | 1:50; de 1:20 a 1:1000 | escolha, lista | escritório, edifício | Não |
| A88 | Alturas de texto da planta: título, dimensão, nível, cota, eixo, furo | `estructo/planta.py:1079` | 3,2; 2,4; 2,5; 2,0; 4,0; 2,0 mm | número (6) | escritório, edifício | Não |
| A89 | Eixos de locação: altura do texto, raio da bolha, tipo de linha, espessura, cor | `estructo/estilo_planta.py:29-33` | 3,0 mm; 4,0 mm; traço-ponto; 0,18 mm; cor do tema | número, escolha, cor | projeto\*\* | Estilos da planta |
| A90 | Estilo de cota (16 valores: altura, fonte, negrito, itálico, cores, espessura, símbolo e tamanho, afastamentos, unidade, precisões, símbolo de arco) | `estructo/estilo_planta.py:36-51` | 2,0 mm; Romans; tick 1,5 mm; cm; 0 casas | número, fonte, sim/não, cor, escolha | projeto\*\* | Estilo de cota |
| A91 | Marca de nível automática da laje: distância abaixo do título e folga do círculo | `estructo/planta.py:1052`, `:1055` | 9,0 mm; 6,0 mm | número (2) | escritório, edifício | Não |
| A92 | Linha de chamada do título afastado: distância mínima e seta | `estructo/planta.py:546-547` | 5,0 mm; 1,5 mm | número (2) | escritório, edifício | Não |
| A93 | Recuo do título da viga em relação ao início e à face | `estructo/planta.py:612`; `estructo_ui/planta/vista.py:137` | 0,15 m; 1,0 unidade de anotação | número (2) | escritório, edifício | Não |
| A94 | Símbolo de apoio, ponto fixo do pilar e símbolo de corte | `estructo_ui/planta/vista.py:143`, `:272`, `:295` | 3,5; 4,0 mm; tabela do símbolo de corte | número | escritório | Não |
| A95 | Espaçamento da hachura do pilar que continua | `estructo_ui/planta/vista.py:154` | 0,07 m no modelo | número | escritório, edifício | Não |
| A96 | Corte rebatido: trecho de laje além da viga e trecho de pilar | `estructo/corte_rebatido.py:27`, `:231` | 0,50 m; 0,60 m | número (2) | escritório, edifício | Não (D-33, D-39) |
| A97 | Anotações da planta: altura do texto, largura da nota, fonte, borda, espessura da borda | `estructo/modelo/elementos.py:482-493` | 2,5 mm; 50 mm; OpenGost Type A TT; contínua; 0,25 mm | número, fonte, escolha | edifício, elemento | Por objeto e em Estilos de anotação |
| A98 | Título da planta: altura do título e da escala | `estructo/modelo/elementos.py:466` | 8,0 mm; 4,0 mm | número (2) | edifício | Estilos de anotação (tipo Título) |
| A99 | Estilos de anotação (Tag, Chamada, Nota, Título): cor, terminação, forma da tag, margem, cor de fundo e opacidade da nota | `estructo/desenho/estilos_anotacao.py:53-67` | Padrão do programa | arquivo próprio (`.ESTANOT`) | edifício | Estilos de anotação |
| A100 | Medidas dos símbolos de anotação (nível, inclinação, nuvem, chamada), folga e cor do texto da nota | `estructo_ui/desenho2d/anotacoes.py:27-40` | em mm de papel; `#1E2633` | número, cor | escritório | Não |
| A101 | Altura do número da revisão na nuvem | `estructo_ui/janela_principal.py:152` | 5,0 mm | número | escritório | Não |
| A102 | Prefixos dos objetos de desenho da planta | `estructo_ui/janela_principal.py:153` | T, N, I, NT, TP, R... | texto | escritório | Não |
| A103 | Escala e categorias padrão do detalhe típico | `estructo/desenho/detalhes_tipicos.py:37-38` | 1:20; Vigas, Pilares, Lajes, Fundações, Escadas, Gerais | escolha, lista | escritório | Não |

## A.8 Desenho e detalhamento › Armações

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A104 | Catálogo de armação: 20 categorias com cor ACI, tipo de linha e níveis TQS | `estructo/desenho/dados/armacao-padrao.json:4-199` | conforme `PADRAO-DESENHO-ARMACAO` | arquivo próprio (JSON) | escritório, edifício | Só pelo arquivo |
| A105 | Tipos de linha do desenho de armação | `estructo/desenho/dados/armacao-padrao.json:200-243` | tracejada, pontilhada, eixo, eixo duplo (mm de papel) | arquivo próprio | escritório | Só pelo arquivo |
| A106 | Alturas de texto do desenho de armação (8 estilos) | `estructo/desenho/dados/armacao-padrao.json:244-285` | corrente 2,0; faixa 1,7; barras na seção 1,8; apoio 2,5; título de corte 3,4; título 6,8; multiplicador 4,0; prancha 8,0 mm | número (8) | escritório, edifício | Só pelo arquivo (o P.8c traz ao catálogo) |
| A107 | Desenho do ferro: marcador da faixa, afastamento do texto, seta, fonte | `estructo/desenho/ferro_desenho.py:207-210` | 0,75; 1,0; 1,2 mm; Romans | número, fonte | escritório, edifício | Não |
| A108 | Nível das cotas e da faixa no editor de detalhe | `estructo_ui/desenho2d/documento_vista.py:105` | 221 | número | escritório | Não |
| A109 | Tabela de ferros e resumo: colunas, larguras, alturas de linha e de cabeçalho, folga | `estructo/desenho/relacao_ferros.py:28-34` | 6 e 4 colunas; 5,0 e 6,0 mm | lista, número | escritório | Não |
| A110 | Tabela no formato da família: larguras, linha, texto, unidade | `estructo/desenho/relacao_ferros.py:215-219` | 3,4; 2,0; 1,6 mm | lista, número | escritório | Não |
| A111 | Bitolas por tipo de aço | `estructo/desenho/ferros.py:16-19` | CA-50 de 6,3 a 40; CA-60 de 2,4 a 10 mm | lista | escritório | Não (repete `bitolas_disponiveis`) |
| A112 | Tipos de aço oferecidos | `estructo/desenho/ferros.py:14` | 50A, 60A | lista | escritório | Não |
| A113 | Perdas no peso do resumo (cópia) | `estructo/desenho/ferros.py:145` | 7,5 % | número | edifício | Critérios de pranchas guarda o mesmo valor; a constante deveria ler de lá |
| A114 | Comprimento da barra comercial | `estructo/aplicacoes/sapata.py:35`; `estructo/aplicacoes/muro.py:37`; `estructo/desenho/distribuicao.py:14` | 12 m | número | escritório | Não |
| A115 | Ponta reta dos ganchos e do estribo, em Ø e mínimo em cm | `estructo/aplicacoes/sapata.py:36-38`; `estructo/aplicacoes/muro.py:38` | 90°: 8 Ø; 45°: 4 Ø; estribo 5 Ø e 5 cm | número | escritório | Não (mínimo de norma; o escritório pode adotar maior) |
| A116 | Diâmetro do pino de dobra por aço e bitola, no gancho e no estribo | `estructo/desenho/barra.py:25-26`; `estructo/aplicacoes/muro.py:40` | CA-50: 5 Ø e 8 Ø; CA-60: 6 Ø | lista | escritório | Não |
| A117 | Ângulos de gancho oferecidos | `estructo/desenho/tipos_ferro.py:16` | 90°, 135°, 180° | lista | escritório | Não |
| A118 | Colisão: dimensão máxima do agregado graúdo | `estructo/colisao/ocorrencias.py:107` | 19 mm | número | edifício | Não (D-151) |
| A119 | Colisão: diâmetro da agulha do vibrador | `estructo/colisao/ocorrencias.py:252` | 45 mm | número | escritório, edifício | Não (D-152 já o trata como critério) |
| A120 | Colisão: fator do envoltório da barra nervurada | `estructo/colisao/barra3d.py:20` | 1,15 | número | escritório | Não (D-150) |
| A121 | Colisão: cobrimento padrão do hospedeiro | `estructo/colisao/hospedeiro.py:85` | 0,025 m | número | edifício (devia vir dele) | Não |
| A122 | Desenho da sapata: níveis por conteúdo | `estructo/aplicacoes/sapata_desenho.py:40-47` | forma 253, pilar 254, barras 239... | lista | escritório | Não |
| A123 | Desenho da sapata: alturas de texto | `estructo/aplicacoes/sapata_desenho.py:52-59` | 2,0; 2,5; 4,8; 2,8; 2,4 mm | número | escritório | Não |
| A124 | Desenho da sapata: cor do pilar e passo das linhas do magro | `estructo/aplicacoes/sapata_desenho.py:48-49` | `#808080`; 1,2 mm | cor, número | escritório | Não |
| A125 | Escala automática da sapata e escalas aceitas | `estructo/aplicacoes/sapata_desenho.py:51`, `:612` | 1:25 até 2,0 m, acima 1:50; 1:20, 1:25, 1:50 | número, lista | escritório, elemento | Janela Sapata (escala por sapata) |
| A126 | Escala padrão da viga de equilíbrio e escalas aceitas | `estructo/aplicacoes/alavanca_desenho.py:39-40` | 1:25; 1:25 ou 1:50 | escolha | escritório, elemento | Janela Alavanca |

## A.9 Desenho e detalhamento › Desenho

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A127 | Fontes de desenho oferecidas e a TrueType que desenha cada SHX na tela | `estructo/modelo/elementos.py:424-440` | 14 SHX, 4 GOST, 6 TrueType | lista | escritório | Não |
| A128 | Fonte padrão dos textos e das cotas | `estructo/modelo/elementos.py:438-439` | OpenGost Type A TT; Romans | fonte | escritório, edifício | Em parte (Estilo de cota; Estilos de anotação) |
| A129 | Traço e espaço de cada tipo de linha da planta, em mm de papel | `estructo/desenho/esquema_plotagem.py:35-39` | tracejada 3 e 1,5... | lista | escritório | Não |
| A130 | Traços definidos em outros pontos (eixo da planta; borda de nota e tag) | `estructo_ui/planta/vista.py:86`; `estructo_ui/desenho2d/anotacoes.py:35` | eixo 6, 1,5, 0,5, 1,5; borda tracejada 8 e 4 | lista | escritório | Não (três definições a unificar) |
| A131 | Padrões de hachura oferecidos | `estructo/desenho/esquema_plotagem.py:40`; `estructo/modelo/elementos.py:417` | 8 padrões | lista | escritório | Não |
| A132 | Tabelas de camadas do escritório (LAYERST) por tipo de desenho | `estructo_ui/preferencias.py:97-117`; `estructo/desenho/camadas.py:20-67` | vazias (arquivo do escritório) | arquivo próprio | usuário\* | Camadas para exportação CAD |
| A133 | Nível de objeto novo no editor de desenho | `estructo/desenho/documento.py:47` | 1 | número | escritório | Não |

## A.10 Layout e emissão › Layout

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A134 | Formato da folha | `estructo/modelo/pranchas.py:30`; `estructo/modelo/emissao.py:15` | A1 (A0 a A4) | escolha | projeto\*\* | Critérios de distribuição de pranchas |
| A135 | Carimbo: largura, altura e campo "Peças detalhadas" | `estructo/modelo/pranchas.py:34-36` | 180; 120; 160 mm | número (3) | projeto\*\* | Critérios de distribuição de pranchas |
| A136 | Margens | `estructo/modelo/pranchas.py:37-38` | 25 mm (encadernação); 10 mm | número (2) | projeto\*\* | Critérios de distribuição de pranchas |
| A137 | Espaço livre entre detalhes | `estructo/modelo/pranchas.py:39-40` | 20 mm; 20 mm | número (2) | projeto\*\* | Critérios de distribuição de pranchas |
| A138 | Caderno: liga, formato, redução de escala, ordenação | `estructo/modelo/pranchas.py:42-45` | não; A3; não; manter a sequência | sim/não, escolha | projeto\*\* | Critérios de distribuição de pranchas |
| A139 | Folga que separa detalhes ao separar uma folha | `estructo/desenho/separar_folha.py:18` | 0,5 m do objeto | número | escritório | Não |

## A.11 Layout e emissão › Plotagem

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A140 | Esquema de plotagem no estado fôrmas e conversão nível para pena impressa (cor e espessura) | `estructo/desenho/dados/esquema-plotagem-padrao.LAYER:5-1594` (estado fôrmas) e `:1595` em diante | 255 níveis | arquivo próprio (`.LAYER`) | escritório, edifício | Esquema de plotagem |
| A141 | Layers do arquivo CAD por parte: nome, cor, tipo de linha, espessura | `estructo/desenho/config_dwg.py:29-48` | layer 0, cor 7, CONTINUOUS, 0,18 mm | arquivo próprio (`.DWGCFG`) | edifício | Configuração do DWG |
| A142 | Estilo de texto do DXF | `estructo/desenho/dxf_documento.py:36-37` | Romans, `romans.shx` | fonte | escritório | Não |

Observação sobre A141: pela decisão de 13/11/2026 a emissão gera só DXF e PDF. A configuração continua valendo para as
layers do DXF; o nome da janela pode mudar no P.8d. A tabela de penas antiga (`estructo/desenho/dados/penas-plotagem-padrao.json`
e `estructo/desenho/penas.py:15-18`) foi substituída pelo esquema (D-64), só o próprio módulo a usa e não deve migrar.

## A.12 Layout e emissão › Emissão

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A143 | Relação do aço: tipo, número inicial, comprimento total, por elemento, por prancha | `estructo/modelo/pranchas.py:47-51` | completa; N1; sim; não; sim | escolha, número, sim/não | projeto\*\* | Critérios de distribuição de pranchas |
| A144 | Resumo do aço: apresentação, acréscimo de peso, só resumo, comprimento unitário, curvatura, acréscimo da protensão | `estructo/modelo/pranchas.py:53-58` | por bitola; 7,5 %; não; não; sim; 0 % | escolha, número, sim/não | projeto\*\* | Critérios de distribuição de pranchas |

## A.13 Preferências do usuário

| Id | O que é | Onde | Valor atual | Tipo | Escopo | Já editável em |
|---|---|---|---|---|---|---|
| A145 | Perfil de unidades de projeto novo | `estructo_ui/preferencias.py:30` | TQS | escolha | usuário\* | Configurações do Estructo |
| A146 | Biblioteca de cargas do escritório | `estructo_ui/preferencias.py:122-139` | arquivo do escritório | arquivo próprio | usuário\* | Tabela de cargas |
| A147 | Template de edifício | `estructo/modelo/template_edificio.py:23` | arquivo `.estedf` | arquivo próprio | escritório | Salvar e aplicar template |
| A148 | Perfis 3D do usuário; Predefinido 1 e 2 da planta | `estructo/estilo3d.py:96`; `estructo/desenho/parametros_visualizacao.py:65` | vazios | arquivo próprio | usuário\* | Estilos de visualização; Parâmetros de visualização |

## A.14 O que ficou de fora da Parte A e por quê

Critérios usados para excluir um valor (não é escolha de engenharia nem preferência de quem usa):

1. **Tolerância numérica e de geometria:** `TOL_*`, `EPS_*`, `TOLERANCIA*`, `FOLGA_ORDEM`, `CASAS`, `FOLGA_OCULTA`, `TRECHO_MINIMO`,
   `AREA_MINIMA`, `TOL_DESNIVEL` e `TOL_PISO` de escadas, `TOL_ANCORA` de cotas.
2. **Discretização gráfica e índices espaciais:** `LADOS_CIRCULO`, `SEGMENTOS_PADRAO`, `PASSO_GRAUS`, `ERRO_CORDA`,
   `TOLERANCIA_CURVA_M`, `CELULA`, `LADO_PADRAO`, `CELULAS_MAX`, `RAIOS` das isopletas.
3. **Limites de proteção do programa:** `MAXIMO_DE_PARTES`, `MAXIMO_CARACTERES`, `MAXIMO_ABSOLUTO`, limites do ribbon.
4. **Constantes físicas e de conversão:** gravidade, mm por m, Es, massa específica do aço, fatores tf para kN.
5. **Valores de norma sem alternativa** (mudam só com a edição, já coberta pelo perfil normativo): η1, fyk por categoria,
   λ máximo 200, εsu, cobrimento mínimo de 45 mm do pilar junto à fundação, fração e limite da armadura de distribuição de
   blocos (22.7.4.1).
6. **Listas de opções:** enumerações que definem as escolhas possíveis (tipos de pilar, formas de seção, estados de
   emissão...). Elas viram o campo `opcoes` do critério, não um critério.
7. **Geometria de widgets e textos fixos da interface:** coordenadas do corte esquemático, altura do ribbon, margens de
   miniaturas, nomes de comando, prefixos de identificador interno, formatos e versões de arquivo.
8. **Tolerâncias de comparação com o TQS e o SapataCalc** (`comparar_dxf.py`, faixa do fator tf/kN): são do protocolo de
   validação, que só muda com aprovação do Eng. Rodrigo (CLAUDE.md).
9. **Constantes medidas no TQS para reproduzir o modelo dele:** `TRECHO_P1`, `FATOR_P1`, `ANGULO_G7_MEDIDO`,
   `KN_POR_TF_MODELO_TQS`, `J_PILAR_POLIGONAL`. Não aparecem como critério no gerenciador do TQS; ficam fora até os prints
   mostrarem se alguma delas é editável lá.

Achados para o P.8c (mesma informação guardada em vários lugares, que deve passar a ler um critério só):

- Bitolas: `bitolas_disponiveis` no catálogo, `BITOLAS_MURO` (A79) e `BITOLAS` por aço (A111).
- Peso específico do concreto: o critério e duas constantes (A10).
- γc e γs: o critério e a cópia do muro (A81).
- Perdas do resumo: Critérios de pranchas e a constante de `ferros.py` (A113).
- Cobrimentos: o edifício e quatro padrões soltos (A68, A70, A73, A121).
- Padrões de traço: três definições (A129, A130).

---

# Parte B: o que o TQS tem de critérios, por categoria do Estructo

## B.0 Os arquivos lidos

| Arquivo | Formato | Linhas | Como foi usado |
|---|---|---|---|
| `NGE/NGERCRIT.DAT` | Cabeçalho descreve o formato (nó pai; chave; texto; arquivo; restrição) | 253 | Lido inteiro: 193 nós, 136 folhas (critérios) em 4 ramos; 15 linhas comentadas (fora de uso) |
| `NORMAS/NBR-6118-2023.DAT` | Cabeçalho descreve o formato (`[grupo]` e `chave,nome=valor`) | 243 | Lido inteiro: 14 grupos, 139 chaves |
| `FORMAS/CRITPOR.DAT` | Valor e rótulo curto por linha | 133 | Por linha |
| `FORMAS/CRITGRE.DAT` | Valor e rótulo por linha | 32 | Por linha |
| `FORMAS/LAJEPLAN.DAT` | Valor e rótulo por linha | 39 | Por linha |
| `FORMAS/NERVURA.DAT` | Valor e rótulo por linha | 30 | Por linha |
| `FORMAS/GRELHANL.DAT` | Valor e sigla por linha | 61 | Por blocos de linhas |
| `FORMAS/PARFOR.DAT` | Valor e rótulo por linha (algumas linhas são só texto) | 255 | Por blocos de linhas |
| `FORMAS/DESFOR.DAT` | Valor e rótulo por linha | 274 | Por blocos de linhas |
| `FORMAS/PARVIS.DAT` | Valor e rótulo por linha | 101 | Por blocos de linhas |
| `LAJES/PARESF.DAT` | Valor e rótulo por linha | 144 | Por blocos de linhas |
| `LAJES/PARPRO.DAT` | Valor e rótulo por linha | 84 | Por blocos de linhas |
| `PILAR/DESPIL.DAT` | Valor e rótulo por linha | 69 | Por blocos de linhas |
| `ESCADAS/CRITESC.DAT` | Valor e rótulo por linha | 157 | Por blocos de linhas |
| `VIGAS/PRJ-0000.INS` | **Posicional, sem nomes** | 159 | Só contado (B.15) |
| `PILAR/PRJ-0000.INS` | **Posicional, sem nomes** (2 linhas com rótulo, 125 e 127) | 142 | Só contado |
| `LAJES/PRJ-0000.INL` | **Posicional, sem nomes** | 334 | Só contado |
| `FUNDAC/PRJ-0000.INB` | **Posicional, sem nomes** nas linhas 1 a 98; valor e rótulo nas linhas 99 a 153 | 153 | Parte com rótulo por blocos; o resto só contado |
| `FUNDAC/PRJ-0000.INP` | **Posicional, sem nomes** nas linhas 1 a 28; valor e rótulo nas linhas 29 a 70 | 70 | Parte com rótulo por blocos; o resto só contado |
| `FORMAS/CASSIM.DAT` | Valor e rótulo por linha, um bloco por caso | 423 | Por campo do bloco de caso (19 casos) |
| `FORMAS/COMBPOR.DAT` | Valor e rótulo por linha, um bloco por grupo e por combinação | 542 | Por campo (10 grupos, 21 combinações) |
| `NGE/DESARM.DAT` | Valor e rótulo por linha | 322 | Por blocos de linhas |
| `NGE/DESCOT.DAT` | Valor e rótulo por linha | 32 | Por blocos de linhas |
| `NGE/PLOTDES.DAT` | Valor e rótulo por linha | 85 | Por blocos de linhas |
| `NGE/PDFPAR.DAT` | Valor e rótulo por linha | 460 | Por blocos de linhas |
| `NGE/NMCARQ.DAT` | Marcações nomeadas (`<CAMPO>`, `Chave=valor`), com cabeçalho | 518 | Por bloco nomeado |
| `NGE/UNIDADESX.DAT` | Cabeçalho descreve o formato (`[categoria]` e `sigla, coeficiente`) | 335 | Lido inteiro: 34 categorias, 181 unidades |
| `NGE/UNIDPROJX-TQS.DAT` | Cabeçalho descreve o formato (código, unidade, casas mínimas e máximas, categoria) | 122 | Lido inteiro: 72 dados em 14 grupos |
| `NGE/PLANTAS.DAT` | **Posicional, sem nomes** (só os nomes dos formatos de folha aparecem em texto) | 123 | Só contado (B.15) |

Os arquivos de rótulo por linha não têm nome de chave em cada linha. Quando o rótulo e a árvore do gerenciador indicam
a mesma coisa, a tabela cita as duas origens; essa correspondência é pelo rótulo e fica a confirmar nos casos CT-C, como
no mapa de calibração (`docs/validacao/parametros-calibracao.md`). A coluna "Equivalente" diz a chave do `CATALOGO`
quando existe, "fora do catálogo" quando o Estructo tem o valor noutro lugar (com o código da Parte A) e "não" quando não
tem.

## B.1 Projeto e norma › Gerais

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `EDI_NORMA` | Norma do edifício | NGE (GER), EDIFICIO.BDE | Fora do catálogo: A01 |
| `GERAIS_NOME`, `GERAIS_DESCR`, `GERAIS_ATULZ`, `GERAIS_ATIVA` | Identificação do perfil normativo | NBR (GERAIS) | Fora do catálogo: `PERFIS_NORMA` (metadado, não critério) |
| `CONCRETO_INORMA` | Norma das classes de concreto | NBR (CONCRETO) | Perfil de norma (A01) |
| `EDI_VERFCK` | Verificar o fck mínimo da classe de agressividade | NGE (GER) | Não |
| `EDI_VERCOBR` | Verificar os cobrimentos mínimos | NGE (GER) | Não (a janela de durabilidade calcula o nominal, A07) |
| `FOR_INORMADIMENMIN`, `PARFOR_INORMADIMENMIN` | Verificar as dimensões mínimas dos elementos, e por qual norma | NGE (GER); NBR (PARFOR); PARFOR L175 | Não |
| `FOR_ILIBEREBFUND` | Permitir rebaixo de pilar na fundação | NGE (GER); PARFOR L212 | Não |
| `PARFOR_NORMACARGAS` | Norma das cargas verticais | NBR (PARFOR); PARFOR L217 | Não (biblioteca de cargas do escritório, A146) |
| `CRITPOR_NORMACOES` | Norma de ações e combinações | NBR (CRITPOR); CRITPOR L121 | Não |
| `REGCOMB_GRECONC`, `REGCOMB_PORCONC`, `REGCOMB_PORPREM`, `REGCOMB_GREPREM`, `REGCOMB_GREPROT` | Arquivo de regras de combinação da grelha, do pórtico, do pré-moldado e do protendido | NBR (REGCOMB) | Não (casos e combinações, PLANEJAMENTO 6.4) |
| (sem chave) | Peso específico do concreto nos modelos | CRITPOR L7; CRITGRE L7; PARFOR L88, L95 | `peso_especifico_concreto_armado` |
| (sem chave) | fck, coeficiente e módulos que definem a rigidez dos modelos | CRITPOR L1, L2, L4, L5; CRITGRE L1, L2, L4, L5; PARFOR L113 a L119 | `portico_fator_modulo` (em parte) |
| (sem chave) | Coeficiente de Poisson dos modelos | CRITPOR L6; CRITGRE L6; PARFOR L87, L94 | Não |
| (sem chave) | Coeficiente de dilatação térmica | CRITPOR L51 | Não |

## B.2 Modelagem e análise › Modelagem

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Dimensões de viga, pilar e laje novos | PARFOR L57 a L61 | Fora do catálogo: A43, A44, A45 |
| (sem chave) | Altura padrão da fundação | PARFOR L107 | Fora do catálogo: A46 |
| `PARFOR_DIMMINPIL`, `PARFOR_DIMMINLAJA`, `PARFOR_DIMMINLAJB`, `PARFOR_DIMINLAJBAL`, `PARFOR_DIMMINMESANRV` | Dimensões mínimas de pilar, laje, laje de cobertura, laje em balanço e mesa de nervurada | NBR (PARFOR); PARFOR L176 a L191, L209 | Não |
| `PARFOR_INORMASECAOT` | Norma da largura colaborante | NBR (PARFOR); PARFOR L192 | Fora do catálogo: `Viga.mesa` ("Padrão da norma") |
| (sem chave) | Afastamento mínimo da nervura à face da viga; largura colaborante máxima | PARFOR L148, L149 | Não |
| (sem chave) | Lajes treliçadas e nervuradas: capa mínima por altura de enchimento, dimensões da vigota, espaçamentos | PARFOR L152 a L173 | Não |
| (sem chave) | Furos: área mínima nos quantitativos, distâncias às faces, tamanhos mínimos, folga por diâmetro de tubo, cotagem | PARFOR L200, L202, L203, L219 a L249 | Não (o furo em viga existe, sem critérios) |
| (sem chave) | Laje mista; fração de bordo livre que faz a laje ser balanço; divisor do vão para a espessura mínima da protendida | PARFOR L206 a L208, L210, L211 | Não |
| (sem chave) | Integração com TQS Vigas, Pilar e Lajes (o que gravar, pórtico simplificado de vigas) | PARFOR L66 a L83 | Não se aplica (fluxo interno do TQS) |
| (sem chave) | Distância máxima para ajustar pontas de vigas | DESFOR L118 | `formas_viga_viga_distancia_maxima` (provável: 50 cm nos dois) |
| (sem chave) | Porcentagem mínima de nervura padrão na laje | DESFOR L120 | Não |
| (sem chave) | Níveis da entrada gráfica de nervuras, buracos, contorno de pilar e capitéis | NERVURA L1 a L4, L26 | Não |

## B.3 Modelagem e análise › Análise

### Ações

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `EDI_ISEPSOBREC` | Separar cargas permanentes e variáveis | NGE (ACOES), EDIFICIO.BDE | Não |
| `FOR_IAGRUPCAS` | O caso 1 agrupa os demais casos | NGE (ACOES); PARFOR L141 | Não |
| `FOR_I_PPLAJ`, `FOR_I_PPVIG` | Considerar o peso próprio de lajes e de vigas | NGE (ACOES); PARFOR L51, L52 | Não |
| `FOR_ICARCESUSADA` | Carga estimada em viga de transição | NGE (ACOES); PARFOR L193 | Não |
| `FOR_IPERPDALVZER` | Aceitar alvenaria com altura zero | NGE (ACOES); PARFOR L201 | Não |
| `EDI_VENTO_NCASOS`, `EDI_VENTO_V0`, `EDI_VENTO_CA` | Vento: número de casos, velocidade básica, coeficiente de arrasto | NGE (VENTO), EDIFICIO.BDE | Fora do catálogo: `Edificio.vento` (aba Vento) |
| `CRITPOR_NBVEN` | Norma de vento | NBR (CRITPOR) | Não |
| (sem chave) | Excentricidade do vento | CRITPOR L131 | Fora do catálogo: A58 |
| (sem chave) | Distribuição do vento por área frontal ou por área de influência | CRITPOR L9; PARFOR L102 | Não |
| `POR_ICORCENTOR` | Corrigir torsores medidos em túnel de vento | NGE (TUNEL); CRITPOR L101 | Não |
| `EDI_GAMAF_PP`, `EDI_GAMAF_PERM`, `EDI_GAMAF_VAR` | Ponderadores do peso próprio, das outras permanentes e das variáveis | NGE (GAMAF), EDIFICIO.BDE | `gama_f` (em parte: o catálogo tem um só) |
| `CRITPOR_INORMADESAPRU` | Regra de desaprumo (2003 ou 2014) | NBR (CRITPOR); CRITPOR L114 | Não |
| (sem chave) | Desaprumo: inverso do ângulo e número de prumadas | CRITPOR L52, L115 | Não |
| (sem chave) | Discretização e homogeneização das cargas de laje; cargas de telhado | PARFOR L47 a L49, L53, L54, L137 | Não (A57 é o equivalente parcial) |
| (sem chave) | Distribuição de carga nos lados não apoiados de laje pré-moldada | PARFOR L151 | Não |
| (sem chave) | Distância máxima da carga de empuxo ao pilar | PARFOR L218 | Não |

### Pórtico espacial

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `EDI_MODELO` | Modelo global do edifício | NGE (ANE), EDIFICIO.BDE | Fora do catálogo: A53 |
| `EDI_VIGTRA` | Modelo da viga de transição | NGE (ANE), EDIFICIO.BDE | Não (`Viga.transicao` por viga) |
| `POR_INERVG` | Seção T nas vigas | NGE (PORVIG); CRITPOR L29 | `portico_secao_t` |
| `POR_REDTORSEM` | Divisor da torção das vigas sem torção | NGE (PORVIG); CRITPOR L60 | `portico_divisor_torcao_vigas` |
| `POR_ENGVIG` | Engastamento parcial das vigas | NGE (PORVIG); CRITPOR L32 | Não (engaste por viga no modelo) |
| `POR_IRGAXI`, `POR_VALAXI` | Rigidez axial majorada dos pilares e o multiplicador | NGE (PORPIL); CRITPOR L11, L31 | `portico_mulaxi` |
| `POR_IEIXPR` | Eixos principais em pilar não retangular | NGE (PORPIL); CRITPOR L8 | Não |
| `POR_IFLXPIL`, `POR_ALEPMO`, `POR_REDMOL` | Flexibilização da ligação viga-pilar, largura e divisor da mola | NGE (PORLIG); CRITPOR L33 a L35 | `portico_flexibilizar_ligacoes`, `portico_lepmol`, `portico_redmol` |
| `POR_IOFFRIG` | Trecho rígido nas ligações | NGE (PORLIG); CRITPOR L3 | `portico_trecho_rigido` |
| `POR_ISEPARARELUELS`, `CRITPOR_ISEPARARELUELS` | Pórticos separados para ELU e ELS | NGE (POR); NBR (CRITPOR); CRITPOR L58 | Não |
| `POR_COENLFVIG`, `POR_COENLFPIL`, `POR_COENLFLAJ`, `CRITPOR_COENLFVIG`, `CRITPOR_COENLFPIL`, `CRITPOR_COENLFLAJ` | Redutores de rigidez no ELU | NGE (PORELU); NBR (CRITPOR); CRITPOR L56, L57, L107 | `inercia_vigas`, `inercia_pilares`, `inercia_lajes` |
| `CRITPOR_COENLFPARNF`, `CRITPOR_COENLFPARCF` | Redutores de pilar-parede não fissurado e fissurado | NBR (CRITPOR); CRITPOR L122, L123 | Não (`Pilar.nao_linearidade` escolhe, sem valor) |
| `POR_COENLFLAJELS`, `CRITPOR_COENLFLAJELS`, `CRITPOR_COENLFVIGELS`, `CRITPOR_COENLFPILELS`, `CRITPOR_COENLFPARNFELS`, `CRITPOR_COENLFPARCFELS` | Redutores de rigidez no ELS | NGE (PORELS); NBR (CRITPOR); CRITPOR L109, L125 a L128 | Não |
| `POR_IFGAMZ`, `CRITPOR_IFGAMZ`, `CRITPOR_TRANSFGAMZ`, `CRITPOR_GAMZMX` | Transferir esforços de 2ª ordem por γz: liga, multiplicador, γz mínimo e máximo | NGE (PORTRN); NBR (CRITPOR); CRITPOR L21 a L23, L49 | `gama_z_nos_fixos` (em parte) |
| `POR_ITRNAXIVIG` | Levar a força normal do pórtico às vigas | NGE (PORTRN); CRITPOR L74 | Não |
| `POR_DELCORTRANS`, `POR_DELMOMTRANS` | Tolerância de forças e momentos na transferência grelha-pórtico | NGE (PORTRN); CRITPOR L77, L78 | Não |
| (sem chave) | Diafragma rígido: modo, multiplicador e inércia lateral fixa | CRITPOR L10, L70 a L72 | `portico_diafragma_fator_iz`, `portico_diafragma_mestre_escravo` |
| (sem chave) | Molas padrão de apoio | CRITPOR L41 a L46 | Fora do catálogo: A54 |
| (sem chave) | Deformação por cortante | CRITPOR L66 | Não |
| (sem chave) | Comprimento máximo de viga e de pilar para discretizar | CRITPOR L82, L83 | Não |
| (sem chave) | Divisor de torção de pilar-parede e de pilar discretizado; barra no nível do pavimento | CRITPOR L106, L132, L133 | Não |
| (sem chave) | Trecho rígido vertical das vigas | CRITPOR L73 | Não |
| (sem chave) | Multiplicador de área do pilar de compatibilização | CRITPOR L75 | `portico_area_pilar_compatibilizacao` (D-2996) |
| (sem chave) | Viga de transição: toda a viga ou só o vão em que o pilar nasce | CRITPOR do V26 | `portico_transicao_extensao` (D-2994) |
| `CRITPOR_IECIGAMZ` | Módulo usado no γz (Ecs, Eci ou Ecs+10%) | NBR (CRITPOR); CRITPOR L50 | `portico_fator_modulo` |

### Trechos rígidos

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `FOR_IEXTAP`, `PARFOR_IEXTAP` | Método da extensão de apoio | NGE (FOR); NBR (PARFOR); PARFOR L64 | `portico_trecho_rigido_fracao_h` (método pela altura implícito) |
| `FOR_EXTHVG`, `PARFOR_EXTHVG` | Fração da altura da viga como extensão | NGE (FOR); NBR (PARFOR); PARFOR L174 | `portico_trecho_rigido_fracao_h` |
| (sem chave) | Extensão do apoio dentro do pilar: relativa, fixa e mínima | PARFOR L62, L63, L65 | Não |

### Grelha

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `GRE_INERVG` | Seção T nas vigas da grelha | NGE (GREVIG); CRITGRE L14 | `grelha_secao_t` |
| `GRE_REDTORSEM` | Divisor da torção das vigas na grelha | NGE (GREVIG); CRITGRE L26 | `grelha_divisor_torcao_vigas` |
| `GRE_ENGVIG` | Engastamento parcial das vigas na grelha | NGE (GREVIG); CRITGRE L11 | Não |
| `GRE_ITPAPO` | Modelo do apoio das vigas nos pilares | NGE (GREAPOVG); CRITGRE L12 | `grelha_apoio_elastico_independente` |
| `GRE_ALEPMO` | Largura do pilar fictício | NGE (GREAPOVG); CRITGRE L10 | `grelha_lepmol` |
| `GRE_REDMOL` | Divisor da mola das vigas | NGE (GREAPOVG); CRITGRE L8 | `grelha_redmol` |
| `GRE_IEINRV` | Apoio das nervuras nos pilares | NGE (GREAPO); NERVURA L22 | Não |
| `GRE_IEILJP` | Apoio da laje maciça no pilar | NGE (GREAPO); LAJEPLAN L23 | `grelha_apoio_laje_pilar_independente` |
| (sem chave) | Divisores da mola e da mola em Z do apoio elástico da laje; alcance em espessuras | LAJEPLAN L24 a L26; NERVURA L23, L24, L27 | Não (o alcance é A56) |
| `GRE_IFTNRV` | Seção T nas nervuras | NGE (GRENRV); NERVURA L7; LAJEPLAN L7 | Não |
| `GRE_IPSNRV` | Plastificar nervuras apoiadas em vigas | NGE (GRENRV); NERVURA L15 | Não |
| `GRE_DTRLJP` | Divisor da torção das barras de laje | NGE (GREPLA); LAJEPLAN L3 | `grelha_divisor_torcao_lajes` |
| `GRE_IWOOD` | Momentos de Wood e Armer | NGE (GREPLA); LAJEPLAN L28 | Não |
| `GRE_ESPACHORJP`, `GRE_ESPACVERJP` | Espaçamento da malha em X e em Y | NGE (GREPLA); LAJEPLAN L18, L19, L30, L31 (dois pares) | `grelha_espacamento_macica` |
| `GRE_IPSLJP` | Plastificar barras de laje sobre vigas | NGE (GREPLA); LAJEPLAN L8 | `grelha_plastifica_lajes_vigas` |
| (sem chave) | Divisor da flexão no trecho plastificado; comprimento da ponta | LAJEPLAN L9, L10; NERVURA L16, L17 | `grelha_divisor_plastificacao` |
| (sem chave) | Plastificar no pilar no meio da laje e o divisor | LAJEPLAN L13, L14; NERVURA L18, L19 | `grelha_plastifica_lajes_pilar` |
| (sem chave) | Barras rígidas dentro do pilar; ligar pilar isolado às barras próximas | LAJEPLAN L5, L6; NERVURA L13, L14 | `grelha_barras_rigidas_pilar` (o segundo, não) |
| (sem chave) | Capitéis: plastificar, divisores de flexão e de torção, divisões adicionais | LAJEPLAN L11, L12, L29; NERVURA L8, L11, L12 | `grelha_capitel_divisor_flexao`, `grelha_capitel_divisor_torcao` |
| (sem chave) | Comprimento máximo de barra de viga e de laje | CRITGRE L28, L31; NERVURA L28 | `grelha_barra_maxima` |
| (sem chave) | Comprimento mínimo de barra; distância mínima ao contorno; barra de fechamento de bordo livre | LAJEPLAN L1, L15, L32, L38; NERVURA L5 | Não |
| (sem chave) | Origem e direção da malha; discretização independente na direção principal | LAJEPLAN L20 a L22, L27 | Não |
| (sem chave) | Malha das escadas: espaçamentos e origem | LAJEPLAN L34 a L37 | Não |
| (sem chave) | Engastamento parcial das lajes no lugar das barras rígidas e nos pilares internos | LAJEPLAN L16, L17; NERVURA L20, L21 | Não |
| (sem chave) | Nervuradas: discretização dos trechos maciços; divisor especial da treliçada | NERVURA L10, L29, L30 | Não |
| (sem chave) | Barras inclinadas: divisor de área; homogeneizar laje inclinada | LAJEPLAN L33, L39 | Não |
| `GRE_AMULDESLVDL` | Multiplicador de flecha para deformação lenta | NGE (GRE); CRITGRE L32 | Não (flecha diferida no G05) |
| (sem chave) | Fator global de torção; redutor da mola em Z; conversão de placas; pé-direito da fundação no apoio elástico; mola horizontal; quantos pavimentos | CRITGRE L3, L9, L13, L15, L16, L29, L30 | Não |

### Estabilidade, P-Δ e deslocamentos

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `POR_IESFORCALC`, `CRITPOR_IESFORCALC` | γz com esforços de cálculo | NGE (ESTAB); NBR (CRITPOR); CRITPOR L48 | Não |
| `POR_IDSLHCVGAMZ` | Somar os deslocamentos horizontais das cargas verticais no γz | NGE (ESTAB); CRITPOR L53 | Não |
| (sem chave) | Número mínimo de pisos para o γz valer; γz com variável reduzida | CRITPOR L47, L54 | Não |
| (sem chave) | Majoradores das cargas verticais e horizontais para instabilidade | CRITPOR L15, L16; PARFOR L98, L99 | Não |
| `CRITPOR_COENLF` | Redutor de rigidez no γz | NBR (CRITPOR); CRITPOR L59; PARFOR L100 | Não |
| (sem chave) | γz mínimo para estrutura deslocável | CRITPOR L61 | `gama_z_nos_fixos` |
| `POR_IPDELTAINC` | P-Δ em dois passos | NGE (PDELTA); CRITPOR L96 | Não |
| `POR_FMLCMB` | Multiplicador dos esforços depois da análise | NGE (PDELTA); CRITPOR L26 | Não |
| (sem chave) | Tolerância e número de iterações da análise não linear; multiplicador da área dos pilares no P-Δ | CRITPOR L25, L55, L62 | Não |
| `POR_INORMALIMDES`, `CRITPOR_INORMALIMDES` | Verificar os limites de deslocamento e por qual norma | NGE (DSLH); NBR (CRITPOR); CRITPOR L63 | Não |
| `POR_IDSLHCVELS` | Cargas verticais nos deslocamentos laterais | NGE (DSLH); CRITPOR L76 | Não |
| `POR_ICALCELSPDELTA` | P-Δ nos deslocamentos laterais | NGE (DSLH); CRITPOR L68 | Não |
| `POR_DESLOCHORMAX`, `POR_DESLOCHORPIS` | Limites de deslocamento no topo e entre pisos | NGE (DSLHLIM); CRITPOR L65, L67 | Não |
| (sem chave) | Limite de deslocamento vertical | CRITPOR L64 | `flecha_denominador` |
| (sem chave) | Verificar por FAVt ou γz; multiplicadores do deslocamento por peso próprio e permanente; deslocamento relativo ao pé-direito | CRITPOR L97 a L99, L124 | Não |

### Casos e combinações

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `TODAS`, `PP`, `PERM`, `ACID`, `EMPU`, `TEMP`, `RETR`, `HIPER`, `FORALI`, `VENT`, `SISM`, `DESA`, `GELO`, `FLUI`, `ENCH`, `TELH`, `CHUV`, `NEVE`, `VEGE` | Lista dos 19 casos de carregamento padrão | CASSIM (nomes nas L5, L25, L45... L404) | Em parte: `estructo/cargas/somatorios.py:33` (PP, Permanente, Variável) |
| (campo de cada caso) | Tipo do caso (carga, vento, temperatura, sismo, retração, desaprumo) e natureza (especial, permanente, acidental, excepcional) | CASSIM, 1º e 6º campos do bloco | Em parte: `NATUREZAS_CARGA` (Permanente, Variável) |
| (campo de cada caso) | γf desfavorável, γf favorável e se o favorável vale | CASSIM, 10º a 12º campos | `gama_f` (um valor só) |
| (campo de cada caso) | ψ0, ψ1 e ψ2 do caso | CASSIM, 13º a 15º campos | Fora do catálogo: A60 (só nos blocos) |
| (campo de cada caso) | Caso afetado pelo multiplicador axial (MULAXI), por variação de temperatura e se pode ter variável reduzida | CASSIM, 7º a 9º campos | `portico_mulaxi` (o critério existe; a marca por caso não) |
| (campo de cada caso) | A que modelo o caso vai (pórtico, pórtico e fôrmas, pórtico e grelha, grelha), número de casos, caso adicional, variável reduzida | CASSIM, 16º a 20º campos | Não |
| (bloco do caso VENT) | Dados do vento: V0, S1, rugosidade, S3, classe; coeficiente de arrasto, ângulo e cota por direção | CASSIM L205 a L226 | Fora do catálogo: `Edificio.vento`, A58, A59 |
| (bloco do caso SISM) | Dados do sismo (amortecimento e parâmetros do espectro) | CASSIM L227 a L262 | Não |
| `ELU1`, `ELU2`, `FOGO`, `ELS`, `COMBFLU` | Grupos de combinação de concreto armado: ELU de vigas e lajes, ELU de pilares e fundações, incêndio, serviço, fluência | COMBPOR L6, L76, L146, L175, L221 | Não (casos e combinações, PLANEJAMENTO 6.4) |
| `CTNM`, `CFREQ`, `CQPERM` | Combinações não majorada, frequente e quase permanente | COMBPOR L272, L342, L371 | Não |
| (campos de cada grupo) | Tipo do grupo, variável reduzida, envio ao sistema de lajes, aplicar γf, número de combinações | COMBPOR, cinco campos depois do nome do grupo | Não |
| `PERMACID`, `ACIDCOMB`, `SISPACIS` e as outras 18 combinações | Cada combinação: casos que entram (um caso ou todos de um tipo), multiplicador, qual ψ usa, se gera principal e secundária | COMBPOR, blocos de combinação | Não |

### Grelha não linear

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `GNL_CASO1` | Analisar todas as combinações ELS | NGE (GNL); GRELHANL L36 | Não |
| `GNL_NINC` | Número de incrementos de carga | NGE (GNL); GRELHANL L27 | Não |
| `GNL_FTA` | Considerar a fissuração | NGE (GNL); GRELHANL L32 | Não |
| `GNL_ILENTA` | Considerar a fluência | NGE (GNL); GRELHANL L39 | Não |
| `GRELHANL_CEB90` | Norma da relação momento-curvatura da seção fissurada | NBR (GRELHANL); GRELHANL L38 | Não |
| (sem chave) | Materiais, ponderadores, cobrimentos e taxas limites de armadura de vigas e lajes | GRELHANL L1 a L26, L45 a L49 | Não |
| (sem chave) | Parâmetros do processo incremental, limites de flecha e de fissura | GRELHANL L28 a L31, L33 a L35, L37, L40 a L44, L50 a L61 | Não |

## B.4 Elementos › Vigas (concreto armado)

O PRJ-0000.INS de vigas é posicional: as chaves abaixo existem no gerenciador e no perfil de norma, mas a posição delas no
arquivo é desconhecida (B.15).

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `VIG_GAMAC`, `VIG_GAMAS`, `VIG_GAMAF` | Ponderadores de vigas | NGE (VIG_GAMA), PRJ-nnnn.INSV | `gama_c`, `gama_s`, `gama_f` |
| `VIG_K124`, `VIGAS_K124` | Limite da profundidade da linha neutra (x/d); o gerenciador o chama de norma de cálculo | NGE (VIG); NBR (VIGAS) | Não |
| `VIG_K1`, `VIGAS_K1` | Regime de cálculo dos esforços (redução de negativos) | NGE (VIG_ESF); NBR (VIGAS) | Não |
| `VIG_K40`, `VIGAS_K40` | Limites da armadura mínima | NGE (VIG_ASMIN); NBR (VIGAS) | Não |
| `VIG_K72`, `VIGAS_K72` | Seção T no momento mínimo e na armadura mínima | NGE (VIG_ASMIN); NBR (VIGAS) | Não |
| `VIG_K5` | Alojamento de barras sem simetria | NGE (VIG_FLEX) | Não |
| `VIG_K60`, `VIGAS_K60` | Armadura positiva que chega ao apoio extremo | NGE (VIG_FLEX); NBR (VIGAS) | Não |
| `VIG_K116`, `VIGAS_K116` | Ductilidade (no gerenciador) ou dimensão da mesa colaborante (no perfil): os rótulos não batem | NGE (VIG_FLEX); NBR (VIGAS) | Não (precisa de print) |
| `VIG_K4`, `VIGAS_K4` | Ancoragem positiva nos apoios extremos | NGE (VIG_FLEX_ANCP); NBR (VIGAS) | Não |
| `VIG_K10` | Bitola que chega ao apoio extremo | NGE (VIG_FLEX_ANCP) | Não |
| `VIG_MODCAL`, `VIGAS_MODCAL` | Modelo de cálculo da força cortante (I ou II) | NGE (VIG_TOR); NBR (VIGAS) | Não |
| `VIGAS_ANGBIE` | Ângulo da biela | NBR (VIGAS) | Não |
| `VIG_LIMDMT` | Limite para desprezar a torção | NGE (VIG_TOR) | Não |
| `VIGAS_K136` | Dimensão para a armadura mínima de torção | NBR (VIGAS) | Não |
| `VIG_K115`, `VIGAS_K115` | Dimensionar a armadura lateral | NGE (VIG_LAT); NBR (VIGAS) | Não |
| `VIG_EELMAX`, `VIGAS_ALTARMLAT` | Altura mínima para armadura lateral | NGE (VIG_LAT); NBR (VIGAS) | Não |
| `VIGAS_K100` | Dobras da armadura lateral | NBR (VIGAS) | Não |
| `VIG_MULTMAX` | Largura máxima do furo | NGE (VIG_FURO) | Não (A61 é só a dimensão padrão) |
| `VIG_MULTVD` | Cortante usada na suspensão em furo | NGE (VIG_FURO) | Não |
| `VIGAS_ALBMAX` | Altura máxima do baricentro da armadura, em % da altura | NBR (VIGAS) | Não |
| `VIGAS_XSDALBA`, `VIGAS_XSDPO` | Linha neutra para o negativo do balanço e o positivo do vão | NBR (VIGAS) | Não |
| `VIGAS_INOPORT` | Negativo tratado como nó de pórtico | NBR (VIGAS) | Não |
| `VIGAS_EXTARMAPINT` | Extensão da armadura positiva no apoio interno | NBR (VIGAS) | Não |
| `VIGAS_K16` | Ancoragem do negativo nos extremos: reta ou com dobra | NBR (VIGAS) | Não |
| `VIGAS_K46` | Ancoragem sobre os diagramas de momento | NBR (VIGAS) | Não |
| `VIGAS_K64` | Fração da armadura do vão levada ao apoio | NBR (VIGAS) | Não |
| `VIGAS_K66` | Armadura de suspensão | NBR (VIGAS) | Não |
| `VIGAS_K67` | Grampos nas pontas dos balanços | NBR (VIGAS) | Não |
| `VIGAS_K68` | Decalagem dos diagramas | NBR (VIGAS) | Não |
| `VIGAS_K89` | Tensão nos grampos | NBR (VIGAS) | Não |
| `VIGAS_K114` | Limitar o comprimento do gancho | NBR (VIGAS) | Não |
| `VIGAS_K117`, `VIGAS_K118` | Norma do dimensionamento à cortante e à flexão | NBR (VIGAS) | Não (perfil de norma, A01) |
| (sem chave) | Fator de alternância de cargas; redução do alívio de cortante; largura colaborante | PARFOR L66, L67, L71 | Não |

### Proposta de categoria nova: Protensão

O Eng. Rodrigo pediu que os critérios de concreto armado e de protendido fiquem separados, porque a protensão terá
módulo próprio, com editor de armadura passiva e ativa para a viga marcada como protendida. Proponho a categoria
**Protensão** no grupo Elementos, com estes critérios do TQS:

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `VPRO_GAMMAFP00FAV`, `VPRO_GAMMAFP00UNFAV` | Ponderadores da protensão favorável e desfavorável | NBR (VPRO) | Não |
| `CRITPOR_COENLFVIGPROVIELS`, `CRITPOR_COENLFLAJPROVIELS` e linhas sem chave | Redutores de rigidez de vigas e lajes protendidas no modelo VI, ELU e ELS | CRITPOR L110, L111, L129, L130 | Não |
| `REGCOMB_GREPROT` | Regras de combinação da grelha protendida | NBR (REGCOMB) | Não |
| `ATOPRO`, `LAJEPRO` | Grupos de combinação do ato da protensão e das flechas de laje protendida | COMBPOR L250, L400 | Não |
| `LAJ_IRHIPER` (comentado) | Hiperestático de protensão nas regiões de protensão | NGE (LAJPRO, fora de uso) | Não |
| (sem chave) | Cordoalhas e parâmetros de protensão do arquivo de lajes | PRJ-0000.INL (posicional, linhas com CP190) | Não (precisa de print) |
| (sem chave) | Critérios do editor de vigas protendidas | não encontrado em SUPORTE | Não (B.16) |

## B.5 Elementos › Pilares

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `PIL_IOPG`, `PILAR_IOPG` | Norma de cálculo de pilares | NGE (PIL); NBR (PILAR) | Não (perfil de norma, A01) |
| `PIL_GMAC`, `PIL_GMAS`, `PIL_GAMAF`, `PILAR_GMAC`, `PILAR_GMAS` | Ponderadores de pilares | NGE (PIL_GAMA); NBR (PILAR) | `gama_c`, `gama_s`, `gama_f` |
| `PILAR_GAMAF3` | γf3 aproximado de projeto | NBR (PILAR) | Não |
| `PIL_AMBDALIM`, `PILAR_AMBDALIM` | Esbeltez-limite dos processos aproximados | NGE (PIL_LAMB); NBR (PILAR) | Fora do catálogo: A62 |
| `PIL_LAMBPPIL`, `PILAR_LAMBPPIL` | Esbeltez-limite do método geral | NGE (PIL_LAMB); NBR (PILAR) | Fora do catálogo: A63 |
| `PIL_K131`, `PILAR_K105` | Como definir o comprimento equivalente | NGE (PIL); NBR (PILAR) | Não |
| `PIL_K5`, `PILAR_K5` | Transformar flexão oblíqua em normal no processo aproximado | NGE (PIL); NBR (PILAR) | Não |
| `PIL_APMN`, `PILAR_APMN` | Taxa mínima de armadura | NGE (PIL_ASLIM); NBR (PILAR) | Não |
| `PIL_APMX`, `PILAR_APMX` | Taxa máxima de armadura | NGE (PIL_ASLIM); NBR (PILAR) | Não |
| `PILAR_ASMINAXI` | Taxa mínima ligada ao momento mínimo | NBR (PILAR) | Não |
| `PIL_K62` | Grampos verticais no último pavimento | NGE (PIL_GRAMPO) | Não |
| `PIL_K83` | Grampos desenhados em S | NGE (PIL_GRAMPO), PRJ-nnnn.INSPD | Não |
| `PILAR_EPGGP` | Espaçamento máximo entre grampos | NBR (PILAR) | Não |
| `PIL_K37`, `PILAR_K37` | Considerar o peso próprio | NGE (PIL); NBR (PILAR) | Não |
| `PIL_ALAMPP`, `PILAR_ALAMPP` | Esbeltez-limite para desprezar efeitos localizados de pilar-parede | NGE (PIL_PP); NBR (PILAR) | Não |
| `PIL_K133`, `PILAR_K133` | Avaliar efeitos locais de 2ª ordem em pilar-parede | NGE (PIL_PP); NBR (PILAR) | Não |
| `PIL_PORASESTRPP`, `PILAR_PARDMN` | Estribos e taxa mínima de pilar-parede | NGE (PIL_PP); NBR (PILAR) | Não |
| `PILAR_RCRITPP` | Relação entre lados que define pilar-parede | NBR (PILAR) | Não |
| `PIL_PORAS`, `PIL_NBCMP` | Seleção de bitolas no lance: folga e bitolas a mais | NGE (PIL_SEL) | Não |
| `PILAR_K1`, `PILAR_K3`, `PILAR_K4`, `PILAR_K96`, `PILAR_K97` | Momentos da excentricidade geométrica e do processo aproximado (uma e duas direções, propagação, excentricidade acidental na oblíqua) | NBR (PILAR) | Não |
| `PILAR_K6`, `PILAR_K10`, `PILAR_K73`, `PILAR_K103` | Como calcular os momentos de 2ª ordem e onde somá-los aos de 1ª | NBR (PILAR) | Fora do catálogo: A66 (correspondência a confirmar) |
| `PILAR_K80` | Esbeltez-limite λ1 | NBR (PILAR) | Não |
| `PILAR_K104` | Pilares em balanço | NBR (PILAR) | Não |
| `PILAR_K132` | Momento mínimo altera MB | NBR (PILAR) | Fora do catálogo: A65 |
| `PILAR_B1MOMMIN`, `PILAR_B2MOMMIN` | Parcela e fator do momento mínimo | NBR (PILAR) | Não |
| `PILAR_IMOL` | Vinculação no método geral | NBR (PILAR) | Não |
| `PILAR_TRACAO_PORC_FCTKINF` | Tração limite que gera tarja | NBR (PILAR) | Não |
| `PILAR_NVL`, `PILAR_TOLINT`, `PILAR_PCS`, `PILAR_NDSFO` | Processo iterativo: iterações, tolerância, convergência, divisões | NBR (PILAR) | Não |
| `PILAR_K106`, `PILAR_K130` | O que sai no relatório (excentricidades separadas; critérios no relatório geral) | NBR (PILAR) | Não (Emissão) |
| (sem chave) | Faixa de grampos na interseção com vigas; raio de dobra de grampos | PILAR/PRJ-0000.INS L125, L127 | Não |
| (sem chave) | Desenho de pilares (níveis, alturas, folgas, símbolos) | PILAR/DESPIL.DAT | Ver B.11 |

## B.6 Elementos › Lajes

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `LAJ_ICALCFLXCOMP`, `LAJ_PERMINLIMNOR` | Verificar flexão composta e força desprezível | NGE (LAJ_FCN), PRJ-nnnn.INL | Não |
| `LAJ_K6`, `LAJES_KP40` | Verificar a armadura mínima, e por qual norma | NGE (LAJ); NBR (LAJES) | Não |
| `LAJ_INORMACIS`, `LAJES_INORMACIS` | Norma do cisalhamento | NGE (LAJ); NBR (LAJES) | Não |
| `LAJ_INORMAPUNC`, `LAJES_INORMAPUNC` | Norma da punção | NGE (LAJ); NBR (LAJES) | Não |
| `LAJ_GAMAC`, `LAJ_GAMAS`, `LAJ_GAMAF` | Ponderadores de lajes | NGE (LAJ_GAMA) | `gama_c`, `gama_s`, `gama_f` |
| `LAJ_PERMINMOMPRNEG`, `LAJ_PERMINMOMPRPOS` | Homogeneização das faixas: mínimo da média ponderada no negativo e no positivo | NGE (LAJ_HOMO) | Não |
| `LAJES_KLJ3` | Norma da ancoragem em lajes | NBR (LAJES) | Não |
| `LAJES_KL4`, `LAJES_KL18` | Negativo nas bordas e nos apoios intermediários | NBR (LAJES) | Não |
| `LAJES_ASMINMESALMA` | Armadura mínima na ligação mesa-alma | NBR (LAJES) | Não |
| `LAJES_NORMAFLEX` | Norma da flexão (NBR ou ACI) | NBR (LAJES) | Não |
| (sem chave) | Engastamento parcial de lajes; engaste automático; contorno da laje por nós, eixos ou faces | PARFOR L50, L55, L138 | Não |

## B.7 Elementos › Fundações

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `SAP_GAMAC`, `SAP_GAMAS`, `SAP_GAMAF`, `SAP_GAMAN` | Ponderadores de sapatas e coeficiente adicional | NGE (SAP_GAMA), PRJ-nnnn.INP | `gama_c`, `gama_s`, `gama_f` (o adicional não) |
| `SAP_GTOMB`, `SAP_GDESL` | Segurança ao tombamento e ao deslizamento | NGE (SAP_GAMA), PRJ-nnnn.INP | Não |
| `FUNDSAP_INORMA` | Norma de dimensionamento de sapatas | NBR (FUNDSAP); INP L51 | Não |
| `FUNDSAP_IMETARMMIN`, `FUNDSAP_PORMIN`, `FUNDSAP_TAXAABSARMMIN` | Armadura mínima por taxa ou por momento mínimo, e as taxas | NBR (FUNDSAP); INP L29, L65, L66 | Não |
| `FUNDSAP_IVERCORT` | Verificar cortante em sapata rígida | NBR (FUNDSAP); INP L69 | Não |
| `FUNDSAP_IVERFEND`, `FUNDSAP_ANGFUSCO` | Verificar fendilhamento e o ângulo de espraiamento | NBR (FUNDSAP); INP L61 a L63 | Não |
| `FUNDSAP_ICORRSAPRET` | Corrigir a armadura de sapata retangular | NBR (FUNDSAP); INP L60 | Não |
| `FUNDSAP_SAPMIN`, `FUNDSAP_HMIN`, `FUNDSAP_H0MIN` | Dimensão mínima, altura mínima e altura mínima da borda | NBR (FUNDSAP) | Não |
| (sem chave) | Sapatas: iterações, coeficiente de elemento especial, peso próprio na tensão, cortante limite, relação de lados, dobra dupla, distribuição de tensões, posição do corte, profundidade X, tensão de dimensionamento, colarinho | INP L30, L31, L50, L52 a L59, L64, L67, L68, L70 | Não |
| (sem chave) | Sapatas: tabela do coeficiente do momento convencional | INP L37 a L47 | Não |
| (sem chave) | Sapatas: igualar armaduras de sapata quadrada e diferença máxima | INP L48, L49 | Não |
| `BLO_GAMC`, `BLO_GAMS`, `BLO_GAMF`, `BLO_GAMAN` | Ponderadores de blocos e coeficiente adicional | NGE (BLO_GAMA), PRJ-nnnn.INB | `gama_c`, `gama_s`, `gama_f` (o adicional não) |
| `BLO_QUADR1`, `BLO_QUADR2` | Igualar armaduras de bloco quadrado e diferença máxima | NGE (BLO_QUADR); INB L107, L108 | Não |
| `BLO_CEBFIP` | Método do bloco rígido de 7 a 24 estacas | NGE (BLO_7A24); INB L110 | Não |
| `BLO_PMNP9` | Porcentagem da armadura principal detalhada | NGE (BLO_7A24), PRJ-nnnn.INB | Não |
| `FUNDBLO_INORMAREF`, `FUNDBLO_BetaNp_CS`, `FUNDBLO_BetaSb_CS`, `FUNDBLO_BetaNe_CS`, `FUNDBLO_FiS_rS_CS`, `FUNDBLO_FiS_Sh_CS` | Norma de blocos (NBR ou CIRSOC) e os fatores da CIRSOC | NBR (FUNDBLO); INB L139 a L145 | Não (CIRSOC fora do escopo) |
| (sem chave) | Blocos: fendilhamento do bloco de uma estaca e armadura padrão contra ele; só armadura mínima no bloco de uma estaca | INB L99, L100, L102 | Não |
| (sem chave) | Blocos: coeficiente de elemento especial; somar peso próprio | INB L101, L103 | Não |
| (sem chave) | Blocos: estribos mínimos de 2 e 3 estacas | INB L109 | Não |
| (sem chave) | Blocos: método para 2 a 6 estacas, taxa do pilar, ângulo das bielas, tensões nas bielas, multiplicadores junto ao pilar e à estaca, profundidade X, braço de alavanca, limites do método de Fusco | INB L111, L112, L115 a L138 | Não (Blocos usa os próprios métodos R1 e R2) |
| (sem chave) | Blocos: caso de carga pela capacidade das estacas; rodar cargas para o eixo global | INB L113, L114, L146 | Não |
| (sem chave) | Blocos: faixas de diâmetro com restrição para 1, 2 e 3 estacas | INB L147 a L152 | Não |
| (sem chave) | Blocos: espaçamento entre estacas em diâmetros | INB L153 | Fora do catálogo: A76 (o Estructo avisa abaixo de 3,0 D; o TQS usa 2,5 D) |
| (sem chave) | Verificar dimensões de fundação; rebaixo de 60 cm | PARFOR L204, L212 | Não |

## B.8 Elementos › Muros

Nenhum dos arquivos recebidos tem critério de muro de arrimo. O mais próximo é a distância máxima da carga de empuxo ao
pilar (PARFOR L218, em B.3), que é de cargas. Os critérios de muro do Estructo vêm do MuroCalc (A77 a A83).

## B.9 Elementos › Escadas

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `ESC_GAMAC`, `ESC_GAMAS`, `ESC_GAMAF` | Ponderadores de escadas | NGE (ESC_GAMA); CRITESC L8, L11, L12 | `gama_c`, `gama_s`, `gama_f` |
| `ESC_PERMINMOMPRNEG`, `ESC_PERMINMOMPRPOS` | Homogeneização de momentos negativos e positivos: liga e mínimo da média | NGE (ESC_HOMO); CRITESC L151 a L154 | Não |
| `ESC_K40` | Armadura mínima | NGE (ESC); CRITESC L10 | Não |
| (sem chave) | Concreto da escada: resistências e módulo | CRITESC L1 a L3, L143 | Não (fck do edifício, A02) |
| (sem chave) | Cobrimentos inferior e superior, principal e secundário | CRITESC L4 a L7 | Não (A07) |
| (sem chave) | Linha neutra mínima; armadura mínima negativa no apoio; taxa para ignorar a armadura superior; taxa negativa nos patamares | CRITESC L9, L13, L144, L156 | Não |
| (sem chave) | Ancoragem: norma, gancho no negativo, decalagem, ancoragem mínima em Ø, armadura superior nos patamares | CRITESC L14 a L16, L139 a L141, L146 | Não |
| (sem chave) | Estender o lance até o meio do patamar; norma de flexão | CRITESC L155, L157 | Não |
| (sem chave) | Passo e espelho ótimos, arredondamentos e faixa de conforto | PARFOR L194 a L199 | Fora do catálogo: A84, A85 (espelho 17,5 cm no Estructo, 18 cm no TQS) |

## B.10 Desenho e detalhamento › Formas

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Nível (camada) de cada parte da planta de fôrmas | DESFOR L1 a L27 | Arquivo próprio: A38, A140, A141 |
| (sem chave) | Observador olhando de cima ou de baixo | DESFOR L28; PARFOR L3 | Não |
| (sem chave) | Alturas de texto de vigas, pilares, lajes, dimensões, texto livre, eixos, cotas de pilar genérico; linha de corte | DESFOR L29 a L33, L36, L37, L42 | Fora do catálogo: A88 |
| (sem chave) | Indicar rebaixo de laje; desenho do pilar que muda de seção | DESFOR L34, L35, L62, L271 | Não |
| (sem chave) | Hachuras de pilar que nasce e que morre; espaçamento da hachura | DESFOR L38, L39, L47, L48, L58 | Em parte: A38, A95 |
| (sem chave) | Cotagem das vigas por faces ou eixos; cotar faces de pilar genérico | DESFOR L40, L41 | Não |
| (sem chave) | Espessuras de título e de linha; espessura de textos e linhas com peso | DESFOR L43 a L46, L69, L70 | Em parte: A140 |
| (sem chave) | Títulos e dimensões: posição, parênteses, primeiro tramo, quadrante, deslocamento, caracteres de espessura e de separação | DESFOR L50, L53 a L57, L59 a L61, L63 a L65, L68, L73 a L78 | Em parte: A48 |
| (sem chave) | Eixos rotulados e extensão da linha do pilar que nasce | DESFOR L71, L72 | Em parte: A89 |
| (sem chave) | Fechar o corte de vigas; linha de eixo de vigas; alinhamentos | DESFOR L51, L52, L66, L67 | Em parte: A38 |
| (sem chave) | Elementos de verificação: nós, vinculações, cargas, articulações, contornos de laje, nervuras, seções T, fundações, estacas, áreas (níveis e tamanhos) | DESFOR L79 a L139 | Em parte: A38 (estado verificação) |
| (sem chave) | Corte da planta: título, rótulos, degraus, texto da escada, escala | DESFOR L140 a L150 | Não |
| (sem chave) | Pré-moldados, consolos, furos, alças, BIM, paredes, tubos, metálicas (níveis e textos) | DESFOR L151 a L183, L231, L232, L241 a L247, L272 | Não (fora do escopo, menos furos) |
| (sem chave) | Tabela de baricentros e de pilares | DESFOR L116, L117, L199 a L212 | Não |
| (sem chave) | Corte rebatido de vigas sem lajes | DESFOR L213 | Em parte: A96 |
| (sem chave) | Título de pilar por planta; linha de chamada do texto afastado e distância mínima | DESFOR L220 a L222 | Fora do catálogo: A92 |
| (sem chave) | Tabela de níveis; símbolo e hachura de desnível; cota relativa ou absoluta | DESFOR L224 a L230 | Não |
| (sem chave) | Altura e posição do texto de cargas | DESFOR L273, L274 | Não |
| (sem chave) | Cópia antiga dos parâmetros de desenho de fôrmas (escala, alturas, hachuras, cotagem) | PARFOR L1 a L46, L108 a L111, L124 a L135, L143 a L147 | Em parte: A87, A88, A90 |

## B.11 Desenho e detalhamento › Armações

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `DESARM_INORMAACO` | Norma dos raios de dobra e das ancoragens no desenho | NBR (DESARM) | Fora do catálogo: A116 |
| (sem chave) | Pilares: níveis e alturas do título, escala, pé-direito, piso, repetição, identificação de ferros | DESPIL L1 a L14, L66 a L69 | Em parte: A104, A106 |
| (sem chave) | Pilares: níveis do quadro, ferros, seção, estribos, ferros em corte, viga invertida | DESPIL L15 a L21 | Em parte: A104 |
| (sem chave) | Pilares: patas de estribo e de gancho, bitola mínima para mostrar, luvas | DESPIL L22 a L25 | Não |
| (sem chave) | Pilares: distâncias e folgas (cotas, textos, estribos, alternância, engarrafamento, defasagem) | DESPIL L26 a L37 | Não |
| (sem chave) | Pilares: círculo de posição, ressalto, posição circunscrita, grampos em escala real | DESPIL L38 a L41 | Não |
| (sem chave) | Pilares: cotagem (tamanhos, níveis, precisão) | DESPIL L42 a L50 | Não |
| (sem chave) | Pilares: blocos de símbolo do ferro que passa, que morre, com engarrafamento e outros | DESPIL L51 a L65 | Não |
| (sem chave) | Lajes: altura e níveis dos ferros, arredondamento do número de barras, posição normal ou circunscrita, cotar faixa, distância mínima | PARESF L45 a L53 | Não |
| (sem chave) | Lajes: detalhes de estribos, punção, multiplicador de ferros, eixos | PARESF L59 a L71 | Não |
| (sem chave) | Lajes: nível do negativo, legenda, detalhe de distribuição, comprimento e distância dos ferros de distribuição | PARESF L76 a L83 | Não |
| (sem chave) | Lajes: tarja de impossível dimensionar | PARESF L111 a L114 | Não |
| (sem chave) | Lajes: títulos dos desenhos de armadura | PARESF L116 a L123, L138 | Não |
| (sem chave) | Lajes: posição do ferro dentro da faixa, cotagem automática, desenho por direção, símbolo da direção principal | PARESF L124 a L137 | Não |
| (sem chave) | Protensão em laje: níveis, blocos de ancoragem, comprimentos, cortes, elevação dos cabos, cotagem, títulos, discretização | PARPRO L1 a L84 | Não (categoria Protensão, B.4) |
| (sem chave) | Escadas: escala do desenho; níveis e alturas dos títulos; distância entre cortes; ferro em corte; tarja | CRITESC L17, L122 a L138, L142, L145, L147 a L150 | Não |
| (sem chave) | Sapatas e blocos: cotagem de ferros até o centro da dobra ou só retas; raio interno ou no eixo; raio de dobra também no gancho; gancho a 90° ou semicircular | INP L32 a L36; INB L104 a L106 | Em parte: A115, A116 |
| (sem chave) | Cores e alturas da biblioteca de seções (cabos, flexão, pele, construtiva, estribos) | DESFOR L191 a L198 | Não |
| (sem chave) | Cobrimento padrão do desenho, que depende da aplicação | DESARM L1 | Fora do catálogo: A07 |
| (sem chave) | Alternância de ferros positivos e negativos: liga, fator, comprimentos mínimo e máximo, espaçamento máximo | DESARM L2 a L11 | Não |
| (sem chave) | Arredondar cotas de 5 em 5; identificar comprimento horizontal; cotar uma ou duas pontas | DESARM L12 a L14 | Não |
| (sem chave) | Regra do número de barras a partir do espaçamento (igual, mais um, menos um) e identificação de ferro repetido | DESARM L15 a L18 | Não |
| (sem chave) | Bitolas que recebem pata de estribo e ganchos de 90°, 135° e 180°; raio de curvatura automático; dobra normal ou de sustentação | DESARM L19, L22, L34 a L37 | Em parte: A117 |
| (sem chave) | Caractere da posição e notação do comprimento | DESARM L23, L137, L322 | Não |
| (sem chave) | Níveis e alturas do desenho de armação: linhas, texto de ferros, título, multiplicador, tabela variável, corte | DESARM L24 a L31, L153, L155, L156 | Fora do catálogo: A104, A106 |
| (sem chave) | Círculo da posição: tamanho, forma, texto ressaltado, rebaixo do texto | DESARM L32, L33, L134, L136 | Não |
| (sem chave) | Ferro em corte: bitola de representação, afastamento, círculo ou bloco | DESARM L38, L39, L48, L49 | Não |
| (sem chave) | Cotar faixa e seu comprimento; identificar tipo de aço e dobras; tabelas variáveis; cotar pontas de ferro reto | DESARM L40 a L47 | Não |
| (sem chave) | Comprimento da barra de usina; cortar barras maiores; comprimento que escolhe o método de corte | DESARM L50, L157, L159 | Fora do catálogo: A114 |
| (sem chave) | Título de bitolas; eliminação de posições; precisão dos comprimentos; máscaras das tabelas | DESARM L51, L52, L135, L138, L139 | Em parte: A109 |
| (sem chave) | Tabela de bitolas: diâmetro, rótulo, aço, massa linear, área, raio de curvatura e de gancho (10 bitolas, de 5,0 a 40) | DESARM L53 a L133 | `bitolas_disponiveis` (só a lista); fora do catálogo: A111, A116 |
| (sem chave) | Indicação do ângulo de dobra e a faixa de ângulos | DESARM L140 a L142 | Não |
| (sem chave) | Perda no peso da tabela | DESARM L143 | Fora do catálogo: A113 e Critérios de pranchas (7,5 % nos dois) |
| (sem chave) | Tipos de aço e fyk de cada um; tipo A ou B; ponderador de aderência por aço; módulo do aço | DESARM L144 a L152, L304 a L311, L318 a L321 | Em parte: A112 |
| (sem chave) | Textos de ferros juntos; coeficiente do traspasse | DESARM L154, L158 | Não |
| (sem chave) | Raios no desenho: cotar raio e perímetro, tick de dobra, bitola mínima para mostrar raios | DESARM L160 a L165 | Não |
| (sem chave) | Raio de estribo por bitola | DESARM L166 a L175 | Em parte: A116 |
| (sem chave) | Pata do estribo: 45° ou 90°, comprimento em Ø e mínimo; descontar raio e dobras | DESARM L176 a L182 | Em parte: A115 |
| (sem chave) | Chamada da faixa de distribuição em cinco variantes: quais campos aparecem, alinhamento, quebra de linha, linha de chamada, terminação, níveis e tamanhos da cotagem | DESARM L183 a L274, L281 a L303 | Não |
| (sem chave) | Dobra reta em estribo; ferro corrido; luvas; traspasse do estribo circular; nível das posições | DESARM L275 a L280 | Não |
| (sem chave) | Norma das ancoragens e ponderadores da ACI | DESARM L313 a L317 | Não |
| (sem chave) | Cotagem do desenho de armação: altura, linhas de chamada, marca, fator e precisão, níveis, posição do texto, arredondamento, bloco | DESCOT L1 a L14 | Em parte: A90 (cota da planta) |
| (sem chave) | Cotagem do desenho de armação: cores, ângulos, nível do corte, opções de cotagem automática, associativa, fator de escala, cor do texto | DESCOT L15 a L32 | Não |

## B.12 Desenho e detalhamento › Desenho

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Visualizador: para cada esforço (FX a MZ), deslocamento, carga, nó e barra, o multiplicador, as casas, os níveis e a altura do texto | PARVIS L1 a L50 | Não |
| (sem chave) | Visualizador: elevação (alturas, níveis, margens, relação de escalas) | PARVIS L51 a L59 | Não |
| (sem chave) | Visualizador: diagramas, legenda, seta de carga 3D | PARVIS L60 a L66 | Não |
| (sem chave) | Visualizador: isovalores e sistema local | PARVIS L67 a L74 | Não |
| (sem chave) | Visualizador: articulações, giro da vista, reações, deslocamento máximo por laje | PARVIS L75 a L86, L100 | Não |
| (sem chave) | Planta de esforços de lajes: títulos e dimensões de vigas, pilares e lajes; nervuras, capitéis, buracos | PARESF L1 a L26, L139 a L144 | Não |
| (sem chave) | Planta de esforços de lajes: diagramas, faixas, isovalores, legenda | PARESF L27 a L44, L54 a L58 | Não |
| (sem chave) | Planta de esforços de lajes: envoltória, vigotas, escoramento, blocos, alojamento impossível, punção, cortante adicional, força normal | PARESF L84 a L110 | Não |
| (sem chave) | Entrada gráfica de grelha: nível e altura de texto | LAJEPLAN L2, L4; NERVURA L6, L9 | Não |

## B.13 Layout e emissão (Layout, Plotagem, Emissão)

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Usar tabela de plotagem | PARFOR L1; DESFOR L49 | Arquivo próprio: A140 |
| (sem chave) | Fator de escala das medidas | PARFOR L31 | Não |
| (sem chave) | Listagens do solver: entrada, nós, barras, reações | CRITPOR L37 a L40; CRITGRE L22 a L25 | Não (Emissão: relatórios) |

### Layout

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Formatos de folha e o que cada um traz (tabela, moldura, carimbo); nomes `A1`, `A0_EXT-1` a `A0_EXT-3`, `ARM-A0` a `ARM-A2`, `PROT-A0` a `PROT-A2`, `XA0`, `XA1`, `XA1L` | PLANTAS (posicional, B.15) | Em parte: A134 a A137 (os números não foram interpretados) |

### Plotagem

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Suavização de polilinhas e discretização de arcos por faixa de raio | PLOTDES L1 a L10 | Excluído (discretização gráfica) |
| (sem chave) | Estilos de linha tracejada: número de estilos e segmentos de cada um | PLOTDES L11 a L37 | Fora do catálogo: A129 |
| `ROMS`, `ROMC`, `BOLD`, `ARIA`, `SIMP`, `TQS` e três TrueType | Fontes de plotagem e o tipo de cada uma (tela, TQS, Windows) | PLOTDES L38 a L56 | Fora do catálogo: A127 |
| (sem chave) | Cores misturadas ou sobrepostas; suprimir data e hora de identificação | PLOTDES L57, L58 | Não |
| (sem chave) | Negrito, itálico e sublinhado por fonte | PLOTDES L59 a L85 | Em parte: A90, A99 |
| (sem chave) | Corretores de largura e altura de 152 fontes no PDF | PDFPAR L4 em diante | Não |

### Emissão

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | PDF: embutir fontes, gravar textos como linhas, omitir o nome do cliente | PDFPAR L1 a L3 | Não |
| (sem chave) | Comprimentos de plotagem ou arquivo BVBS para máquinas de corte e dobra | DESARM L312 | Não |
| `CODPROJ`, `CODPAV`, `CODELEM`, `NUMPLA`, `REVISAO` | Campos pré-definidos do nome do desenho: título, prefixo, número de caracteres, sufixo | NMCARQ (Pré-Definidos) | Não |
| `Agente`, `Fases`, `Qualificação`, `Anotações`, `Estado do elemento`, `Planos de projeção`, `Localização`, `Setor` | Campos variáveis do nome, cada um com a lista de códigos de três letras | NMCARQ (Variáveis) | Não (em parte: `SIGLAS_PAVIMENTO`, `estructo/modelo/__init__.py:313`) |
| `-` e a composição | Separadores fixos e a ordem dos campos no nome do desenho | NMCARQ (Fixos, Composição) | Não |

## B.14 Interface e aparência e Preferências do usuário

### Unidades (Interface)

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| `[MED]`, `[ARE]`, `[VFO]`, `[INE]`, `[FOR]`, `[MOM]`, `[FLN]`, `[FAR]`, `[PES]`, `[ANG]` e mais 24 categorias | Categorias de grandeza e as unidades de cada uma com o fator de conversão (34 categorias, 181 unidades, inclusive imperiais) | UNIDADESX | Fora do catálogo: `GRANDEZAS` em `estructo/unidades.py:41-57` (14 grandezas) |
| `IDENT`, `SUFIXO` | Nome do perfil de unidades | UNIDPROJX-TQS L21, L22 | Fora do catálogo: `PERFIS` (TQS, SI), A29 |
| `GEOMEDIT`, `AREAGEO`, `GEOMVOL`, `INERCIAGEO`, `MODRESIS`, `INERCIAPM`, `MODRESISPM`, `ANGULO`, `CURVAT`, `METALCOMPR`, `GEOMFIRE` | Geometria: unidade e casas mínimas e máximas | UNIDPROJX-TQS [Geometria] | Fora do catálogo: A29 (em parte) |
| `MODULRESIST`, `MODULO`, `PESOESP` | Material | UNIDPROJX-TQS [Material] | Fora do catálogo: A29 |
| `MASSA`, `FORCA`, `FORCALIN`, `FORCAREA`, `MOMENTO`, `MOMMETRO` | Massa e força | UNIDPROJX-TQS [Massa / Força] | Fora do catálogo: A29 (em parte) |
| `TEMPO`, `VELOCIDADE`, `ACELERACAO`, `FREQUENCIA`, `VELANGULAR` | Movimento | UNIDPROJX-TQS [Movimento] | Não |
| `VARTEMP`, `COEFDT` | Temperatura | UNIDPROJX-TQS [Temperatura] | Não |
| `MOEDA` | Moeda | UNIDPROJX-TQS [Moeda] | Não |
| `DIAMETROARM`, `AREAARM`, `DESARMESPACA`, `DESARMCOTRAI`, `DESARMCOMPRF`, `DESARMCOMPRR`, `DESARMCOTFAI`, `PESOARM`, `PESOARMDISTR`, `AREAARMDIST`, `UNIDDISTR`, `TAXAARMAD`, `DESARMCOMPRC`, `ALONGACOMODA` | Armadura e desenho de armação | UNIDPROJX-TQS [Armadura] | Fora do catálogo: A29 (só `comprimento_armadura`) |
| `PERIMFOR`, `AREAFOR`, `VOLUMEFOR`, `TAXACONCR`, `TAXAFORMAS`, `TAXAACOARE`, `TAXAACOARV` | Fôrmas e índices de consumo | UNIDPROJX-TQS [Fôrma] | Não |
| `GEOMPORTIC`, `INERCIAPOR`, `DESLOCPOR` | Grelha e pórtico | UNIDPROJX-TQS [Grelha / Pórtico Espacial] | Fora do catálogo: A29 (em parte) |
| `FORCAPC`, `MOMENTOPC` | Planta de cargas | UNIDPROJX-TQS [Planta de cargas] | Não |
| `COTAGENS`, `ALTURASZ`, `ALTURATXT`, `GEOMDESEN`, `ESPESSPEN` | Cotagem, plotagem e desenho | UNIDPROJX-TQS [Cotagem], [Plotagem / Desenho] | Em parte: `cota_unidade` (A90) |
| `FISSURACAO`, `COEFMOLAR`, `COEFMOLAT`, `RIGIDEZ`, `TENSOESNOR`, `TENSOESSOLO`, `TENSCALPIL`, `CRVSOLO`, `TEMPOFIRE`, `PORCENT`, `ADIMENSIONAL`, `ADMLAMBDA`, `ADMKAPPA` | Outros e adimensionais | UNIDPROJX-TQS [Outros], [Adimensionais] | Fora do catálogo: A29 (em parte: pressão, adimensional) |

### Aparência e preferências

| Chave TQS | O que é | Origem | Equivalente no Estructo |
|---|---|---|---|
| (sem chave) | Cores das cargas por área e lineares (10 cores de cada) | DESFOR L248 a L270 | Não (Aparência) |
| (sem chave) | Cor fixa dos desenhos de referência; cor dos elementos do piso de cima | DESFOR L121, L149 | Em parte: A38 (Vizinho) |
| (sem chave) | Contorno auxiliar das lajes: espessura em pixels e cor | DESFOR L233, L234 | Não (Aparência) |
| (sem chave) | Diagramas coloridos: quais esforços, espessura, divisões, legenda, dica, regra de cores | PARVIS L87 a L99 | Não (Aparência) |
| (sem chave) | Manter arquivos para reanálise | CRITPOR L113 | Não (Interface) |
| (sem chave) | Tabelas de alojamento de armadura da escada: 27 pares bitola e espaçamento no positivo, 24 no negativo | CRITESC L18 a L121 | Não (Preferências: o par do `bitolas_disponiveis` por elemento) |
| (sem chave) | Tabela de folga por diâmetro de tubo para furos | PARFOR L230 a L248 | Não (Preferências) |
| (sem chave) | Bitola mínima para desenhar no pilar | DESPIL L24 | Não |
| (sem chave) | Bitolas disponíveis de cada sistema | PRJ-0000 de vigas, pilares, lajes, blocos e sapatas (listas de 5 a 25 mm perto do início) | `bitolas_disponiveis` (lista única; o TQS tem uma por sistema). Posição exata pede print |

## B.15 Arquivos posicionais, sem nomes

Registrados como **posicionais, sem nomes: precisam de print da janela de critérios do sistema**. Nenhum valor deles foi
interpretado. As contagens são de valores separados por espaço e são aproximadas, porque há campos de largura fixa
colados (por exemplo `1.15N00`).

| Arquivo | Linhas | Valores (aprox.) | Cadeias de indicadores de um dígito | Chaves do gerenciador que apontam para ele |
|---|---|---|---|---|
| `VIGAS/PRJ-0000.INS` | 159 (1 em branco) | 3 089 | linha 3, 256 dígitos | 18 (`VIG_*`), sem posição; há um byte nulo perto do fim do arquivo |
| `PILAR/PRJ-0000.INS` | 142 | 775 | linha 3, 150 dígitos | 17 (`PIL_*`) e 1 no `.INSPD` (`PIL_K83`), sem posição; rótulos só nas linhas 125 e 127 |
| `LAJES/PRJ-0000.INL` | 334 (21 em branco) | 887 | linha 3, 110 dígitos; linha 21, 60 dígitos | 10 (`LAJ_*`), sem posição; há cordoalhas CP190 e um nome de arquivo de concreto no meio |
| `FUNDAC/PRJ-0000.INB` | 153 (8 em branco) | 919 | linha 3, 50 dígitos; linha 21, 50 dígitos | 8 (`BLO_*`); 3 deles batem pelo rótulo com linhas 107, 108 e 110; os outros, sem posição. Linhas 1 a 98 sem rótulo |
| `FUNDAC/PRJ-0000.INP` | 70 (12 em branco) | 558 | linha 3, 50 dígitos | 6 (`SAP_*`), sem posição. Linhas 1 a 28 sem rótulo |
| `NGE/PLANTAS.DAT` | 123 (9 em branco) | 205 | nenhuma | Nenhuma; só os nomes dos formatos de folha e das máscaras aparecem em texto |

As chaves `VIG_K*`, `PIL_K*` e `LAJ_K*` sugerem uma ligação com as cadeias de indicadores da linha 3, mas isso não foi
deduzido nem testado: decifrar o arquivo sem descrição é proibido (CLAUDE.md). Os prints resolvem.

## B.16 Arquivo não encontrado

O arquivo de critérios do editor de vigas protendidas (VPRO) não foi encontrado em `SUPORTE`. Os outros arquivos de
texto pedidos na primeira versão deste inventário chegaram em 13/11/2026 e estão nas seções B.3, B.11, B.13 e B.14.

---

# O que só fica claro com print

Tirar no TQS V22 (o mesmo dos arquivos), num edifício novo com os critérios de fábrica, uma captura por aba, com a janela
inteira visível. Se o editor tiver um botão que imprime ou lista os critérios em texto, a listagem substitui os prints
daquele sistema; ela fica no `estructo-baselines`, não neste repositório.

1. **TQS Vigas › Editor de critérios de projeto (arquivo PRJ-nnnn.INSV) › todas as abas.** O arquivo tem 159 linhas e
   cerca de 3 090 valores sem nome, e o `VIG_K116` tem rótulos diferentes no gerenciador e no perfil de norma.
2. **TQS Pilar › Editor de critérios de projeto (PRJ-nnnn.INSP) › todas as abas, inclusive a de desenho (INSPD).** São
   142 linhas e 775 valores sem nome; só duas linhas têm rótulo.
3. **TQS Lajes › Editor de critérios de projeto (PRJ-nnnn.INL) › todas as abas, inclusive as de protensão.** São 334
   linhas sem nome, com cordoalhas no meio, e nada diz quais valores são de concreto armado e quais de protensão.
4. **TQS Fundações › Blocos › Editor de critérios (PRJ-nnnn.INB) › as abas de cálculo e de detalhamento.** As linhas 1
   a 98 não têm rótulo; as 99 a 153 têm e não precisam de print.
5. **TQS Fundações › Sapatas › Editor de critérios (PRJ-nnnn.INP) › as abas de cálculo e de detalhamento.** As linhas 1
   a 28 não têm rótulo; as 29 a 70 têm.
6. **Edifício › Dados do edifício › abas Gerais, Modelo e Cargas.** Doze critérios do gerenciador (`EDI_*`) ficam no
   `EDIFICIO.BDE`, que não veio na cópia.
7. **Gerenciador de critérios › Análise estrutural › Grelha › Lajes maciças › Espaçamento de barras em X e em Y.** O
   `LAJEPLAN.DAT` tem dois pares de espaçamento (0 e 35 cm) e só a janela mostra qual vale (D-18).
8. **Plotagem › editor dos formatos de planta (o que grava o `PLANTAS.DAT`) › cada formato da lista.** O arquivo é
   posicional: 123 linhas e 205 valores sem nome; só os nomes dos formatos aparecem.
9. **Só se a licença tiver o módulo de vigas protendidas: editor de critérios de vigas protendidas (VPRO) › todas as
   abas.** O arquivo dele não foi encontrado em `SUPORTE`, e a categoria Protensão nova depende dele.

---

# Decisões que este inventário pede ao Eng. Rodrigo

- **Escopos novos:** o catálogo não tem "usuário" (preferência da máquina, 28 itens da Parte A) nem "projeto" (valores
  guardados no `Projeto`, 14 itens). Proposta: acrescentar os dois a `ESCOPOS`, com projeto entre escritório e edifício.
  Fica para decidir onde entra o usuário: numa preferência de tela ele deve vencer o escritório; num critério de
  engenharia, não.
- **Categoria Protensão** no grupo Elementos, separada de Vigas (B.4), conforme o pedido de manter concreto armado e
  protendido em módulos distintos.
- **Arquivos próprios como tipo:** os conjuntos grandes (esquema de plotagem com 59 partes, catálogo de armação, layers do
  CAD, estilos de anotação) entram na Central como categoria (P.8d) e não como centenas de critérios soltos.
- **Versão de referência dos prints:** os arquivos são do V22; a referência de paridade passou à V26.8.42 em 13/11/2026.
  Proponho prints do V22, para casar com os arquivos, e conferência dos padrões na V26 só nos itens que entrarem no
  catálogo.

---

Decisão do Eng. Rodrigo em 13/11/2026 (D-269): as quatro propostas acima foram aceitas; na última, os padrões de
referência são os da V26.8.42 (oficial) e os prints serão tirados na V26; os arquivos da V22 lidos aqui servem só de
apoio.

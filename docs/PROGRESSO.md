# Progresso do Estructo

Diário das iterações, mais recente no topo. Cada entrada: data, item, o que mudou, testes,
pendências. Itens `[validação]` terminam com `AGUARDA VALIDAÇÃO: ...`; a resposta do Eng. Rodrigo
é registrada logo acima, com data, como `VALIDADO por Eng. Rodrigo em <data>: <decisão>`.

---

## 05/11/2026 — D.4.1 Ajuda ⓘ e revisão de textos; C.9.7 Corte no desenho-modelo; isopletas digitalizadas
- Pedido do Eng. Rodrigo: revisão geral, textos objetivos, layout limpo, explicações longas num botão que abre ao passar o mouse (D.4). D.4.1: `estructo_ui/widgets/ajuda.py` (BotaoAjuda/com_ajuda: janela explicativa ao passar o mouse, clique e teclado, Esc só fecha a ajuda), `docs/interface/guia-de-textos.md`, revisão da janela Dados do edifício (grupo "Projeto (todos os edifícios)", faixas de uma linha, ids internos só no ⓘ). Prints `docs/capturas/D4/` e `D4-1.png`.
- C.9.7: corte esquemático no desenho-modelo enviado pelo Eng. Rodrigo (imagem fora do repositório): título, núcleo com nome e número do pavimento (0 na fundação), células laterais com paredes duplas, estreitamento acima do último Tipo, solo hachurado, fundação em blocos sobre estacas ou sapatas (seletor + preferência), cadeia de pés-direitos e marcadores "+61,35m"; traço fino de CAD após o Eng. Rodrigo achar a 1ª versão "grosseira"; seleção discreta; janela ampliada. Regras e hipóteses na D-07 (respondida pelo modelo, com hipóteses a conferir). Prints `docs/capturas/C9/` 53–72.
- Revisão independente: D.4.1 reprovado 1× (prints finais mostravam o corte antigo) e aprovado; C.9.7 reprovado 2× (Esc na janela ampliada prendia o corte) e aprovado (42fafbd); coordenador acrescentou deleteLater na janela ampliada (vazamento apontado pelo revisor).
- Isopletas da NBR 6123:1988 digitalizadas da figura enviada pelo Eng. Rodrigo, entregues só a ele (fora do repositório): 11 isopletas, precisão típica 15–25 km. A regra D-16 deixa muitas capitais sem sugestão; propostas a decidir: prolongar as linhas até o litoral e ajustar a regra para regiões de mesmo valor e além da isopleta de 30.
- Aguardam o Eng. Rodrigo: estilo do D.4.1 antes do D.4.2 (demais janelas); conferência da D-07; decisão sobre as isopletas.

## 05/11/2026 — Estado da fila: o que resta depende do Eng. Rodrigo
- Itens `[validação]` com material pronto e revisado, aguardando decisão: D.3 (aceite da interface), E.7 (tolerâncias, D-18 P1 bloqueante), E.7a (Adendo 1 ao ADR-0001), E.8 (roteiros dos casos CT, D-19).
- Bloqueados por acesso, não iniciados:
  - E.1 e E.2 (inventário e matriz dos projetos da família): os projetos estão em `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\`, que a sessão na nuvem não alcança (Remote Control não oferece pastas do NOTE-RODRIGO). Resolve com: liberar a pasta pelo Remote Control, rodar o agente localmente no Windows (`rodar-agente.ps1`), ou subir cópias limpas para um repositório privado.
  - E.4 (delta NBR 6118 2014→2026): falta o texto base da NBR 6118:2023 (só a Emenda 1:2026 foi fornecida; efeito registrado em `docs/normas/delta-6118-2023-em1-2026.md`).
  - E.9 (extratores das listagens do TQS): sem exemplos reais de listagens da V22 (nem o formato documentado), "listagens sintéticas" seriam inventadas; precisa de amostras no repositório privado `estructo-baselines` (CT-01 a CT-04 quando modelados) ou da descrição do formato.
  - E.10 (aceite do G00 e proposta do G01/G02): depende dos anteriores.
- Rede: domínios da TQS (docs., www., dl.tqs.com.br) e repositorio.ifg.edu.br bloqueados pela política do ambiente; liberar em Network access para reabrir as fontes do E.6.

## 05/11/2026 — E.8 [validação] Roteiros dos casos CT (material preparado)
- `docs/validacao/casos/`: roteiros CT-01 a CT-04 (balanços e torção; pórticos, giro e excentricidade; pórtico sob H e simetria; rótula, viga sobre viga-mola, diafragma e mecanismo CT04D) e calibradores CT-C1 a CT-C5 (trecho rígido/flexibilização, MULAXI, divisores de torção, laje lisa, Pórtico ELU × ELS), cada um com geometria, configuração no TQS (PC-NN, CRn), passo a passo em palavras próprias ("a conferir no TQS" sem fonte), listagens, grandezas com ids TOL-…, oráculo manual e rascunho de manifesto (estado rascunho, sem dado de execução, validado). Testes em `tests/test_roteiros_casos.py`.
- Oráculos refeitos à mão pelo revisor (batem até a 3ª/4ª casa) e conferidos pelo autor com um pórtico matricial próprio fora do repositório.
- Revisão independente: 1ª rodada REPROVADA (faltava mecanismo no CT-04, exigido pelo 19.3); 2ª rodada REPROVADA (manifesto chamava V4 a viga V1 do CT04D), corrigida pelo coordenador com teste.
- Item `[validação]`: fica `[ ]`. Os ids de tolerância dependem do E.7.

AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprovar (ou corrigir) os roteiros CT-01 a CT-04 e CT-C1 a CT-C5 em `docs/validacao/casos/` (geometrias, cargas, parâmetros fixados, grandezas e ids de tolerância) e responder à D-19 (em especial P1 modelagem dos casos elementares como edifício em Modelo IV, P2 força horizontal nos nós, P3 deformação por cortante no pórtico do TQS, P5, P6, P7, P9, P15, P16 e P17).

## 05/11/2026 — D.3 [validação] Aceite da interface (material preparado)
- `docs/TESTAR.md`, seção "Roteiro de aceite da interface (D.3)": 15 seções com passos verificáveis, caixas [ ] e referência aos prints; seção 13 com o que só se confere no Windows (escala 100/125/150 %, 1366×768, Segoe UI, dois monitores, fechar à força, LAYERST e isopletas reais); seção 14 com a decisão.
- 66 prints em `docs/capturas/D3/` (com README) e `docs/capturas/D3.png`; `tools/capturar.py --lote-d3` regera tudo isolando as preferências reais.
- `docs/interface/pendencias-conceito-a.md`: 14 itens bloqueados por ADR/etapa posterior, 22 melhorias visuais, 19 de comportamento, cada um com o item de origem.
- Defeitos achados no preparo e corrigidos (c90f1c2): C1 pesquisa sem lista de sugestões (e execução dupla ao escolher na lista); V7 botão de fechar dos painéis invisível; C2 "completo" mostrado com avisos.
- Revisão independente: 1ª rodada REPROVADA (título da seção 3 do roteiro apagado; faltava `D3.png`), corrigidos pelo coordenador; correções de código aprovadas.
- Item `[validação]`: fica `[ ]`; a tag `ui-a-aceito` só depois da decisão.

AGUARDA VALIDAÇÃO: Eng. Rodrigo seguir o "Roteiro de aceite da interface (D.3)" em `docs/TESTAR.md` no Windows (dois monitores, escala 100/125/150 %, atalhos no teclado ABNT2, recuperação após fechar à força, LAYERST.DAT reais e arquivo de isopletas do escritório), conferir os 66 prints de `docs/capturas/D3/` e `docs/interface/pendencias-conceito-a.md`, e decidir: aceitar a interface (tag `ui-a-aceito`), aceitar com correções (quais) ou não aceitar; e confirmar as decisões adotadas como recomendação (F11, pavimento padrão do Modelador, fechar a janela 3D devolve à divisão, D-14).

## 05/11/2026 — E.7 [validação] Proposta de tolerâncias (material preparado)
- `docs/validacao/TOLERANCIAS.md` (v1-proposta): 41 ids TOL-… por grandeza, com métrica da 19.2 (|E − T| ≤ atol + rtol·escala), atol/rtol, escala do lado do TQS, domínios ELEM, EDIF e ISOL, regras gerais R1–R12 (sem tolerância para sinal/convenção/unidade; só após compatibilizar; normalizar a base do TQS; nunca ajustar para passar), o que fazer quando falha. Nenhum valor numérico estava fixado no PLANEJAMENTO: todos são proposta.
- No domínio ISOL a ordem da 19.2 não é seguida (comprimento 0,5 % × área 2 %), declarado e justificado, com alternativa (comprimento 2 %).
- Revisão independente do material: 1ª rodada REPROVADA (afirmação de que a ordem valia em todos os domínios); 2ª rodada APROVADA (431f54b).
- Item `[validação]`: fica `[ ]` no ROADMAP. Pendência técnica: faltam as grandezas kN·m/m, cm²/m e Hz em `estructo.unidades` (D-18 P5) — item próprio.

AGUARDA VALIDAÇÃO: tolerâncias TOL-… v1-proposta em `docs/validacao/TOLERANCIAS.md` (aprovação por id ou em bloco) e respostas da D-18, com a P1 (resolução de impressão das listagens da V22) bloqueante, a P2 (inversão no ISOL) e a P3 (nível da flecha ELS).

## 05/11/2026 — C.12.3b Mapa de isopletas no editor de vento
- `estructo_ui/janelas/vento_mapa.py`, `estructo_ui/widgets/mapa_isopletas.py`, `estructo_ui/isopletas.py`: aba "Mapa de isopletas" no editor de vento e botão "Escolher no mapa…"; contorno das UFs (Natural Earth), isopletas do arquivo do escritório com valor em rótulo, zoom e arraste; clique mostra UF e V0 sugerido (regra conservadora D-16) ou "sem sugestão" com o motivo; "Usar este V0" só preenche o formulário (grava no OK, um desfazer). Só o caminho do arquivo vai para as preferências.
- Revisão independente: APROVADO (0f2d003, 950 testes). Prints `docs/capturas/C12/` 14–23 e `C12-mapa-isopletas.png` (só isopletas sintéticas).
- Pendências (não bloqueiam): importação recusada substitui os avisos do arquivo em uso pelos do recusado; texto da faixa achado por posição do QLabel; marcador cobre a sigla da UF.

## 05/11/2026 — E.6 Mapa dos parâmetros de calibração do TQS
- `docs/validacao/parametros-calibracao.md`: parâmetros por subsistema (PC-NN permanentes), com nome no TQS (ou "a conferir no TQS V22"), efeito, equivalente no Estructo (CRn/campo/—), registro no manifesto e grau de certeza (A oficial, B secundária, S suposição). Proposta dos calibradores CT-C1 a CT-C5 para o E.8.
- Limitação: os domínios da TQS (docs., www., dl.tqs.com.br) e repositorio.ifg.edu.br estavam bloqueados pela rede do ambiente; todas as fontes foram vistas só pelo resumo do buscador. Nenhum nome, caminho ou valor padrão conferido na V22.
- Para o Eng. Rodrigo: D-17 (8 perguntas, com prioridade para a divisão por 1,4 nas listagens, MULAXI, divisores de torção, módulo de elasticidade ELU/ELS e o que usar no CT-17).
- Revisão independente: 1ª rodada REPROVADA (grau de certeza com etiquetas inconsistentes e afirmações de maior impacto sem "a conferir" na linha); 2ª rodada APROVADA (c66fdc7).

## 05/11/2026 — C.14 Modelador
- Pedido do Eng. Rodrigo: ambiente de edição da planta ("Modelador") ocupando a maior área possível, com ribbon própria de inserção, e 3D em tela dividida ou em janela separada (outro monitor) enquanto a principal fica no Modelador.
- `estructo_ui/modelador.py` (RibbonModelador, AreaDesenho, JanelaVista3D, ContextoVistas, posicionar_janela): F11 ou "Abrir Modelador" (aba Modelagem) recolhe painéis e ribbon principal e restaura exatamente ao sair; ribbon do Modelador reaproveita os ids de lançamento das abas de elemento; seletor de pavimento (ocorrências do domínio, cota N.O); botão 3D com modos só planta, lado a lado, empilhados e janela própria (posição/monitor nas preferências, tela inexistente → principal). Vistas continuam "em construção — aguarda ADR (G02)".
- Decisões adotadas como recomendação (para revisão do Eng. Rodrigo): F11; entrar maximiza a janela; pavimento padrão = ocorrência mais baixa; fechar a janela 3D devolve à divisão; teclas P/V/L ainda em ids diferentes dos de lançamento (unificar quando houver lançamento real).
- Revisão independente: 1ª rodada REPROVADA (regressão: projeto com altura ausente travava a janela principal no seletor de pavimento); 2ª rodada APROVADA (4a0b37c, 936 testes). Prints `docs/capturas/C14/` 01–14 e `C14.png`.

## 05/11/2026 — C.12.3a Isopletas (domínio)
- Pedido do Eng. Rodrigo: clicar no mapa do Brasil, na região do projeto, e definir V0. A figura das isopletas da NBR 6123 não entra no repositório (direito autoral): o escritório digitaliza as isopletas do seu exemplar num arquivo próprio (formato em `docs/formatos/isopletas.md`), guardado fora do repositório.
- `estructo/cargas/isopletas.py` (leitor estrito; consulta: entre isopletas de valores diferentes adota o maior; sobre a linha, o valor dela; entre isopletas de mesmo valor, além da extremidade ou além da isopleta extrema: sem sugestão, V0 manual), `estructo/geografia.py` (distâncias e ponto em polígono, Snyder 1987 e O'Rourke 1998), `estructo/dados/brasil_ufs.geojson` (Natural Earth, domínio público, em LICENCAS.md). Testes com isopletas sintéticas no oceano.
- Revisão independente: 1ª rodada REPROVADA (inteiro gigante derrubava a leitura; "mesmo valor dos dois lados" adotava o valor da linha rotulado de conservador sem sê-lo); 2ª rodada APROVADA (568a3c3).
- Para o Eng. Rodrigo: D-16 (regra entre isopletas, fora da faixa, interior de regiões de mesmo valor).

## 05/11/2026 — E.3 Hardware de referência
- `tools/sistema.py`: coleta SO, CPU, RAM, GPU/VRAM, discos (marca o do projeto), monitores via Qt em processo separado, versões de software; Windows por PowerShell/CIM com reserva no wmic e tempo-limite; Linux por /proc, /sys, lspci, lsblk; sem dados pessoais (lista fechada de campos + sanitização). Seção nova em `docs/TESTAR.md` para rodar no Predator.
- Revisão independente: 1ª rodada REPROVADA (parser do wmic quebrava cada campo num item por causa do \r\r\n; testes simulavam saída limpa demais); 2ª rodada APROVADA (3e88f97).
- AGUARDA (não bloqueia): o Eng. Rodrigo rodar `python tools/sistema.py` no Predator, conferir e versionar `docs/hardware/<maquina>.md`. Caminho Windows testado só com saídas simuladas.
- Decisão a confirmar: modelo do monitor e versão do driver de vídeo são gravados (considerados não pessoais). Observação: usuário com nome igual a palavra de hardware apaga parte do modelo (lado seguro).

## 05/11/2026 — E.5 Protocolo TQS e manifesto de caso
- `docs/validacao/PROTOCOLO-TQS.md` (papéis e aprovações, versões do TQS, perfil de norma 19.1A, público × privado, ciclo do caso, estrutura do `estructo-baselines`, definição restrita de paridade declarada) e `estructo/validacao/manifesto.py` (esquema do manifesto de caso com leitura/gravação JSON estrita, estados, validação por caminho, hashes SHA-256; nenhum valor de tolerância ou de baseline), testes com manifestos fictícios.
- Hipóteses adotadas como recomendação: DUVIDAS D-15. O texto da D-15 entrou no commit e143b3f (do C.12.3a), e o commit 27d73f4 reordenou o DUVIDAS.
- O protocolo em si aguarda aprovação do Eng. Rodrigo (seção 9: amostragem da conferência, formato do relatório de comparação, publicação de comparações) — não bloqueia o restante.
- Revisão independente: APROVADO (27d73f4, 107 testes).
- Pendências (não bloqueiam): erro de chave repetida sem caminho completo; erros de cabeçalho param a leitura (registrar a exceção no protocolo); o comando de linha imprime "paridade declarada" mesmo sem conferir hashes (deve dizer "hashes não conferidos"); teste do SHA-256 não exercita `sha256_arquivo`; marca "(D-15)" faltando no protocolo para o VAL-00.

## 05/11/2026 — D.2.2 Tela das tabelas de camadas CAD
- `estructo_ui/janelas/camadas_cad.py` (aba Detalhamento, grupo "Exportação CAD"), `estructo_ui/camadas_cad.py`, `estructo_ui/tema/aci.py`: importar LAYERST.DAT escolhendo o tipo de desenho e a codificação, uma aba por tipo, regras com cor ACI (amostra aproximada + número), codificação usada e problemas da leitura com linha; linhas recusadas pedem confirmação; arquivo sem regra válida é recusado; remover pergunta antes. Só caminho e codificação ficam nas preferências; o arquivo nunca é gravado; arquivo sumido vira aviso. Fora do desfazer (preferência do usuário). Decisões em DUVIDAS D-14 (8).
- Revisão independente: APROVADO (bc31c0f, 723 testes). Prints `docs/capturas/D2/` 01–10 e `D2.png`.
- Pendências (não bloqueiam): reler/reabrir arquivo que passou a ter linhas recusadas não avisa na barra de estado; aba diz "(sem tabela)" quando o arquivo não tem regra válida; `addSpacing(12)` fora dos tokens; prints 08 e 10 iguais.

## 05/11/2026 — D.1 Janela de configurações
- `estructo_ui/preferencias.py` (QSettings, leitura tolerante), `estructo_ui/janelas/configuracoes.py` (abas Geral, Atalhos, Pastas, Recuperação automática), `estructo_ui/recuperacao.py` e `estructo_ui/janelas/recuperacao.py`; comando Configurações (Ctrl+,). Atalhos com detecção de conflito aplicados ao registro; pastas padrão nos diálogos; recuperação periódica com aviso na abertura.
- Revisão independente: 1ª rodada REPROVADA (perda de dados: cópia de uma sessão interrompida era sobrescrita e apagada pela sessão seguinte; além disso, descarte sem confirmação e salvar sobre original mais novo sem aviso); 2ª rodada APROVADA (bc31c0f, 723 testes). Prints `docs/capturas/D1/` 01–18 e `D1.png`.
- Decisões adotadas como recomendação e limitações: DUVIDAS D-14.
- Pendências (não bloqueiam): diálogo de fechar poderia dizer que a cópia aberta volta a ser oferecida; rever validade da presença quando houver processamento longo na linha principal; caixas padrão do Qt em inglês (falta carregar a tradução qtbase_pt_BR no app.py).

## 05/11/2026 — C.13.2 Janela de redução de sobrecarga
- `estructo_ui/janelas/reducao.py` (JanelaReducao), aberta pelo botão "Definir redução…" da aba Cargas; mesmo padrão do editor de vento (cópia, mesmo OK, um passo de desfazer). Redução desligada por padrão com faixa permanente da D-12; modelo NBR 6120:1980 carregável só para conferência (não liga nada); tabela pisos → % com origem por linha; exclusões por tipo e por pavimento; quadro por ocorrência (n, contribuintes, %, α, origem) vindo só do domínio; erros do domínio bloqueiam o OK.
- Decisão de tela: pavimento removido na janela do edifício sai das exclusões da redução, exceto id que já era desconhecido no arquivo original (a validação continua acusando).
- Revisão independente: 1ª rodada REPROVADA (resumo da aba Cargas desatualizado ao remover pavimento; id pendurado de pavimento criado e removido); 2ª rodada APROVADA (f5bdff6). Prints `docs/capturas/C13/` 01–13 (13 = correção do resumo) e `C13.png`.
- Pendências (não bloqueiam): em 1366×768 a coluna Origem da tabela editável fica cortada e a coluna da esquerda pede rolagem; aviso "Modelo… carregado" permanece depois de trocar as origens.

## 05/11/2026 — D.2.1 Leitor das tabelas de conversão de camadas (LAYERST.DAT)
- `estructo/exportacao/camadas_tqs.py`: leitor no formato da PLANEJAMENTO 13.5 (NOME, nível_TQS, campo3, cor), uma tabela por tipo de desenho escolhido pelo usuário (formas, armaduras), linha inválida vira problema com número da linha (nunca exceção por conteúdo), detecção explicada de codificação (BOM → ASCII → UTF-8 → cp1252), gravação sem troca silenciosa de caracteres.
- Arquivos sintéticos em `tests/dados/` com nomes e valores inventados (nenhuma tripla da 13.5); `.gitattributes` preserva fins de linha; `.gitignore` ignora o arquivo real em qualquer grafia.
- Hipóteses conservadoras (recusar o que não se entende) em DUVIDAS D-13, para o Eng. Rodrigo conferir com os dois arquivos reais; teste com os reais fica no repositório privado `estructo-baselines`.
- Revisão independente: 1ª rodada REPROVADA (número com milhares de dígitos derrubava a leitura; dados "sintéticos" copiavam valores reais da 13.5); 2ª rodada APROVADA (9c0b704).
- Próximo: D.2.2 (tela).

## 05/11/2026 — C.12.2 Editor de vento
- `estructo_ui/janelas/vento.py` (JanelaVento), aberto pelo botão da aba Cargas da janela Dados do edifício; dados com origem, direções (ângulo em °, Ca, largura), resultados por pavimento (cota N.O, z, S2, Vk, q em tf/m²) e forças por direção com total — tudo vindo de `estructo.cargas.vento`; faixa permanente "validado só contra os oráculos" (D-10, D-11); vento grava no mesmo OK/um passo de desfazer.
- Velocidade convertida só na tela (a tabela global de grandezas e o ADR-0001 não mudaram; decisão de incluir "velocidade" no ADR fica para o Eng. Rodrigo).
- Revisão independente: APROVADO (de31dcc, 619 testes; revisor conferiu à mão a linha da Cobertura e a força em X+ da captura). Prints `docs/capturas/C12/` 01–13 e `C12.png`.
- Pendências (não bloqueiam): avisos de origem faltando estão na tela e deveriam ir para `_validar_vento`; não há como apagar o vento de um edifício; Ae só em m²; falta o desenho em elevação com setas de vento e os casos de carga (WX+, WY+) do Conceito A.

## 05/11/2026 — C.13.1 Redução de sobrecarga (domínio)
- Feito em paralelo com o C.12.2 (tela do vento, ainda `[ ]`), fora da regra do "primeiro `[ ]`", porque os dois não se tocam (domínio × tela) e o Eng. Rodrigo pediu para seguir sem parar.
- `estructo/normas/reducao_6120.py`, `estructo/cargas/reducao_sobrecarga.py`, `Edificio.reducao_sobrecarga`: redução desativada por padrão (0 %), tabela editável com origem por linha, tabela da NBR 6120:1980 2.2.1.8 só como modelo para conferência (não ativa nada), exclusões por tipo (padrão Térreo, Cobertura, Outro) e por pavimento, contagem de pisos acima do lance de pilar. Oráculos manuais refeitos pelo revisor.
- Decisões adotadas como recomendação (D-12, para o Eng. Rodrigo): edição 2019 a conferir (fontes secundárias indicam os mesmos números da 1980), exclusões padrão, regra do conjunto contínuo de pisos não excluídos, cobertura fora da contagem.
- Revisão independente: APROVADO (56b5aa7, 600 testes no commit).
- Próximo: C.12.2 (em andamento) e C.13.2.

## 05/11/2026 — C.11 Abas Reservatórios e Muros de arrimo
- Abas entre Fundações e Protensão (ordem aprovada); cada uma com Lançar e Editar "em construção" (sem efeito no modelo nem no desfazer) e atalho para os critérios do seu tipo (ids próprios `reservatorios.criterios` e `muros.criterios`, mesma ação de `abrir_criterios(tipo)`).
- Revisão independente: APROVADO (ae01f51, 570 testes). Prints em `docs/capturas/C11/` 01–10 e `C11.png`.
- Pendências (não bloqueiam): ícones próprios de reservatório e muro (hoje emprestados); a busca de comandos lista dois comandos para os mesmos critérios.

## 05/11/2026 — C.10.2 Aba Critérios e janela por tipo de elemento
- Aba "Critérios" logo depois de Projeto, com "Critérios do projeto" e um botão por tipo de elemento (8 tipos); `JanelaPrincipal.abrir_criterios(tipo, codigo)`.
- Janela de critérios: lista lateral de tipos com contagem ("nenhum critério ainda" nos tipos vazios, "campo inválido" com ícone em seção escondida), pesquisa por código ou nome, código CR na primeira coluna; comportamento do C.7 preservado (testes antigos só com índices deslocados). Atalho por tipo no resumo da aba Critérios da janela Dados do edifício. Estilo de botão desabilitado no tema.
- Além do texto do item (leve, aceito pela revisão): pesquisa e atalho por tipo. Print 14 (caixa "Biblioteca aberta com avisos", pendência do C.10.1b) foi recomposto fora da tela com o título e o texto exatos capturados da chamada real (procedimento em `tools/capturar.py`).
- Revisão independente: APROVADO (346cf06, 561 testes). Prints em `docs/capturas/C10/` 01–19 e `C10.png`.
- Pendências (não bloqueiam): `assert` de módulo em `ribbon.py`; resumo da janela do edifício mostra "—" para tipos sem critérios; terceira coluna do grupo "Por tipo de elemento" desalinhada.

## 05/11/2026 — C.12.1 Vento (NBR 6123:1988): dados, S1, S2, S3, Vk, q e forças por pavimento
- `estructo/normas/vento_6123.py` (tabelas 1 e 3, S1 de 5.2 a e c, S2 = b·Fr·(z/10)^p, Vk = V0·S1·S2·S3, q = 0,613·Vk² em kPa, Fa = Ca·q·Ae), `estructo/cargas/vento.py` (por pavimento e por direção), `Edificio.vento` com origem dos valores; arquivo provisório lê/grava (vento ausente abre como nenhum).
- Oráculos manuais passo a passo (ex.: IV-B, z = 30 m: S2 = 0,9556198, Vk = 38,22479 m/s, q = 895,676 N/m²; forças em X+ somando 291,44381 kN), refeitos pelo revisor.
- Decisões adotadas como recomendação (para o Eng. Rodrigo revisar): D-09 nível do terreno = Fundação ou menor nível, com campo opcional; D-10 edição 2023 da NBR 6123 a conferir e transcrição das tabelas 1 e 3 (revisor conferiu com a 1988); D-11 hipóteses (z < 5 m usa 5 m, acima de zg é erro, q no topo da faixa de influência — conservador, decidir antes de comparar com o TQS —, categoria/classe únicas, convenção de ângulo, S1 de talude informado).
- Revisão independente: APROVADO (commit 0b98589; 544 testes no commit).
- Pendências (não bloqueiam): exigir/avisar origem de largura, categoria, classe e grupo S3; aviso quando o terreno fica acima de todos os pavimentos; reescrever descrições dos grupos 4 e 5 do S3 com mais distância do texto da tabela; trocar "seção 4" pelo subitem de Fa ao resolver a D-10.
- Próximo: C.12.2 (tela do vento), em paralelo com C.10.2 (revisão), C.11 e C.13.1.

## 05/11/2026 — Instrução do Eng. Rodrigo: seguir sem parar
- "Pode seguir para os próximos itens sem parar. Caso alguma decisão dependa de mim, registre, adote a recomendação e siga para o próximo item, depois reviso tudo."
- Como aplicar: decisões pendentes vão para DUVIDAS (com a recomendação adotada marcada como tal) e para a entrada do item no PROGRESSO; itens `[validação]` têm o material preparado e registrado com `AGUARDA VALIDAÇÃO`, ficam `[ ]` e o trabalho segue para o próximo item.

## 05/11/2026 — C.10.1b Flecha por elemento e códigos CR
- Decisões do Eng. Rodrigo: critérios por elemento (D-06 respondida) e códigos curtos CR1, CR2… (numeração global permanente; "C30" colidiria com classe de concreto).
- Mapa: CR1 γc, CR2 γs, CR3 γf, CR4 rigidez de pilares, CR5 rigidez de vigas, CR6 rigidez de lajes, CR7 limite de γz, CR8 flecha em lajes (chave antiga), CR9 flecha em vigas (nova). Registro congelado reescrito uma vez por decisão explícita; daqui em diante só cresce.
- Formato provisório (projeto e biblioteca) na versão 2: só arquivos versão 1 copiam a sobrescrita da flecha para vigas, com aviso (mostrado ao abrir projeto e ao aplicar biblioteca).
- Ordem do fluxo invertida por engano: o item foi marcado `[x]` no commit 7707fa4 antes da revisão; a revisão independente rodou em seguida e APROVOU. Testes: 502 passando.
- Pendências (não bloqueiam): teste de biblioteca com versão desconhecida; captura da caixa "Biblioteca aberta com avisos" (entra nos prints do C.10.2).
- Próximo: C.10.2.

## 05/11/2026 — Decisões do Eng. Rodrigo e C.9.6 remoção da cota de referência
- Decisões: D-05 respondida (Modelo IV padrão); posição das abas Critérios, Reservatórios e Muros de arrimo aprovada; D-07 mantém o corte provisório até o modelo dele; D-06 respondida: critérios por elemento (flecha separada para vigas e lajes, item C.10.1b, em andamento); códigos dos critérios no formato CR1, CR2… (escolhido entre opções, porque "C30" colidiria com classe de concreto).
- Texto base da NBR 6118:2023 ainda não chegou (a pasta `D:\OneDrive\PROJETOS\.NORMAS` não é acessível pela sessão na nuvem; Remote Control não oferece pastas do NOTE-RODRIGO). D-01, D-02 e D-04 seguem abertas.
- C.9.6 (9b70171): `Projeto.cota_referencia` removido do domínio, do assistente Novo projeto e do inspector; arquivo antigo abre, valor ≠ 0 gera aviso de leitura (caixa, barra de estado e Ocorrências); leitura continua estrita para os demais campos. Prints 47–52 em `docs/capturas/C9/`.
- Revisão independente: APROVADO. Testes: 489 passando no commit.
- Pendências (não bloqueiam): redação da D-08 ainda cita "comentário de `Projeto.cota_referencia`" (hoje é o comentário de remoção); abrir arquivo com cota descartada não marca o projeto como alterado (o arquivo em disco mantém o campo até salvar).
- Próximo: C.10.1b (em andamento), depois C.10.2.

## 05/11/2026 — NBR 6118:2023/Em1:2026 e C.9.5 classe de consequência e vida útil
- O Eng. Rodrigo forneceu a Emenda 1:2026 (o PDF não entra no repositório). A NBR 6118:2026 é a 2023 + Emenda 1. Efeitos registrados, sem texto da norma, em `docs/normas/delta-6118-2023-em1-2026.md`; D-01, D-02 e D-04 continuam abertas (a Emenda não altera os itens usados; falta o texto base da 2023). 15.7.3 novo afeta PIL-001 (proposta de aviso para edifícios com menos de 4 pavimentos).
- Complemento à D-08: a cota absoluta é a do nível osso da estrutura (N.O); rótulos da tela atualizados (9c341dd).
- C.9.5, decisão do Eng. Rodrigo de adotar classe de consequência e vida útil: domínio (d40dead) em `estructo/normas/consequencia_6118.py` e `Edificio` (classe CC3 padrão, ATP com responsável e dispensa só em CC1/CC2 com justificativa, vida útil 50 anos com aviso se diferente; perfil 2014 sem regras normativas, com integridade); tela (2e259d9) com o grupo na aba Gerais. Fixture do teste C.9.3 passou a preencher o avaliador da ATP (isola o aviso novo; nenhuma expectativa mudou). O 6.2.2 (partes com vida útil diferente) não gerou regra.
- Revisão independente: APROVADO. Testes: 480 passando. Prints 38–46 em `docs/capturas/C9/`.
- Para o Eng. Rodrigo confirmar: no perfil 2014 também não valem o erro de dispensa sem justificativa e o aviso de vida útil; vida útil sem limite superior (só aviso).
- Pendências (não bloqueiam): setas do campo de vida útil mal desenhadas (primeiro QSpinBox; estilizar no tema); linha de pendências mostra só erros (avisos como ATP sem responsável e vida útil ≠ 50 não aparecem nela); `atp_dispensada` não booleano vindo do arquivo vira False em silêncio; aba Gerais larga demais em 1920×1080.
- Próximo: C.10.2.

## 05/11/2026 — C.9.3 e C.9.4 Fundação inicial, cota absoluta e campos de identificação
- Decisões do Eng. Rodrigo: corpos e juntas na aba Modelo; edifício novo começa com "Fundação" de pé-direito 0,00 m; botão para definir a cota absoluta pelo corte esquemático, demais cotas acompanham; Z global = cota absoluta do editor do edifício, elevação na exportação IFC (D-08 respondida; `Projeto.cota_referencia` só informativa, manter ou remover pendente); entram título do edifício, número do projeto, descrição e datas de criação/alteração.
- C.9.3 (0f497f0): `novo_edificio`, `TIPO_FUNDACAO`, altura 0 só para Fundação (uma repetição), `Edificio.definir_cota_absoluta` (translação, oráculo manual 812,40 − 8,76 = 803,64), `titulo`, `descricao`, `criado_em`, `modificado_em`, `Projeto.numero`, `marcar_alteracao_edificio`.
- C.9.4 (5a74df5): botão "Definir cota" e clique sobre a cota no corte, diálogo com conversão na borda, tudo no mesmo OK/um desfazer; campos novos nas abas Gerais e Gerenciamento; `edificio()` parte de cópia do original (nenhum campo perdido). Dois testes de tela que esperavam "Térreo" inicial atualizados pela decisão, citada nos testes. Prints 30–36 em `docs/capturas/C9/`, `C9.png` atualizada.
- Revisão independente: C.9.3 e C.9.4 APROVADOS. Testes: 429 passando.
- Pendências (não bloqueiam): regerar o print 31 (seta "▶" no nível errado, capturado antes de um ajuste); `assert` em código de produção em `edificio.py`; mensagem de altura negativa na Fundação; `edificio_alterado` sem `strip`; `_ordem_vertical` só com float.
- Próximo: C.10.2.

## 05/11/2026 — C.9 Janela "Dados do edifício" e C.10.1 códigos dos critérios
- Pedidos do Eng. Rodrigo nesta data (com print de referência do TQS, que não entra no repositório): janela de configuração do edifício com corte esquemático, norma, Modelo IV/VI, pavimentos e níveis, atalho para critérios, materiais, cobrimentos, cargas (vento e redução de sobrecarga); aba Critérios no ribbon com critérios por tipo de elemento e identificação única; abas Reservatórios e Muros de arrimo. Viraram os itens C.9 a C.13 e a ordem das abas no PLANEJAMENTO 3 (posição das três abas novas: proposta a confirmar).
- C.9.1: `Edificio.modelo_estrutural` (IV/VI), padrão IV como hipótese (DUVIDAS D-05).
- C.9.2: `estructo_ui/janelas/edificio.py` refeita; corte em `estructo_ui/widgets/corte_esquematico.py` com estilo trocável, provisório até o modelo do Eng. Rodrigo (D-07); editores de materiais e durabilidade viraram widgets reutilizáveis; `AplicarDadosEdificio` grava tudo num passo; comando Novo edifício. Captura `docs/capturas/C9.png` e 29 etapas em `docs/capturas/C9/`.
- C.10.1: `codigo` e `tipo_elemento` em cada critério (GER, EST, VIG, PIL, LAJ, FUN, RES, MUR + 3 dígitos), registro congelado em teste. Flecha l/250 como um critério só em Lajes (D-06). O código fica em coluna própria; o texto de origem não muda (redação do C.10 corrigida no ROADMAP após a revisão).
- Revisão independente: C.9.1 e C.9.2 aprovados; C.10.1 reprovado só pela redação do ROADMAP ("na origem"), corrigida.
- Testes: 346 passando.
- Para o Eng. Rodrigo decidir: D-05 (modelo padrão), D-06 (flecha), D-07 (desenho do corte); campos que faltam no domínio para a aba Gerais (título do edifício separado do nome, número do projeto, descrição livre, datas de criação/alteração); corpos e juntas dentro da aba Modelo; edifício novo começa com Térreo na cota 0.
- Pendências (sugestões da revisão, não bloqueiam): renomear corpo desfaz a ligação das juntas (vem do C.3; OK não bloqueia com erro de validação); cota/altura inteira no arquivo vira pendência falsa; revisão do projeto sobe 3–4 vezes por OK; textos antigos "Durabilidade e incêndio" na janela do edifício; sugestão de cota de novo pavimento deveria vir do domínio; aviso quando a norma da janela do edifício difere da gravada ao abrir critérios; colunas cortadas na aba Materiais; rolagem na aba Cobrimentos em 768 px.
- Próximo: C.10.2.

## 05/11/2026 — Revisão independente de C.6 a C.8
- 1ª rodada REPROVADA (5 defeitos), 2ª rodada APROVADA. Commits 3c7f363 (domínio) e 538b54a (telas).
- C.6: tela mostra cobrimento de concreto armado e protendido (antes só armado, contra a segurança em projeto protendido); origem do protendido em contato com o solo com controle rigoroso mantém a marca de hipótese conservadora; TRRF fora da lista preservado; TRRF booleano é erro. Nota da tabela 7.2 sobre 45 mm no pilar junto à fundação registrada na D-02 (pendente).
- C.7: coluna "Unidade" na lista de critérios; aviso de valores por edifício/pavimento legível.
- C.8: objetos acrescentados pela biblioteca recebem id novo (antes podiam repetir id do projeto); leitura estrita (tipos, catálogo, faixa, repetições, UTF-8) e qualquer erro vira mensagem; "Serão invalidados" só considera o que muda e inclui materiais (`afetados_por_aplicacao`).
- Prints das etapas em `docs/capturas/revisao-C6-C8/` (regra nova: prints de etapas em `docs/capturas/<item>/`). Capturas C6, C7 e C8 atualizadas. Testes: 300 passando.
- Regras novas do Eng. Rodrigo nesta sessão: prints das etapas da interface; publicar o ramo de trabalho após cada commit (nunca na main nem forçado).
- Para o Eng. Rodrigo decidir (não bloqueia): material novo ou substituído pela biblioteca invalida todos os resultados (hipótese conservadora, `RESULTADOS_MATERIAL`).
- Sugestões em aberto (não bloqueiam): faixas de critérios permitem ir abaixo do padrão da norma sem aviso (`estructo/criterios.py`); sobrescritas órfãs ao excluir edifício/pavimento; registrar traceback em log no `except Exception` da abertura de biblioteca; origens longas cortadas nas colunas (texto completo no tooltip).
- O patch de D.1 citado na pausa (`/mnt/project-files/estructo/wip/`) não está acessível nesta sessão: D.1 recomeça do zero.
- Próximo: D.1.

## 05/11/2026 — Pausa (sessão na nuvem trocada a pedido do Eng. Rodrigo)
- Próxima sessão começa por: (1) revisão independente de C.6 a C.8 (não chegou a terminar; C.6 já está na main sem revisão); (2) D.1.
- D.1 em andamento, fora do repositório: `/mnt/project-files/estructo/wip/D1-configuracoes-em-andamento.patch` (aplicar com `git apply`). Tem `estructo_ui/preferencias.py` (Preferencias em QSettings, leitura tolerante), `estructo_ui/janelas/configuracoes.py` (abas Geral, Pastas e recuperação, Atalhos com conflito detectado) e a ligação na janela principal (comando programa.configuracoes, temporizador de recuperação, `salvar_recuperacao`, `arquivos_de_recuperacao`, perfil padrão no assistente de novo projeto). Falta: importar QTimer na janela principal, usar as pastas padrão nos diálogos de arquivo, apagar a cópia de recuperação ao salvar, avisar na abertura se há cópias, testes, captura D1.

## 05/11/2026 — C.8 Bibliotecas do escritório
- `estructo/modelo/biblioteca.py`: biblioteca = materiais + critérios de escopo escritório (os de edifício e pavimento dependem de ids e não viajam). Arquivo `*.estructo-biblioteca.json` provisório, gravação atômica, leitura estrita (campo desconhecido, versão diferente ou critério fora do escopo escritório é erro). `comparar` lista novo/substitui/igual; `aplicar` devolve listas novas: material com o mesmo nome é substituído mantendo o id do projeto, os que a biblioteca não traz ficam.
- `estructo_ui/janelas/biblioteca.py`: janela de antes/depois (unidades do perfil do projeto) com os resultados que serão invalidados; Aplicar só habilita se algo muda; um passo de desfazer. Grupo "Biblioteca" no ribbon (Aplicar biblioteca, Salvar como biblioteca).
- Captura `docs/capturas/C8.png`. Testes: 260 passando.
- Pendência: pasta padrão das bibliotecas entra nas configurações (D.1).
- Próximo: D.1.

## 05/11/2026 — C.7 Critérios como objeto
- `estructo/criterios.py`: catálogo com padrão, faixa, unidade, item da norma, escopos permitidos e resultados afetados (γc, γs, γf, redução de rigidez de pilares, vigas e lajes, limite de γz para nós fixos, flecha visual l/250). `valor_efetivo` segue padrão → escritório → edifício → pavimento → elemento, com texto de origem (escopo, alvo, autor, data). `afetados` lista o que é invalidado. Padrões da 2014 também no perfil 2026 (DUVIDAS D-04).
- Domínio: `Criterio` passa a ser a sobrescrita (chave, valor, escopo, alvo, autor, data); validação acusa chave desconhecida, escopo não permitido, valor fora da faixa, alvo inexistente e sobrescrita repetida.
- `estructo_ui/janelas/criterios.py`: lista com valor efetivo, padrão, faixa, item e de onde vem; sobrescritas do critério selecionado por escopo; "Ao aplicar, serão invalidados: ..."; norma do projeto com aviso quando o perfil 2014 (só validação) é escolhido. Comando Critérios do ribbon e duplo clique no nó; o nó mostra quantas sobrescritas há e ganha o filho "Durabilidade e incêndio".
- Escopo "elemento" existe no domínio e no cálculo do valor efetivo, mas a tela só oferece escritório, edifício e pavimento até haver elementos no modelo.
- Captura `docs/capturas/C7.png`. Testes: 252 passando.
- Próximo: C.8.

## 05/11/2026 — C.6 Durabilidade e incêndio
- `estructo/normas/durabilidade_6118.py`: CAA I a IV, cobrimento nominal por elemento (laje, viga/pilar, em contato com o solo; concreto armado e protendido) pela tabela 7.2, Δc = 5 mm com controle rigoroso (7.4.7.4), classe mínima de concreto pela tabela 7.1. Valores da 2014 também no perfil 2026 (DUVIDAS D-02); concreto protendido em contato com o solo usa hipótese conservadora marcada na origem.
- Domínio: `RegiaoDurabilidade` (CAA, controle rigoroso, cobrimento do usuário por elemento com justificativa obrigatória) e `Incendio` (TRRF, origem do TRRF, método). Validação: região sem nome, CAA desconhecida, cobrimento alterado sem justificativa (erro); concreto abaixo da classe mínima da pior CAA, TRRF ausente ou sem origem (aviso). Arquivo provisório lê e grava os dois.
- `estructo_ui/janelas/durabilidade.py`: tabela de regiões, cobrimento da norma com o item e campo "substituir por", TRRF com origem, faixa dizendo que a verificação em incêndio (NBR 15200) ainda não existe. Comandos Durabilidade e Incêndio do ribbon e duplo clique em "Critérios" abrem a janela; OK com um passo de desfazer.
- Correções da revisão de C.4/C.5 (commit anterior): origem "usuário" em material novo editado, troca de forma limpa overrides e guarda parâmetros, unidades da seção pelo perfil do projeto, Eci marcado como referência com Ecs do usuário, 50 < fck < 55 rejeitado (DUVIDAS D-03); oráculos novos para fctk, fronteira C50/C55, Iy/Iz/J da seção L e J da T.
- Captura `docs/capturas/C6.png`. Testes: 225 passando.
- Pendências: conferência humana dos números transcritos das tabelas 7.1 e 7.2 (D-02) e da decisão sobre fck 50–55 (D-03).
- Próximo: C.7.

## 05/11/2026 — C.5 Seções
- `estructo/geometria/secoes.py`: formas retangular, T, L e circular; área, centroide, Iy, Iz e Iyz por fórmulas de polígono (exatas); J de retângulo pela fórmula de Roark (tab. 10.7, erro < 1 %), de círculo exato, de T e L pela soma de retângulos, marcada como aproximada. Oráculos à mão: retângulo 20×60 (A 0,12 m², Iy 0,0036, Iz 0,0004, J 0,00126434 m⁴), quadrado frente a 0,1406·a⁴ (Saint-Venant), círculo d 40, T (A 0,18, zc 0,216667, Iy 0,00615, Iz 0,0046 m⁴) e L (Iyz −0,0015 m⁴).
- Unidades novas `area_secao` (cm²) e `inercia` (cm⁴) nos perfis de apresentação.
- `estructo_ui/janelas/secoes.py`: lista de seções, forma com só os parâmetros dela, prévia desenhada em escala com centroide, propriedades calculadas e campo "substituir por" com origem identificada; OK com um passo de desfazer. Nó "Seções" na árvore.
- Captura `docs/capturas/C5.png`. Testes: 190 passando.
- Próximo: C.6.

## 05/11/2026 — C.4 Materiais
- `estructo/normas/materiais_6118.py`: Eci e Ecs (8.2.8, com αE por agregado e αi), fct,m, fctk,inf e fctk,sup (8.2.5), Es (8.3.5), pesos específicos (8.2.2 e 8.3.3), categorias CA-25/50/60. Fórmulas da NBR 6118:2014; no perfil 2026 a origem avisa que falta conferir (DUVIDAS D-01). Oráculos à mão: C30 granito Eci 30672,46 e Ecs 26838,40 MPa; C25 basalto Eci 33600 MPa; C60 Eci 41611,9 MPa; fct,m C30 2,896 e C70 4,586 MPa.
- Domínio: `Material.agregado`; validação acusa fck fora de C20 a C90 (8.2.1), agregado desconhecido e nome repetido.
- `estructo_ui/janelas/materiais.py`: tabela de materiais (γ em tf/m³ no perfil TQS), quadro de valores efetivos com a origem de cada valor, módulo em branco = norma, valor digitado vira "usuário"; biblioteca padrão (C25 a C40, CA-50, CA-60) só com o que falta; OK com um passo de desfazer. Árvore lista os materiais; duplo clique abre.
- Captura `docs/capturas/C4.png`. Testes: 172 passando.
- AGUARDA (não bloqueia): DUVIDAS D-01, conferir na NBR 6118:2026 os itens 8.2.2, 8.2.5, 8.2.8 e 8.3.5.
- Próximo: C.5.

## 05/11/2026 — C.3 Edifício e pavimentos
- Domínio: `Corpo` e `Junta` (ENT-02) no edifício; `Edificio.instancias()` expande as repetições (repetição k na cota c + (k−1)·h, oráculo manual no teste); `instancias_de()` diz quais ocorrências mudam com o tipo (ENT-03); `encadear_cotas()`; validação acusa pavimento que invade o de cima (erro) e vão entre pavimentos (aviso), corpos repetidos e juntas inválidas.
- `estructo_ui/janelas/edificio.py`: janela com nome e uso, tabela de pavimentos de cima para baixo (nome, tipo, cota, altura, repetições), quadro "Instâncias" do pavimento selecionado, adicionar acima, remover, recalcular cotas, corpos e juntas. Edita uma cópia; OK aplica com um passo de desfazer (`SubstituirEdificio`, mantém IDs).
- Árvore: nó Pavimentos lista edifícios e pavimentos (com ×N); duplo clique ou Projeto > Edifício/Pavimentos abre a janela.
- Arquivo provisório lê corpos e juntas (campos novos com padrão; arquivos antigos continuam abrindo).
- Captura `docs/capturas/C3.png`. Testes: 155 passando.
- Próximo: C.4.

## 05/11/2026 — C.2 Novo projeto, salvar e abrir
- `estructo_ui/janelas/projeto.py`: assistente "Novo projeto" em 4 páginas curtas (identificação e primeiro edifício; local; unidades, norma, norte, origem e cota de referência; resumo com pendências). Tudo pode ficar em branco: o projeto nasce incompleto e o resumo mostra o que falta.
- Descrição declarativa do projeto (ENT-01) para o inspector, ligada ao domínio por `estructo_ui/adaptador.py` (chave → caminho do atributo, com conversão de lista de autores).
- Janela: Novo (Ctrl+N), Abrir (Ctrl+O) e Salvar (Ctrl+S) funcionam pelo registro de comandos; título com `*` quando há alteração não salva; pergunta antes de descartar (novo, abrir, fechar); arquivo inválido mostra o motivo e não troca o projeto aberto.
- Barra de estado e painel Ocorrências mostram as pendências da validação ("Projeto incompleto • N pendência(s)").
- Testes rodam com as caixas de diálogo neutralizadas (`tests/conftest.py`), para nunca travarem.
- Captura `docs/capturas/C2.png`. Testes: 143 passando.
- Próximo: C.3.

## 05/11/2026 — C.1 Modelo de domínio mínimo
- `estructo/modelo/`: Obra, Projeto, Edifício, Pavimento, Material, Seção e Critério como dataclasses, em unidades internas (m, MPa, kN/m³, rad); IDs UUID persistentes; `Projeto.revisao` com `registrar_alteracao()`; `validar()` devolve problemas (erro ou aviso) com o caminho do campo; projeto com erro é "incompleto", mas pode ser salvo.
- `estructo/modelo/arquivo_provisorio.py`: JSON identificado como provisório (`formato`, `versao_formato`, aviso), leitura estrita (campo desconhecido ou versão diferente = erro claro) e gravação atômica.
- Critério guarda só o item da norma em `referencia`, nunca o texto.
- Testes: 19 novos (validação campo a campo, ida e volta pelo arquivo, arquivo estranho recusado). Total 135.
- Próximo: C.2 (assistente Novo projeto, ligando salvar/abrir na janela).

## 05/11/2026 — Revisão do lote B (B.1 a B.6)
- Revisor independente; corrigido:
  - leitura de números: "1.500" e formas iguais (podem valer 1,5 ou 1500) agora são recusadas com pedido de esclarecimento; "1_000", "1,234.5" e milhar fora do lugar são inválidos;
  - redigitar o valor exibido (10 kN mostrado como "1,02 tf") não conta como alteração nem regrava 10,003 kN (campo e tabela comparam o que se vê);
  - atalhos de uma tecla (P, V, L) só valem com o foco nas vistas, para não roubar digitação em tabelas e listas;
  - escolha sem valor ou com valor fora das opções mostra "(não definido)" ou "(X fora das opções)" em vez de quebrar o inspector;
  - campo misto apagado volta a "(vários)"; tabela aceita célula numérica vazia (exceto coluna obrigatória); `sync()` ao restaurar atalhos; ícones claros em 2× para alta densidade; abas de vista sem botão de fechar até existirem vistas reais.
- Fica para a D.1: os campos seguirem o perfil de unidades escolhido no projeto (hoje usam o padrão TQS).
- Testes: 116 passando.

## 05/11/2026 — B.6 Inspector genérico
- `estructo/propriedades.py` (domínio): `Propriedade` e `DescricaoObjeto` declarativos (texto, número com grandeza, escolha, calculado), com validação da descrição e `valores_comuns` para seleção múltipla.
- `estructo_ui/inspector.py`: monta grupos recolhíveis, campos da B.5, valores calculados como texto não editável e Aplicar/Cancelar a partir da descrição; nenhuma tela por objeto.
- Janela principal: a seleção na árvore aparece no inspector; Aplicar grava pela pilha de desfazer (um passo por aplicação) e atualiza árvore, título e barra de estado. Hoje só o nó do projeto tem propriedades (nome e unidades de apresentação, provisório até a C.1); os demais nós avisam que os dados entram na Fase C.
- Pendência: trocar o perfil de unidades muda a barra de estado, mas os campos ainda usam o perfil padrão (TQS). A troca em todos os campos entra com as configurações (D.1).
- Lição: `qtbot.keyClicks` aborta com caracteres fora do ASCII (assert do QtTest); testes com acento usam `setText` + `textEdited`.
- Captura `docs/capturas/B6.png`. Testes: 103 passando.
- Próximo: C.1 (revisão do lote B.4 a B.6 antes).

## 05/11/2026 — B.5 Componentes de entrada
- `estructo/unidades.py` (domínio, sem Qt): grandezas com unidade interna do ADR-0001, fatores de conversão (tf→kN com g = 9,80665), perfis de apresentação "TQS" (padrão: tf, tf·m, tf/m, tf/m², seções em cm) e "SI"; leitura e escrita de números no padrão brasileiro. Testes com oráculos calculados à mão (1 tf = 9,80665 kN; 1 kgf/cm² = 98,0665 kPa; 300 kgf/cm² = 29,41995 MPa).
- `estructo_ui/entrada.py`: `CampoNumerico` (unidade fora do campo, conversão na borda, mínimo/máximo e validação extra, erro com ícone e texto, "(vários)" para seleção múltipla), `CampoEscolha` (com estado misto), `BarraAplicarCancelar` (Aplicar só com tudo válido e algo alterado, motivo escrito), `TabelaEditavel` (colunas declaradas, unidade no cabeçalho, célula inválida com ícone, fundo e dica).
- Hipótese registrada: "30.672" é lido como 30672 (ponto de milhar, padrão brasileiro); "2.5" e "0.125" como decimais.
- Amostra atualizada; captura `docs/capturas/B5.png`. Testes: 94 passando.
- Próximo: B.6.

## 05/11/2026 — B.4 Sistema de comandos
- `estructo_ui/comandos.py`: registro central (id, rótulo, ícone, aba, grupo, atalho). Ribbon, botões da barra superior, pesquisa e atalhos passam por `RegistroComandos.executar`; comando sem ação avisa "em construção".
- Pesquisa na barra superior (Ctrl+F) com sugestões; Enter executa o primeiro achado; a pesquisa ignora acento e caixa ("consistencia" acha "Consistência do modelo").
- Atalhos padrão: Ctrl+N/O/S, Ctrl+Z/Y, Ctrl+F, P (pilar), V (viga), L (laje). Configuráveis por usuário (`QSettings`, chave `atalhos/<id>`), com recusa de conflito e "restaurar padrão". A tela de edição dos atalhos fica na D.1.
- `estructo_ui/desfazer.py`: `AlterarValor` sobre `QUndoStack`; alterações do mesmo alvo num mesmo gesto se fundem (arrastar contínuo = um desfazer). Botões desfazer/refazer habilitam conforme a pilha.
- Testes: 47 passando.
- Próximo: B.5.

## 05/11/2026 — B.3 Painéis acopláveis e layout salvo
- Painéis movíveis, flutuantes, fecháveis e redimensionáveis (`QDockWidget`). Layout (geometria e estado) salvo ao fechar, por usuário do Windows (`QSettings`, registro HKCU\\Software\\EstructoCalc\\Estructo), e restaurado ao abrir. `VERSAO_LAYOUT` descarta layouts de versões antigas.
- Aba Projeto, grupo Programa: "Painéis" (mostrar/ocultar cada painel) e "Restaurar layout padrão".
- Trocar de aba do ribbon não mexe na seleção da árvore (teste).
- Os testes usam configurações temporárias (`tests/conftest.py`), para nunca sobrescrever o layout real.
- Testes: 34 passando.
- Próximo: B.4.

## 05/11/2026 — B.2 Janela principal
- `estructo_ui/janela_principal.py`: barra superior azul-marinho (obra, ambiente atual que acompanha a aba, salvar, desfazer, refazer, pesquisa de comandos), ribbon, painel Projeto com árvore (Critérios, Materiais, Pavimentos, Vistas, Ações, Modelo analítico, Resultados, Pranchas), duas áreas de vistas lado a lado (Planta e 3D, vazias com aviso âmbar "em construção"), Propriedades à direita, Ocorrências/Processamento/Comandos embaixo, barra de estado (estado do modelo, linha de comando, coordenadas, unidades tf·m·cm, capturas).
- `estructo_ui/ribbon.py`: ribbon próprio (ADR-0002) montado de uma descrição declarativa; abas na ordem do PLANEJAMENTO; comandos grandes e pequenos em até 3 linhas por coluna, grupos com nome e separador. Comando ainda sem ação registra "em construção" no painel Comandos e na barra de estado.
- Comparação com `design/conceitos/estructo-modelagem-clara-v01.png`: mesma composição. Diferenças conhecidas: a barra de título do Windows continua nativa (a faixa azul-marinho fica logo abaixo dela); ícones próprios mais simples; abas das abas Vigas a BIM têm só um grupo por enquanto.
- Captura `docs/capturas/B2.png`. Testes: 28 passando.
- Próximo: B.3.

## 05/11/2026 — B.1 Tema visual
- `estructo_ui/tema/`: tokens de cor, tipografia e espaços amostrados de `design/conceitos/estructo-modelagem-clara-v01.png`; folha de estilo Qt gerada só dos tokens; 38 ícones SVG de traço fino desenhados para o projeto (sem dependência externa); `tema/qt.py` aplica o tema (estilo Fusion + QSS).
- Desvio do Conceito A: o verde-petróleo do botão principal passou de `#24928A` para `#1E7F78`, porque texto branco sobre a cor original tem contraste 3,8:1, abaixo de 4,5:1 (WCAG 2.1 AA). O sublinhado da aba e a seleção nas vistas mantêm as cores da imagem.
- Página de amostra `python -m estructo_ui.amostra_tema`; captura `docs/capturas/B1.png` (gerada por `tools/capturar.py`, Qt offscreen; no Windows a fonte será Segoe UI).
- Testes: 19 passando (tokens, contraste com oráculo WCAG, ícones SVG válidos, QSS só com tokens, amostra abre).
- Próximo: B.2.

## 05/11/2026 — A.3 validada
- VALIDADO por Eng. Rodrigo em 05/11/2026: ADR-0001 e ADR-0002 aprovados, com o ajuste pedido de apresentar força em tf como no TQS (núcleo continua em kN).
- Próximo: B.1.

## 05/11/2026 — A.3 Decisões que a interface precisa [validação]
- `docs/decisoes/ADR-0001-unidades.md` (Proposto): kN, m, kN·m, kPa internos; MPa para resistências e módulos; mm para armadura e detalhamento; rad internos; apresentação configurável (cm, tf, kgf, kgf/cm², graus) convertida só nas bordas, com teste dimensional; tf→kN com g = 9,80665.
- `docs/decisoes/ADR-0002-toolkit-interface.md` (Proposto): PySide6 com Qt Widgets (LGPL-3.0), ribbon próprio alimentado pelo registro de comandos, `QDockWidget` e `QUndoStack`; renderer 3D fica para o G02.
- `docs/inventario/LICENCAS.md`: dependências em uso e candidatas com licença e compatibilidade com GPL-3.0.
- Sem código novo; suíte continua com 3 testes passando.
- AGUARDA VALIDAÇÃO: Eng. Rodrigo aprovar (ou corrigir) o ADR-0001 (unidades) e o ADR-0002 (PySide6 + ribbon próprio).

## 05/11/2026 — A.2 Atalho de teste
- `Abrir Estructo.cmd` chama `iniciar.ps1`: confere Git e Python 3.13 (`py -3.13` ou `python`), faz `git pull --ff-only` se não houver alterações locais, cria o `.venv` na primeira vez, reinstala dependências só quando o hash de `requirements*.txt` muda, roda a suíte e avisa em vermelho se falhar, abre o app com `pythonw`. Opção `-Versao <tag|main>` e `-SemTestes`.
- Roteiro em `docs/TESTAR.md`.
- **Pendência:** os scripts PowerShell não puderam ser executados na sessão na nuvem (Linux, sem PowerShell). A conferência real é o primeiro duplo clique do Eng. Rodrigo; qualquer erro volta como correção.
- Próximo: A.3.

## 05/11/2026 — A.1 Esqueleto do repositório
- Pacotes `estructo/` (domínio, `__version__ = 0.1.0.dev0`) e `estructo_ui/` (janela principal vazia), `app.py`, `pytest.ini`, `requirements.txt` (PySide6-Essentials 6.12.0) e `requirements-dev.txt` (pytest 9.2.0, pytest-qt 4.5.0), CI em `windows-latest` com Qt `offscreen`.
- Testes: 3 passando (versão, janela abre, `estructo/` não importa Qt). Executado na sessão na nuvem (Linux, Qt offscreen); o CI confirma no Windows.
- Escolhido `PySide6-Essentials` (sem os módulos extras de 3D e web) até o ADR do renderer no G02.
- Próximo: A.2.

## 05/11/2026 — Preparação dos agentes
- Criados `CLAUDE.md`, `docs/ROADMAP.md` (ordem: interface primeiro, decisão do Eng. Rodrigo em
  05/11/2026), `.claude/agents/` (dev-interface, engenheiro-estrutural, integrador, revisor),
  `.claude/commands/avancar.md`, `.claude/settings.json` e `rodar-agente.ps1`.
- Referências de interface do Conceito A copiadas para `design/conceitos/` com descrição em
  `design/conceitos/README.md`.
- Próximo item: A.1 (esqueleto do repositório).

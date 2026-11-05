# Como testar o Estructo no seu PC

## Uma vez só
1. Instalar o [Git](https://git-scm.com/download/win) e o [Python 3.13](https://www.python.org/downloads/) (marcar "Add python.exe to PATH" e manter o "py launcher").
2. Clonar o repositório: `git clone https://github.com/rodrigobispoeng-a11y/estructo.git Estructo_v0.1`.

## A cada etapa
- Dar **duplo clique em `Abrir Estructo.cmd`**. Ele:
  1. baixa a versão mais recente do GitHub (`git pull`), a menos que haja alterações locais;
  2. cria o ambiente `.venv` na primeira vez e reinstala as dependências só quando elas mudam;
  3. roda os testes e avisa em vermelho se algum falhar;
  4. abre o Estructo.
- A versão do código aparece na janela do atalho (ex.: `g00-aceito-3-gab12cd`).

## Voltar para uma versão aceita
No PowerShell, na pasta do Estructo:
- `.\iniciar.ps1 -Versao g00-aceito` (ou outra marca `*-aceito`);
- `.\iniciar.ps1 -Versao main` para voltar à mais recente.

## Registrar o hardware de referência (Predator)
Uma vez no notebook de referência (e de novo se trocar RAM, disco, driver de vídeo ou Windows).
Com o notebook **na tomada** e o monitor que será usado nas medições conectado, no PowerShell
(5.1 ou 7), na pasta do Estructo, depois de abrir o Estructo ao menos uma vez (para existir a `.venv`):
1. `.venv\Scripts\python tools\sistema.py --stdout` e conferir na tela (leva alguns segundos);
2. `.venv\Scripts\python tools\sistema.py` grava `docs\hardware\acer-predator-<modelo>.md`;
3. conferir no arquivo: modelo, Windows, CPU, 16 GB de RAM, RTX 3070 com 8 GB de VRAM, escala
   do monitor e o plano de energia (o ideal é "Alto desempenho" ou o modo Turbo do PredatorSense
   durante as medições);
4. abrir o arquivo e confirmar que não aparece seu nome, o nome do computador nem caminhos
   `C:\Users\...` (o script já remove; é só uma conferência) e enviar o arquivo ao agente
   (ou anexar à conversa) para ele entrar no repositório no próximo commit.

Opções: `--saida arquivo.md` grava em outro lugar; `--nome escritorio-01` escolhe o nome do
arquivo (segunda máquina, sem GPU dedicada, do G14V); `--sem-qt` pula os monitores.

## Roteiro de aceite de cada etapa
Cada item `[validação]` de aceite traz aqui o roteiro: o que clicar e o que conferir.

## Roteiro de aceite da interface (D.3)
Aceite das Fases B a D (shell do Conceito A, janelas de entrada de dados e configurações). Marque
`[x]` no que conferiu; no que não deu certo, deixe `[ ]` e escreva ao lado o que viu (ou mande um
print). As capturas de referência de cada passo estão em `docs/capturas/D3/` (o número entre
parênteses, ex. (D3-27), é o da captura). O que ainda falta em relação ao Conceito A está em
`docs/interface/pendencias-conceito-a.md` e **não** é motivo de recusa por si só; o aceite é sobre o
que foi entregue funcionar e estar claro.

Lembretes:
- Nenhuma tela mostra resultado de engenharia validado. Vento e redução de sobrecarga mostram valores
  do domínio com faixa âmbar "validado só contra os oráculos dos testes"; planta e 3D estão "em
  construção — aguarda ADR (G02)". Lançar viga/pilar/laje etc. responde "comando em construção".
- O arquivo de projeto ainda é o **provisório** (JSON identificado como tal), até o ADR de
  persistência do G01. Não use em projeto real.
- Preferências (layout, atalhos, pastas, caminhos do LAYERST e das isopletas) ficam no registro do
  Windows, em `HKCU\Software\EstructoCalc\Estructo`; nunca no projeto.

### 0. Preparação
- [ ] Abrir pelo `Abrir Estructo.cmd`: a janela do atalho mostra a versão e "testes OK" (sem vermelho).
- [ ] Ter à mão: os dois `LAYERST.DAT` do escritório (formas e armaduras), o arquivo de isopletas
      digitalizado (se já existir; formato em `docs/formatos/isopletas.md`) e, se possível, um segundo
      monitor ligado.

### 1. Janela principal e ribbon (D3-01 a D3-15)
- [ ] Ao abrir, sem projeto: faixa azul-marinho com "ESTRUCTO | Sem projeto | Modelagem", salvar,
      desfazer/refazer (desabilitados) e "Pesquisar comando (Ctrl+F)"; árvore à esquerda; Planta e 3D
      lado a lado com o aviso âmbar "em construção"; Propriedades à direita; Ocorrências, Processamento
      e Comandos embaixo; barra de estado com "Nenhum projeto aberto", Comando, X/Y/Z, unidades
      tf · m · cm e Capturas. (D3-01)
- [ ] O ribbon tem **13 abas**, nesta ordem: Projeto, Critérios, Modelagem, Vigas, Pilares, Lajes,
      Fundações, Reservatórios, Muros de arrimo, Protensão, Análise, Detalhamento, BIM. (D3-03 a D3-15)
- [ ] Clicar em cada aba: a aba ativa fica em negrito com sublinhado verde-petróleo e o nome dela
      aparece na faixa superior, ao lado da obra.
- [ ] Passar o mouse sobre um botão do ribbon: a dica mostra o nome e, se houver, o atalho.
- [ ] Aba Vigas → "Lançar viga": aparece "Lançar viga: comando em construção" no painel Comandos e na
      barra de estado; nada muda no projeto (o título não ganha `*`). (D3-18)
- [ ] Trocar de aba com um item selecionado na árvore: a seleção não se perde.

### 2. Painéis e layout (D3-17)
- [ ] Arrastar o painel Projeto para a direita, deixar Propriedades flutuando e fechar Processamento.
- [ ] Projeto → Programa → "Painéis": o menu lista os 5 painéis com a marca de visível; reabrir o
      Processamento por ele. (D3-17)
- [ ] Fechar o programa e abrir de novo: o layout volta como foi deixado.
- [ ] Projeto → "Restaurar layout padrão": volta ao layout de D3-02.
- [ ] Redimensionar os painéis pelas bordas; a área central acompanha.
- [ ] No cabeçalho de cada painel aparecem dois botões com ícones da família do programa: destacar
      (quadrado tracejado) e fechar (×), legíveis com a janela ativa (D3-64). Fechar some com o painel;
      ele volta pelo menu Painéis.

### 3. Pesquisa de comandos e atalhos (D3-19, D3-20, D3-49)
- [ ] Ctrl+F põe o cursor na pesquisa.
- [ ] Digitar "consistencia" (sem acento) e Enter: executa "Consistência do modelo" (em construção).
      (D3-20)
- [ ] Digitar "criterios" (sem acento): a lista de sugestões abre embaixo do campo com os comandos de
      critérios, os que começam pelo texto primeiro (D3-19). Setas para escolher e Enter (ou clique)
      executa o comando **uma vez só**; o campo fica vazio. Texto sem achado ("xyzzy") fecha a lista.
- [ ] Atalhos padrão: Ctrl+N (novo), Ctrl+O (abrir), Ctrl+S (salvar), Ctrl+Z/Ctrl+Y (desfazer/refazer),
      Ctrl+, (configurações), F11 (Modelador). Testar cada um **no teclado ABNT2** do notebook e do
      teclado externo (o Ctrl+, depende da posição da vírgula).
- [ ] P, V e L só valem com o foco na Planta/3D: com o cursor num campo de texto ou tabela, digitar
      "P" escreve a letra e não dispara "Pilar".

### 4. Assistente Novo projeto (D3-21 a D3-24)
- [ ] Ctrl+N abre o assistente em 4 páginas: Identificação, Local, Unidades/norma/referencial, Resumo.
- [ ] Deixar tudo em branco e avançar: o resumo lista as pendências e o projeto pode ser criado
      incompleto; a barra de estado diz "Projeto incompleto • N pendência(s)".
- [ ] Preencher obra e edifício e ir ao resumo: só avisos (ATP, TRRF) → o resumo **não** diz "Tudo certo";
      mostra "Dados do projeto completos, com N aviso(s)" com ícone âmbar (D3-66). Depois de criar, a
      barra de estado diz o mesmo, "… em Ocorrências" (D3-65).
- [ ] Preencher obra, autores e edifício; escolher perfil de unidades SI na página 3; criar: a barra
      de estado mostra as unidades do perfil escolhido.
- [ ] Não existe mais o campo de cota de referência (decisão D-08; a cota vem do editor do edifício).
- [ ] Ctrl+S salva; o título perde o `*`. Fechar com alteração não salva pergunta antes de descartar.
- [ ] Abrir (Ctrl+O) um arquivo que não é do Estructo: aparece o motivo e o projeto aberto não muda.

### 5. Inspector e desfazer (D3-16)
- [ ] Clicar no nó do projeto na árvore: o inspector mostra grupos recolhíveis (Identificação,
      Local, Unidades e norma) com "Nada alterado", Cancelar e Aplicar desabilitado. (D3-16)
- [ ] Mudar o nome da obra: Aplicar habilita; aplicar muda o nome na faixa e na árvore; Ctrl+Z
      desfaz num passo só; Ctrl+Y refaz.
- [ ] Digitar um número inválido num campo numérico (ex.: "1.500"): o campo mostra ícone e texto de
      erro (não só cor) e o Aplicar diz o motivo.

### 6. Dados do edifício (D3-25 a D3-35)
- [ ] Projeto → "Novo edifício": abre a janela já com o pavimento "Fundação", pé-direito 0,00 m. (D3-35)
- [ ] O corte esquemático fica fixo à esquerda em todas as abas; zoom + / − / enquadrar funcionam.
- [ ] Aba **Gerais**: nome, título, uso, descrição, número do projeto; norma do projeto (escolher o
      perfil 2014 mostra o aviso "só validação"); classe de consequência (CC3 padrão), responsável
      pela ATP, dispensa só em CC1/CC2 e com justificativa; vida útil 50 anos (outro valor dá aviso).
      (D3-25)
- [ ] Aba **Modelo**: Modelo IV (padrão) / VI com aviso "análise ainda não implementada"; corpos e
      juntas. (D3-26)
- [ ] Aba **Pavimentos**: adicionar acima e abaixo, remover, recalcular cotas; o corte acompanha a
      tabela; selecionar um "Tipo ×10" mostra as 10 instâncias com as cotas. (D3-27)
- [ ] **Definir cota**: ligar o botão, clicar no Térreo do corte, informar 812,40 m: todas as cotas
      se deslocam do mesmo valor, as alturas não mudam, e o texto verde confirma. (D3-33, D3-34)
- [ ] Aba **Materiais** e aba **Cobrimentos e incêndio**: mesmas tabelas das janelas próprias
      (seção 7). (D3-28, D3-29)
- [ ] Aba **Cargas**: botões "Editor de vento…" e "Definir redução…" com o resumo ao lado. (D3-30)
- [ ] Aba **Critérios**: resumo por tipo de elemento; o atalho abre a janela de critérios no tipo
      escolhido. (D3-31)
- [ ] Aba **Gerenciamento**: somente leitura, com datas de criação e alteração. (D3-32)
- [ ] OK grava tudo num passo: um Ctrl+Z desfaz todas as mudanças da janela; Cancelar não muda nada.
- [ ] Duplo clique num pavimento da árvore abre a mesma janela.

### 7. Materiais, seções, durabilidade, critérios e bibliotecas (D3-36 a D3-41)
- [ ] **Materiais** (Projeto → Materiais): cada valor efetivo com a origem (item da norma ou
      "usuário"); módulo em branco = norma; "biblioteca padrão" acrescenta só o que falta; fck fora de
      C20–C90 é recusado. (D3-36)
- [ ] **Seções**: retangular, T, L, circular com prévia desenhada; propriedades calculadas; campo
      "substituir por" marca a origem como usuário. (D3-37)
- [ ] **Durabilidade e incêndio**: regiões com CAA; cobrimento da norma com o item; substituir exige
      justificativa; TRRF com origem; faixa dizendo que a verificação em incêndio ainda não existe.
      (D3-38)
- [ ] **Critérios** (aba Critérios do ribbon): lista lateral por tipo (Gerais, Estabilidade global,
      Vigas, Pilares, Lajes, Fundações, Reservatórios, Muros de arrimo), coluna de código CR1, CR2…,
      valor efetivo, padrão, faixa, unidade, item e "de onde vem"; sobrescrever no escopo escritório,
      edifício ou pavimento; "Ao aplicar, serão invalidados: …"; pesquisa por código ou nome. (D3-39,
      D3-40)
- [ ] Os botões das abas Reservatórios e Muros de arrimo abrem os critérios do tipo certo.
- [ ] **Bibliotecas**: "Salvar como biblioteca" e depois "Aplicar biblioteca" num projeto com
      valores diferentes: a janela mostra antes/depois e o que será invalidado; Aplicar só habilita se
      algo muda; um Ctrl+Z desfaz. (D3-41)

### 8. Editor de vento e mapa de isopletas (D3-42 a D3-45)
- [ ] Dados do edifício → Cargas → "Editor de vento…": V0 com origem, S1 (plano/talude/vale),
      categoria e classe (com "Usar esta classe" pela maior dimensão), grupo S3, direções com ângulo,
      Ca e largura, cada um com origem. (D3-42)
- [ ] Resultados por pavimento (cota N.O, z, S2, Vk, q em tf/m²) e forças por direção com total
      aparecem só com os dados completos; a faixa âmbar diz que o cálculo foi validado só contra os
      oráculos. (D3-42, D3-43)
- [ ] Aba **Mapa de isopletas** sem arquivo: o Brasil com as UFs; clicar em Brasília mostra "UF: DF"
      e "Sem sugestão"; "Usar este V0" desabilitado. (D3-44)
- [ ] **No Windows, com o arquivo real de isopletas**: "Importar isopletas…", conferir norma, fonte,
      quem digitalizou, data e as linhas com os valores; clicar na cidade do projeto: V0 sugerido com
      a origem (maior valor entre as isopletas que cercam o ponto, D-16); "Usar este V0" só preenche o
      campo; nada grava até o OK do editor e o OK da janela do edifício. (D3-45 mostra o mesmo com o
      arquivo sintético)
- [ ] Clicar entre duas isopletas de mesmo valor ou fora da faixa: "sem sugestão" com o motivo.
- [ ] Fechar e reabrir o programa: o mapa relê o arquivo pelo caminho guardado; renomear o arquivo e
      reabrir: aparece o aviso de arquivo sumido.
- [ ] Conferir em 2 ou 3 cidades conhecidas se o V0 sugerido bate com a leitura que você faria na
      figura da norma (essa conferência é sua; a regra D-16 está em DUVIDAS).

### 9. Redução de sobrecarga (D3-46, D3-47)
- [ ] Dados do edifício → Cargas → "Definir redução…": desligada por padrão, tabela vazia, faixa
      âmbar da D-12. (D3-46)
- [ ] "Carregar modelo NBR 6120:1980 para conferência": preenche a tabela mas **não liga** a redução.
- [ ] Ligar, conferir as origens de cada linha: o quadro por ocorrência mostra n, contribuintes, %, α
      e origem; excluir um tipo ou um pavimento muda o quadro. (D3-47)
- [ ] Linha sem origem bloqueia o OK com o motivo escrito.

### 10. Configurações e recuperação automática (D3-48 a D3-52)
- [ ] Ctrl+, abre Configurações com as abas Geral, Atalhos, Pastas e Recuperação automática.
- [ ] **Geral**: perfil de unidades para projetos novos (o do projeto aberto aparece separado), idioma
      e tema (outros "em construção"). (D3-48)
- [ ] **Atalhos**: filtrar, escolher um comando, gravar um atalho novo; repetir um atalho existente
      mostra o conflito com ícone e texto e bloqueia o OK; "Voltar ao padrão" e "Restaurar todos os
      padrões" funcionam; depois do OK o atalho novo funciona na janela. (D3-49)
- [ ] **Pastas**: projetos, bibliotecas e exportações; os diálogos Abrir/Salvar passam a abrir nelas.
      (D3-50)
- [ ] **Recuperação automática**: ligada, intervalo de 10 min, pasta local (fora do OneDrive). Para o
      teste, pôr 1 min. (D3-51)
- [ ] **No Windows, fechar à força**: abrir um projeto, alterar algo, esperar passar o intervalo e
      encerrar o Estructo pelo Gerenciador de Tarefas ("Finalizar tarefa"). Abrir de novo: aparece o
      aviso com a cópia (obra, data, arquivo de origem); "Abrir selecionada" traz a alteração com o
      projeto marcado como alterado; salvar grava no arquivo original e apaga a cópia. (D3-52)
- [ ] Repetir e escolher "Decidir depois": a cópia continua e é oferecida na próxima abertura;
      "Descartar todas" pergunta antes de apagar.
- [ ] Com o original salvo depois da cópia (mais novo), abrir a cópia avisa antes de salvar por cima.
- [ ] Duas janelas do Estructo abertas ao mesmo tempo: uma não oferece as cópias da outra.

### 11. Camadas CAD — LAYERST.DAT (D3-53 a D3-56)
- [ ] Aba Detalhamento → "Camadas CAD": sem tabelas, com a explicação. (D3-53)
- [ ] **Com o arquivo real de formas**: tipo "Formas", codificação "Detectar automaticamente",
      importar; conferir a codificação detectada (deve ser cp1252 se houver acentos) e se as regras
      (camada, nível TQS, campo 3, cor ACI com amostra) batem com o arquivo. (D3-54 com o sintético)
- [ ] **Com o arquivo real de armaduras**: o mesmo na aba Armaduras. (D3-55)
- [ ] Linhas recusadas, se houver: a confirmação pergunta antes; os problemas aparecem com o número
      da linha. Conferir se cada recusa faz sentido (as hipóteses estão na D-13). (D3-56)
- [ ] Fechar e reabrir: as tabelas são relidas do caminho; o arquivo original não é alterado (data de
      modificação igual).
- [ ] "Remover tabela" pergunta antes e não apaga o arquivo.

### 12. Modelador e 3D em outro monitor (D3-57 a D3-61)
- [ ] F11 (ou Modelagem → "Abrir Modelador"): a janela maximiza, painéis e ribbon principal somem,
      aparece a ribbon do Modelador (Sair, Pavimento, Viga, Pilar, Laje, Fundação, Reservatório, Muro
      de arrimo, Eixos, Abertura, Selecionar, Medir, Capturas, 3D, Painéis); a faixa diz "Modelador".
      (D3-57)
- [ ] Seletor de pavimento lista as ocorrências (Tipo 1…Tipo 10 com a cota N.O); trocar atualiza o
      título das vistas.
- [ ] Botão 3D: alternar entre "Só planta", "Planta + 3D lado a lado", "Planta + 3D empilhados" e
      "3D em janela própria"; o texto do botão diz o modo. (D3-58 a D3-60)
- [ ] **No Windows, com dois monitores**: destacar o 3D, arrastar a janela 3D para o segundo
      monitor, sair e voltar do Modelador, fechar e reabrir o programa: a janela 3D volta no mesmo
      monitor e posição. (D3-61)
- [ ] Desligar o segundo monitor e abrir de novo: a janela 3D aparece na tela principal (não some fora
      da área visível).
- [ ] Fechar a janela 3D pelo X: o 3D volta para a divisão na janela principal.
- [ ] Os atalhos (Ctrl+S, F11, P/V/L) funcionam também com o foco na janela 3D.
- [ ] F11 de novo ou "Sair do Modelador": painéis, ribbon, aba e tamanho voltam exatamente como estavam.

### 13. Só no Windows real (não dá para conferir na sessão do agente)
- [ ] **Escala de tela** 100 %, 125 % e 150 % (Configurações do Windows → Tela): textos, ícones e
      tabelas nítidos, nada cortado; repetir com a janela principal no monitor de outra escala.
- [ ] **1366×768** (ou a menor resolução que vocês usam): a janela principal cabe sem rolagem
      horizontal; Dados do edifício, vento e redução cabem na tela (a coluna esquerda da redução pede
      rolagem, pendência conhecida).
- [ ] Fonte Segoe UI em todos os textos; acentos corretos.
- [ ] Barra de título nativa do Windows acima da faixa azul-marinho (diferença conhecida do Conceito A).
- [ ] Caixas padrão do Qt (Sim/Não/Cancelar, diálogos de arquivo): anotar quais aparecem em inglês.
- [ ] Mover a janela principal entre monitores com escalas diferentes: nada se desarranja.
- [ ] Desempenho: abrir e trocar de aba sem atraso perceptível no Predator e na máquina sem GPU
      dedicada.

### 14. Decisão
- [ ] Interface aceita como está (o agente cria a marca `ui-a-aceito`), **ou**
- [ ] Aceita com correções: listar quais itens acima precisam ser corrigidos antes da marca, **ou**
- [ ] Não aceita: o que precisa mudar.
- [ ] Decisões adotadas como recomendação e ainda sem resposta (F11 para o Modelador, pavimento
      padrão = ocorrência mais baixa, fechar a janela 3D devolve à divisão, P/V/L em ids diferentes
      dos de lançamento; D-14 e as demais de `docs/DUVIDAS.md`): confirmar ou corrigir.

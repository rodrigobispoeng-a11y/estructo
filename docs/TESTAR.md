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

## Roteiro de aceite de cada etapa
Cada item `[validação]` de aceite traz aqui o roteiro: o que clicar e o que conferir.

### D.3 — Aceite da interface (Fases A a D, Conceito A com o ADR-0003)

Antes de começar: abrir com `Abrir Estructo.cmd`; a janela do atalho deve dizer que os testes passaram.
As capturas de referência estão em `docs/capturas/` (geradas em Linux, fonte diferente da Segoe UI).

**1. Shell e etapas** (captura `B2`, `D2B-1-2`)
- [ ] A janela abre na etapa **2 Modelo**, abas Estrutura, Referências, Editar, Instalações, Ver.
- [ ] `Ctrl+1` a `Ctrl+9` e `Ctrl+0` (10ª) trocam de etapa; a faixa de etapas (abaixo da barra azul, sem números) marca a etapa atual; o texto da barra azul mostra "Etapa › Aba".
- [ ] A lateral esquerda é o painel **Edifícios**: Obra › Edifícios › Edifício › Espacial, Pilares, Fundações, Pavimentos › pavimento › Vigas, Lajes, Escadas (como no TQS). Ao lado, a coluna **Itens da pasta** mostra os produtos da pasta em seções recolhíveis, com busca, caminho clicável no topo e marca de estado (captura `NAV-1`).
- [ ] Clicar com o mouse numa pasta troca a etapa: Vigas, Lajes, Pilares, Fundações, Escadas vão para 5 Dimensionamento na aba do elemento; Espacial para 4 Análise; edifício e pavimento para 2 Modelo.
- [ ] O centro tem a aba **Início** (não fecha): mostra o item escolhido, só para ver. Clique simples não abre nada; duplo clique na vista ou o botão "Abrir no modelador / Abrir no editor" abre uma aba nova ao lado ("em construção"), e abrir de novo o mesmo item volta à aba existente (captura `D2E-1`).
- [ ] No Início aparecem Itens da pasta e, na barra de estado, Edifício / Pavimento / Item; numa aba de editor aparecem Propriedades, linha de comando, X/Y/Z e capturas. Fechar a aba volta ao Início.
- [ ] Em ≡ Arquivo › Preferências › Geral, "Fundo escuro nas vistas" deixa a vista principal escura.
- [ ] Em todas as etapas a última aba é **Ver**. Painéis, Restaurar layout padrão ficam em Ver › Janelas.
- [ ] **≡ Arquivo** tem Novo projeto, Abrir projeto, Salvar projeto e Preferências.
- [ ] **Processar** (ou `F5`) diz "em construção" no painel Comandos. Nenhuma tela mostra resultado de engenharia.
- [ ] Arraste e feche painéis, feche e reabra o programa: o layout volta. Ver › Restaurar layout padrão desfaz.

**0. Início** (captura `INICIO-1`)
- [ ] Sem projeto aberto, o Início mostra os edifícios recentes em miniaturas; duplo clique abre o projeto com o edifício selecionado.

**1A. Dados do edifício** (capturas `C3`, `EDIF-2`, `EDIF-3`)
- [ ] Projeto › Dados › Novo edifício: primeiro a escolha do template e de Edifício ou Template de edifício; só então os Dados do edifício.
- [ ] Projeto novo (Ctrl+N): ao concluir, abre "Dados do edifício" com o corte esquemático à esquerda e as abas Gerais, Modelo, Pavimentos, Materiais, Cobrimentos e Critérios.
- [ ] Uso só da lista; Norma 2023 + Emenda 2026 ou 2014; Fundação blocos ou sapatas muda o desenho do corte; Modelo IV ou VI.
- [ ] Na aba Pavimentos, selecionar um pavimento hachura em cinza claro as ocorrências dele no corte; as colunas de fck em branco usam o fck do edifício.
- [ ] Cobrimentos mostra a norma por elemento, inclusive em contato com o solo e com a água; substituir exige justificativa.
- [ ] Critérios lista os valores do edifício (cópia do padrão). Salvar como template e Criar com base em template preenchem a janela. Projeto › Dados › Novo edifício cria outro edifício (Ctrl+Z desfaz).
- [ ] Em Ocorrências aparecem os avisos de auditoria (uso, vento).

**2. Projeto** (capturas `C2` a `C8`)
- [ ] Arquivo › Novo projeto: o assistente pede obra, unidades (TQS por padrão: tf, tf·m) e norma **NBR 6118:2023 + Emenda 2026**.
- [ ] Etapa 1 › Projeto: Edifício e Pavimentos (Tipo ×8 encadeia as cotas), Materiais (Eci/Ecs com a origem de cada valor), Seções (prévia e propriedades), Durabilidade e Incêndio.
- [ ] Pendências aparecem em Ocorrências; Ctrl+Z desfaz cada janela aplicada; salvar e abrir de novo devolve tudo.

**3. Critérios** (capturas `C7`, `D2B-4`)
- [ ] Etapa 1 › Critérios › Central de critérios: valor efetivo, padrão, faixa, item da norma, de onde vem.
- [ ] Sobrescreva γc por edifício: o aviso embaixo diz o que é invalidado **e as etapas** (Dimensionamento).
- [ ] Etapa 4 › Estabilidade: o ⚙ no canto do grupo abre a Central só com os critérios daquele grupo. O filtro "Alterados do padrão" mostra só os sobrescritos.

**4. Seleção, aba contextual e barra de opções** (captura `D2B-3`)
- [ ] Selecione um pavimento na árvore: aparece **Modificar | Pavimento** à direita, em verde; limpar a seleção volta à aba anterior.
- [ ] "Pavimento de trabalho" muda o seletor **Pavimento** da barra azul; trocar de etapa mantém pavimento e seleção.
- [ ] Etapa 2 › Viga (ou `V` com o foco na planta): a faixa de opções mostra Seção, DFS (cm), Referência e Carga linear (**tf/m** no perfil TQS). Enter aceita, Esc cancela; ao voltar, os valores aceitos estão lá. Laje sem h recusa o Enter e diz qual campo falta.

**5. Busca** (captura `D2B-5`)
- [ ] `Ctrl+F` e digite "viga": resultados agrupados (Comandos com caminho e atalho, Critérios). Enter executa o primeiro.
- [ ] Digite o nome de um pavimento ou de uma seção: escolher seleciona na árvore. "15.5.3" acha o limite de γz.

**6. Funcionalidades** (captura `D2B-6`)
- [ ] Etapa 1 › Projeto › Funcionalidades: concreto armado travado. Desligue Protensão: a aba Protensão some do Dimensionamento.
- [ ] Busque "cabos": o resultado diz "Protensão desligada: escolha para ativar"; escolher pergunta se liga; Ctrl+Z desliga de novo.
- [ ] Desligue Incêndio: o botão Incêndio some e a Durabilidade deixa de mostrar o TRRF.

**7. Preferências, camadas e cargas** (capturas `D1`, `D2`, `D2C`)
- [ ] Arquivo › Preferências: perfil de unidades, pastas, recuperação automática, atalhos (conflito é recusado).
- [ ] Etapa 1 › Bibliotecas › Camadas CAD: importe os seus `LAYERST.DAT` de formas e de armaduras (59 e 10 regras).
- [ ] Etapa 1 › Bibliotecas › Tabela de cargas: importe o `NBR-6120-2018.DAT`; deve mostrar 22 tabelas, 78 categorias, 534 cargas, valores em tf/m² no perfil TQS e a origem da carga selecionada. Confira alguns valores com a norma (DUVIDAS D-09).

**O que ainda falta em relação ao Conceito A** (entra nas próximas fases, não bloqueia este aceite)
- Vistas reais: planta, 3D sincronizado, indicador XYZ, seleção nas vistas e lançamento por clique (ADR do renderer, G02).
- Inspector com seções recolhíveis e tipo × instância (3.7); hoje mostra só o projeto e os nós da árvore.
- Estados ⚠/✖/✓ por etapa na barra de etapas e o plano do Processar (3.10), que dependem de cálculo e da invalidação por dependência.
- Elementos (vigas, pilares, lajes) e as abas contextuais deles; menu do botão direito; atalhos de duas letras; barra de acesso rápido; linha de comando ligada à busca.
- Perfis de área de trabalho por etapa (3.12); tema escuro; idiomas além do pt-BR.
- Ações e combinações, modelo analítico, resultados, armaduras e pranchas das outras telas do Conceito A.

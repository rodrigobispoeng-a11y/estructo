# Estructo — instruções permanentes para o Claude

Aplicativo desktop (Windows) de modelagem, análise, dimensionamento e detalhamento de edifícios de
concreto armado e protendido. Família EstructoCalc. Autor: Eng. Rodrigo de Almeida Bispo.
Software proprietário de uso interno do escritório (decisão de 22/11/2026; antes, uso comercial desde 07/11/2026,
que substituiu a GPL-3.0). As regras de licença de dependências continuam valendo, para não fechar a porta a uma
venda futura.

Leia sempre, antes de trabalhar:
1. `docs/PLANEJAMENTO.md` — o objetivo, as decisões e os gates. É a fonte da verdade.
2. `docs/ROADMAP.md` — índice da fila de trabalho, um arquivo por frente em `docs/roadmap/` (desde 10/12/2026);
   o primeiro item `[ ]` na ordem dos arquivos é o próximo (`python tools/roadmap.py --proximo`).
3. `docs/progresso/` — diário das iterações, um arquivo por entrada (as últimas 5 por ordem de nome);
   `docs/PROGRESSO.md` é o histórico até 12/11/2026.
4. `docs/duvidas/` (uma dúvida por arquivo, `D-<n>.md`), `docs/DUVIDAS.md` (dúvidas até 12/11/2026) e
   `docs/decisoes/` — dúvidas abertas e decisões de arquitetura (ADR).

## Estado atual

Início do R0. Ordem do Eng. Rodrigo (05/11/2026): **interface primeiro** (Fases A a D do ROADMAP:
shell Conceito A, janelas de entrada de dados e configurações), depois o restante do G00.
Nenhuma tela mostra resultado de engenharia enquanto não houver cálculo validado. Solver, desenho
e 3D só depois dos ADRs correspondentes aprovados.

## Pontos de validação humana (o agente PARA e espera)

Ao chegar num item marcado `[validação]` no ROADMAP, ou ao precisar de uma das decisões abaixo,
o agente prepara o material, registra a entrada em `docs/progresso/` e termina a iteração com a linha
`AGUARDA VALIDAÇÃO: <o que o Eng. Rodrigo precisa decidir>`. Não segue para o próximo item.

- Aprovação de qualquer ADR (`docs/decisoes/`).
- Tolerâncias de comparação com o TQS, antes do primeiro caso comparativo.
- Conferência de cada baseline extraída do TQS.
- Aceite de cada gate.
- Qualquer mudança de oráculo, tolerância, baseline ou critério normativo já aprovado.
- Qualquer dependência nova com licença incompatível com distribuição comercial fechada (GPL, AGPL ou
  licença não comercial); LGPL só com ligação dinâmica e as obrigações registradas.

## Regras de engenharia (invioláveis)

- Normas: NBR 6118:2023 com a emenda de 2026 como padrão do projeto (a 2026 é emenda, não edição nova); perfil NBR 6118:2014 só para validar contra o
  TQS (V22/V23/V25 usam 2014), restrito aos dispositivos que mudaram (PLANEJAMENTO 19.1A).
  NBR 6120, 6123, 8681, 6122:2022, 15200, 7480, 7191, 14931 conforme o tema. Edição fixada por
  projeto. Toda fórmula no código cita a norma (número do item) ou o livro de origem.
- **Nunca** reproduzir texto de norma ABNT no repositório (direito autoral): cite o item e escreva
  a fórmula.
- Nenhum resultado sem teste. Cálculo novo ganha teste com **oráculo independente** (exemplo
  resolvido de livro com autor/edição/página, ou cálculo manual passo a passo no próprio teste).
  **Nunca** ajustar oráculo, tolerância ou baseline para o código passar.
- Norma ambígua ou dado faltando: NÃO inventar. Registrar em `docs/duvidas/D-<n>.md`, seguir com a
  hipótese mais conservadora e marcá-la como tal no código e na memória de cálculo.
- O TQS é a referência absoluta de análise e dimensionamento. Paridade só se declara com caso
  executado e comparado; nunca presumida.
- Arquivos do TQS (decisão do Eng. Rodrigo em 22/11/2026, substitui a proibição de decifrar binários): o texto
  (LDF, LST, DXF, Python oficial da V25) é a fonte principal; arquivos binários do TQS podem ser lidos onde o texto
  não cobre, só para leitura, sempre conferidos contra o texto quando houver, com o formato estudado registrado em
  `docs/inventario/` e testes com arquivos sintéticos. Nunca gravar na pasta do TQS.

## O que nunca vai para este repositório

- Modelos, listagens e saídas do TQS (V22, V23, V25), inclusive o edifício-exemplo do CT-17.
  Ficam no repositório privado `estructo-baselines`.
- Projetos de clientes e o arquivo `LAYERST.DAT` do escritório (até liberação).
- Credenciais e o controle de acesso do site EstructoCalc (`acesso_estructocalc.py` e afins).
- Antes de trazer código de um app da família, varrer chaves, URLs privadas e dados de clientes.

## Pilha técnica (hipótese até os ADRs)

- Windows 11, Python 3.13, PySide6 (LGPL). numpy/scipy. ezdxf, ifcopenshell, reportlab.
- Renderer 3D, motor vetorial 2D, kernel geométrico, solver, DWG e formato de projeto: decididos
  por ADR no gate indicado no PLANEJAMENTO, nunca por conta própria.
- Toda dependência nova: registrar em `requirements.txt`, na tabela de licenças do PROGRESSO e
  conferir compatibilidade com uso comercial fechado.
- Separação: pacote `estructo/` = domínio e cálculo, **sem importar Qt**; `estructo_ui/` = telas.
- Unidades internas decididas no ADR-0001 (G00). Conversões só nas bordas, com teste dimensional.
- Preparo para controle por IA via MCP (PLANEJAMENTO 10.1): toda alteração do modelo passa pelos comandos de domínio
  (diferença, desfazer), nunca direto pela tela; comando novo nasce com nome estável e parâmetros serializáveis.

## Projetos da família (somente leitura)

Origem dos motores a reaproveitar (seção 9 do PLANEJAMENTO): `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\`
(FNSvigas, SapCalc, FundaCalc, CalcPunc, Nokkentved, BlocoCalc, MuroCalc, ProCalc). **Nunca
editar** essas pastas. Não escolher a pasta pelo maior número de versão sem conferir.

## Fluxo de cada iteração (comando `/avancar`)

1. Ler ROADMAP e PROGRESSO; pegar **um** item (o primeiro `[ ]`). Se grande, quebrar em sub-itens.
2. Cálculo novo: escrever o teste com oráculo primeiro; implementar; rodar até passar.
3. Interface: rodar o app, capturar a tela em `docs/capturas/<item>.png`, comparar com
   `design/conceitos/` (Conceito A).
4. Revisor independente (agente `revisor`). Reprovado: corrigir e revisar de novo, quantas vezes for preciso, até aprovar, sem pedir liberação
   (decisão do Eng. Rodrigo em 26/12/2026, que substitui o limite de 3 rodadas).
5. Marcar `[x]` no arquivo da frente em `docs/roadmap/` (nunca editar `docs/ROADMAP.md` à mão: é gerado por
   `python tools/roadmap.py --gerar`), criar a entrada em `docs/progresso/AAAA-MM-DD-HHMM-<item>.md` (data, item, o que mudou,
   pendências; nunca escrever no topo de `PROGRESSO.md`), commit em português,
   uma mudança por commit. **Não fazer push** (o Eng. Rodrigo publica).

## Comandos

- Ambiente: `python -m venv .venv` e `.venv\Scripts\python -m pip install -r requirements.txt`
- Testes: `.venv\Scripts\python -m pytest -q`
- Agente contínuo: `powershell -ExecutionPolicy Bypass -File .\rodar-agente.ps1 -Max 20`

## Não fazer

- Não editar nada fora desta pasta.
- Não marcar item como concluído com teste falhando ou pulado.
- Não seguir adiante depois de um `AGUARDA VALIDAÇÃO`.
- Não apresentar protótipo visual como análise validada nem resultado de outra revisão como atual.

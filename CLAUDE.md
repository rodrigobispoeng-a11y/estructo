# Estructo — instruções permanentes para o Claude

Aplicativo desktop (Windows) de modelagem, análise, dimensionamento e detalhamento de edifícios de
concreto armado e protendido. Família EstructoCalc. Autor: Eng. Rodrigo de Almeida Bispo.
Código aberto, licença GPL-3.0.

Leia sempre, antes de trabalhar:
1. `docs/PLANEJAMENTO.md` — o objetivo, as decisões e os gates. É a fonte da verdade.
2. `docs/ROADMAP.md` — a fila de trabalho; o primeiro item `[ ]` é o próximo.
3. `docs/PROGRESSO.md` — diário das iterações anteriores (o que foi feito, o que falhou).
4. `docs/DUVIDAS.md` e `docs/decisoes/` — dúvidas abertas e decisões de arquitetura (ADR).

## Estado atual

Início do R0. Ordem do Eng. Rodrigo (05/11/2026): **interface primeiro** (Fases A a D do ROADMAP:
shell Conceito A, janelas de entrada de dados e configurações), depois o restante do G00.
Nenhuma tela mostra resultado de engenharia enquanto não houver cálculo validado. Solver, desenho
e 3D só depois dos ADRs correspondentes aprovados.

## Pontos de validação humana (o agente PARA e espera)

Ao chegar num item marcado `[validação]` no ROADMAP, ou ao precisar de uma das decisões abaixo,
o agente prepara o material, registra em `PROGRESSO.md` e termina a iteração com a linha
`AGUARDA VALIDAÇÃO: <o que o Eng. Rodrigo precisa decidir>`. Não segue para o próximo item.

- Aprovação de qualquer ADR (`docs/decisoes/`).
- Tolerâncias de comparação com o TQS, antes do primeiro caso comparativo.
- Conferência de cada baseline extraída do TQS.
- Aceite de cada gate.
- Qualquer mudança de oráculo, tolerância, baseline ou critério normativo já aprovado.
- Qualquer dependência nova com licença incompatível com GPL-3.0.

## Regras de engenharia (invioláveis)

- Normas: NBR 6118:2026 como padrão do projeto; perfil NBR 6118:2014 só para validar contra o
  TQS (V22/V23/V25 usam 2014), restrito aos dispositivos que mudaram (PLANEJAMENTO 19.1A).
  NBR 6120, 6123, 8681, 6122:2022, 15200, 7480, 7191, 14931 conforme o tema. Edição fixada por
  projeto. Toda fórmula no código cita a norma (número do item) ou o livro de origem.
- **Nunca** reproduzir texto de norma ABNT no repositório (direito autoral): cite o item e escreva
  a fórmula.
- Nenhum resultado sem teste. Cálculo novo ganha teste com **oráculo independente** (exemplo
  resolvido de livro com autor/edição/página, ou cálculo manual passo a passo no próprio teste).
  **Nunca** ajustar oráculo, tolerância ou baseline para o código passar.
- Norma ambígua ou dado faltando: NÃO inventar. Registrar em `docs/DUVIDAS.md`, seguir com a
  hipótese mais conservadora e marcá-la como tal no código e na memória de cálculo.
- O TQS é a referência absoluta de análise e dimensionamento. Paridade só se declara com caso
  executado e comparado; nunca presumida.
- Não decifrar arquivos proprietários do TQS: só formatos textuais documentados, DXF, e o Python
  oficial da V25.

## O que nunca vai para este repositório (público)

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
  conferir compatibilidade com GPL-3.0.
- Separação: pacote `estructo/` = domínio e cálculo, **sem importar Qt**; `estructo_ui/` = telas.
- Unidades internas decididas no ADR-0001 (G00). Conversões só nas bordas, com teste dimensional.

## Projetos da família (somente leitura)

Origem dos motores a reaproveitar (seção 9 do PLANEJAMENTO): `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\`
(FNSvigas, SapCalc, FundaCalc, CalcPunc, Nokkentved, BlocoCalc, MuroCalc, ProCalc). **Nunca
editar** essas pastas. Não escolher a pasta pelo maior número de versão sem conferir.

## Fluxo de cada iteração (comando `/avancar`)

1. Ler ROADMAP e PROGRESSO; pegar **um** item (o primeiro `[ ]`). Se grande, quebrar em sub-itens.
2. Cálculo novo: escrever o teste com oráculo primeiro; implementar; rodar até passar.
3. Interface: rodar o app, capturar a tela final em `docs/capturas/<item>.png`, comparar com
   `design/conceitos/` (Conceito A). Pedido do Eng. Rodrigo (05/11/2026): guardar também os
   prints das etapas do trabalho em `docs/capturas/<item>/NN-descricao.png` (01, 02, ... na
   ordem: estado inicial, cada janela ou aba nova, correções da revisão, estado final).
4. Revisor independente (agente `revisor`). Reprovado: até 3 rodadas; depois registrar bloqueio.
5. Marcar `[x]`, anotar em PROGRESSO (data, item, o que mudou, pendências), commit em português,
   uma mudança por commit. Depois do commit, **publicar** o ramo de trabalho com
   `git push -u origin <ramo>` (autorizado pelo Eng. Rodrigo em 05/11/2026). Nunca push direto
   na `main` nem forçado; a integração na `main` continua por PR aceito pelo Eng. Rodrigo.

## Comandos

- Ambiente: `python -m venv .venv` e `.venv\Scripts\python -m pip install -r requirements.txt`
- Testes: `.venv\Scripts\python -m pytest -q`
- Agente contínuo: `powershell -ExecutionPolicy Bypass -File .\rodar-agente.ps1 -Max 20`

## Não fazer

- Não editar nada fora desta pasta.
- Não marcar item como concluído com teste falhando ou pulado.
- Não seguir adiante depois de um `AGUARDA VALIDAÇÃO`.
- Não apresentar protótipo visual como análise validada nem resultado de outra revisão como atual.

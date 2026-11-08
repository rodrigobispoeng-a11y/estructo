# Aceite do G00 — Inventário, protocolo TQS e decisões de base

**08/11/2026 • Item E.10 do ROADMAP • PLANEJAMENTO 16 • Estado: aguarda o Eng. Rodrigo**

O G00 pede (PLANEJAMENTO 16): origens, unidades canônicas (ADR), casos, formato de baseline, hardware
de referência e licenças. Este documento diz o que foi entregue, onde está e o que fica aberto sem
impedir o G01.

## 1. Entregas

| Exigência do G00 | Entrega | Estado |
|---|---|---|
| Origens dos motores | `docs/inventario/` (um arquivo por app) e matriz `docs/inventario/README.md` (E.1, E.2) | Feito. BlocoCalc e ProCalc desconsiderados (08/11) |
| Unidades canônicas | `docs/decisoes/ADR-0001-unidades.md` | Aprovado em 05/11/2026 |
| Toolkit de interface | `docs/decisoes/ADR-0002-toolkit-interface.md` | Aprovado em 05/11/2026 |
| Acesso às ferramentas | `docs/decisoes/ADR-0003-acesso-ferramentas.md` | Aprovado |
| Delta NBR 6118 2014 → 2023 + Emenda 2026 | `docs/normas/delta-6118-2014-2026.md` (E.4) | Validado |
| Protocolo e manifesto de caso | `docs/validacao/PROTOCOLO-TQS.md`, `estructo/validacao/manifesto.py` (E.5) | Feito |
| Mapa de calibração do TQS | `docs/validacao/parametros-calibracao.md` (E.6) | Feito |
| Tolerâncias | `docs/validacao/TOLERANCIAS.md` v1 (E.7) | Aprovado em 08/11/2026 |
| Casos | Roteiros CT-C1 a CT-C5 e CT-01 a CT-04 em `docs/validacao/casos/`; CT-17 = MODELO-PADRÃO-ESTRUCTO (E.8) | Validado em 08/11/2026 |
| Formato de baseline | Manifesto (E.5) e primeiro extrator `estructo/tqs/greana.py` com casas impressas e fator tf→kN (E.9) | Feito |
| Hardware de referência | `tools/sistema.py` e `docs/hardware/README.md` (E.3) | Ferramenta pronta. Falta rodar no Predator |
| Licenças | `docs/inventario/LICENCAS.md` | Feito; revisto para uso comercial fechado (07/11) |
| Interface A–D | Fases A a D, aceite D.3 | Aceita em 08/11/2026 |

## 2. Abertos que não impedem o G01

| Aberto | Depende de | Efeito se ficar aberto |
|---|---|---|
| E.9b extratores do pórtico e da grelha | Processar o MODELO-PADRÃO-ESTRUCTO no TQS V22 | Só a comparação (K.7); o gerador analítico pode avançar |
| Ficha do Predator (`tools/sistema.py`) | Rodar no notebook (E.3: só o Eng. Rodrigo; ele pode autorizar o agente a rodar pela conexão com o computador) | É evidência do G00 (hardware de referência); o ensaio do renderer (I.2) precisa dela |
| F.1 (D-05 a D-08) e F.4 (DXFs) | Respostas e arquivos do Eng. Rodrigo | Só o desenho de armação (G03/G11A) |
| D-16, D-18, D-19 | Conferência no TQS | D-18 entra no gerador de grelha (K.3) como parâmetro marcado |

## 3. Ordem dos próximos gates (para decidir)

O PLANEJAMENTO (D-01, seção 2) previa **R1** antes de R2 e R3: importar esforços do TQS e detalhar
vigas e pilares. Em 08/11/2026 o Eng. Rodrigo pediu para começar pelo **modelador gráfico com 3D e
pela geração da grelha e do pórtico espacial**. A proposta do ROADMAP segue o pedido:

1. **G01** (Fase H): elementos físicos com ID, comandos com diferenças, desfazer e o arquivo de projeto.
2. **G02** (Fase I): ensaio e escolha do renderer 3D, vista 3D do modelo atualizada por diferença.
3. **G05A** (Fase J): modelador de pavimento com planta e 3D simultâneos.
4. **G05** (Fase K): gerador do modelo analítico (pórtico espacial e grelhas), auditável, **sem
   esforços**. Os esforços só aparecem depois do ADR do solver (G04) e da comparação com o TQS.

Isto antecipa R2 e parte de R3 e adia R1 (importação TQS e detalhamento). O G03 (desenho e
armadura) fica depois; o modelador não depende dele se a planta de lançamento usar o `QGraphicsView`
do Qt (ADR-0006).

## 4. O que o Eng. Rodrigo decide

1. Aceitar o G00 com os abertos da seção 2 (tag `g00-aceito`). O PLANEJAMENTO 16 só conclui um gate com
   todas as evidências; aceitar com abertos é uma exceção consciente, em especial a ficha do Predator.
2. Confirmar a ordem G01 → G02 → G05A → G05, adiando R1.
3. Aprovar, corrigir ou recusar os ADRs propostos:
   - ADR-0004, formato do projeto (pacote SQLite);
   - ADR-0005, renderer 3D (ensaio entre VTK e three.js, escolha pelo resultado medido);
   - ADR-0006, geometria do modelador sem kernel B-rep até o G03, e planta em `QGraphicsView`.
4. Aceitar o G05 em duas partes (K.8): gerador e ações agora, vento depois do G04. Também é exceção à
   regra de gate completo.
5. Adiantar a especificação do modelo analítico (K.1) para o G01 (H.4c), como pede o PLANEJAMENTO 16.

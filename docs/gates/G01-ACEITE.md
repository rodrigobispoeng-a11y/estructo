# Aceite do G01 — Domínio, revisões, comandos e persistência

**09/11/2026 • Item H.6 do ROADMAP • PLANEJAMENTO 16 • Estado: ACEITO pelo Eng. Rodrigo em 09/11/2026**

O G01 exige, pelo PLANEJAMENTO 16:
- IDs;
- snapshots;
- diferenças;
- desfazer;
- gravação atômica;
- testes de invalidação.

Este documento diz o que foi entregue, onde está e o que fica aberto. O roteiro para conferir no PC
está em `docs/TESTAR.md`, seção "H.6".

## 1. Entregas

| Exigência | Entrega | Item | Testes |
|---|---|---|---|
| IDs e contrato PhysicalElement | Pilar, viga (eixo e apoios), laje (contorno, furos, rebaixo) e abertura, com ID, revisão e relações por ID; geometria de polígonos | H.1 | `tests/test_elementos_fisicos.py` |
| Comandos e diferenças | Criar, alterar, mover, copiar e apagar devolvem uma diferença (criados, alterados com antes e depois, apagados); histórico atômico, com rollback em qualquer recusa | H.2 | `tests/test_comandos_dominio.py` |
| Desfazer e refazer | No domínio (`Historico`), ligados ao `QUndoStack` da janela | H.2 | idem |
| Pavimento tipo | Exceção por ocorrência, visível e validada em cada ocorrência | H.3 | `tests/test_pavimento_tipo.py` |
| Revisões e snapshots | Revisão por comando confirmado; snapshot congelado com hash (r42 continua r42 com o modelo em r43) | H.4 | `tests/test_revisoes.py` |
| Invalidação | Forma alterada marca o processamento global como obrigatório e as pranchas emitidas como "Atualizar" (PRC-03, PRC-04) | H.4b = G.1 | `tests/test_invalidacao.py` |
| Modelo analítico especificado | `docs/analise/MODELO-ANALITICO.md`, aprovado em 09/11/2026 | H.4c = K.1 | (especificação) |
| Gravação atômica e persistência | Arquivo `.estr` (SQLite, ADR-0004): gravação atômica, arquivo de trabalho incremental, recuperação depois de queda, migração, importação do JSON provisório mantendo os IDs | H.5 | `tests/test_arquivo_projeto.py` |
| Compactar e restaurar | Menu Ferramentas (FER-01) | H.5 = G.15 | idem e `tests/test_menu_ferramentas.py` |

Cada item passou pelo revisor independente: o reprovado foi corrigido e aprovado na rodada seguinte.
A suíte inteira passa.

**Medição no notebook do Eng. Rodrigo (NOTE-RODRIGO, Predator Helios 300), 09/11/2026, passo 6 do roteiro:**
Python 3.13.2 (MSC v.1942, 64 bits), SQLite 3.45.3. Salvar 24 ms, abrir 31 ms, gravar alteração 12 ms (limite do
ADR-0004: 200 ms), salvar trabalho 4 ms, reabrir 14 ms. Suíte completa no Windows: 963 passaram, 1 pulado (D-09).

## 2. O que fica aberto (não impede o G02)

| Aberto | Onde entra |
|---|---|
| A janela ainda não usa o arquivo de trabalho incremental: Salvar reescreve o arquivo inteiro (36 ms no sintético) e a recuperação automática da interface continua em JSON provisório | Com o modelador (G05A), quando a edição contínua pesar |
| Edição pelo painel Propriedades ainda não passa pelos comandos de domínio: não gera revisão nem invalida | Com o modelador (G05A) |
| D-20 (pilar como apoio na planta em que nasce), D-21 (desfazer não volta prancha a "Emitida"), D-22 resolvida | DUVIDAS |
| Pendências técnicas de cada item | PROGRESSO, entradas do H.1 ao H.5 |

## 3. Próximo

Com o aceite, o ROADMAP segue para a Fase I (G02): shell com vistas reais, prova de visualização e o
ensaio do renderer (ADR-0005). A marca sugerida para esta versão é `g01-aceito`.

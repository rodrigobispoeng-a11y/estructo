# Aceite parcial do G05 — Gerador analítico e ações

**13/11/2026 • Item K.8 do ROADMAP • PLANEJAMENTO 16 e tabela de gates • Estado: PREPARADO, ainda não submetido.
Vai ao Eng. Rodrigo junto com o resultado do CT-D4 (K.7c/S.3c).**

O G05 exige, pela tabela de gates: conectividade, offsets, pesos e vento **auditáveis** (critério 7, R3).
Pelo G00-ACEITE, seção 4, item 4, o aceite vem em duas partes: o gerador e as ações agora, e o vento depois do G04.
Isso é exceção consciente à regra de gate completo.

Este documento diz:
- o que foi entregue e onde está;
- o que a comparação com o TQS ainda precisa mostrar;
- o que o Eng. Rodrigo decide.

Nada aqui declara paridade com o TQS: paridade só com caso executado e comparado (CLAUDE.md).

## 1. Entregas

| Exigência | Entrega | Itens | Testes / evidência |
|---|---|---|---|
| Contrato do modelo analítico | `AnalysisSnapshot` (nós, barras, seções, eixos e sinais, offsets, vínculos, molas, diafragma, origem física de cada objeto, hash) | K.1 (H.4c) | `docs/analise/MODELO-ANALITICO.md`, `tests/test_modelo_analitico*.py` |
| Pórtico espacial (Modelo IV) | Pilares e vigas em barras, nós nas interseções, trechos rígidos, flexibilização, seção T (14.6.2.2), diafragma pelas vigas, pilar poligonal, circular, em L e U, canto em L, corpos por edifício, nível auxiliar | K.2, K.2b–K.2e5a, K.9a2 | `tests/test_portico_espacial.py` (44), `tests/test_pilar_circular.py`, `tests/test_corpos_por_edificio.py`, `tests/test_nivel_auxiliar_k9a2.py`, `tests/test_ctd1_portico.py` |
| Grelha do pavimento | Malha das maciças (D-18), G11/G12/G13/G14, folga, barra máxima, inércia T das vigas, nervurada pelas nervuras e capitéis, treliçada unidirecional | K.3, K.3b–K.3d8c1, S.5a1 | `tests/test_grelha_pavimento.py` (34), `test_grelha_*.py`, `tests/test_grelha_nervurada.py`, `tests/test_grelha_trelicada_s5a.py` |
| Conectividade auditável | Checagem sem solver: nó solto, barra sem ligação, grupos desconexos, vínculo redundante, referência quebrada, barra curta, nós sobrepostos, nó rotulado em todas as barras, diafragma contraditório. Com o solver, o mecanismo é recusado e localizado em nó, GL e elemento | K.6, K.2e4 | `tests/test_checagem_analitica.py` (18), `tests/test_mecanismo_k2e4.py` |
| Offsets auditáveis | Offset com vetor, base, ponto físico, nó analítico e motivo. Ponto físico da estação para o leitor das vigas | K.1, K.2, S.4d | `tests/test_portico_espacial.py`, `tests/test_ponto_estacao.py` |
| Pesos e ações auditáveis | Cargas por área e lineares, biblioteca NBR 6120, peso próprio contado uma vez (D-57/D-58), somatórios por caso e por pavimento. Entrega às barras com balanço de resultante e momento; parede sobre laje; escadas; transferência grelha → pórtico | K.4a–K.4d, K.9b, S.3b, S.3e | `tests/test_cargas_k4a.py`, `k4b2`, `k4c`, `k4d`, `tests/test_escada_k9b*.py`, `tests/test_transferencia_s3b.py` |
| Vista e importação | Vista analítica no 3D com o aviso "não comparado com o TQS"; leitor do LDF e Mod-Padrão montado | K.5, K.5c, K.7a, K.7b | `tests/test_vista_analitica.py`, `tests/test_importar_ldf.py`, `tests/test_tqs_ldf.py` |
| Opções do modelo como critérios | Todas as opções de modelo da análise nos critérios, por categoria (regra do Eng. Rodrigo de 13/11/2026) | S.3g, S.5a1 | `tests/test_criterios_por_elemento.py` |

Cada item passou pelo revisor independente. A suíte inteira passa na nuvem e no CI do Predator.

## 2. O que a comparação com o TQS ainda precisa mostrar (antes de submeter)

| Comparação | Estado | Onde |
|---|---|---|
| Grelhas e somatórios do Mod-Padrão contra as FOR000nM | As quatro grelhas resolvem. Cobertura e Caixa d'água ficam perto de 1:1. Fundação e Tipo dão 2 a 3 vezes no TQS (pergunta aberta: o que essas grelhas contêm) | K.7c, S.3c; números só na pasta privada |
| Molas G7/G11/P1 pela regra medida | Hipótese medida no Mod-Padrão e no CT-D1 (D-183, D-186, D-188) | S.3c-1 a S.3f |
| Treliçada, PavPlus, grelha não linear | Hipóteses D-189 e D-190 | CT-D4 (chega em 14/11/2026) |
| VAL-01 e VAL-02 nos CT-C | Esperam as listagens do E.9b | K.7 |

## 3. O que fica aberto (não impede o aceite parcial)

| Aberto | Onde entra |
|---|---|
| Vento (NBR 6123) | Segunda parte do G05, depois do G04 |
| Pilar Perfil pelo catálogo de perfis | K.2e5b (falta o catálogo, D-180) |
| G13 com G14, regras finas de discretização, engaste parcial 0,9 | K.3d5, K.3d6b, K.3d7b (D-97) |
| Trecho maciço da nervurada em 4 nervuras, treliçada bidirecional, PavPlus, peso próprio da treliçada pelo enchimento | K.3d8c2, S.5 |
| Laje com rebaixo fora do plano | K.3d |
| Esforços na vista analítica | K.5b |

## 4. O que o Eng. Rodrigo decide (quando o CT-D4 estiver comparado)

1. Aceitar a primeira parte do G05 (gerador e ações) com os abertos da seção 3. A marca sugerida é `g05-parte1-aceito`.
2. Confirmar como tolerância de aceite as diferenças do Mod-Padrão e do CT-D4 que a comparação mostrar. A tolerância
   é aprovada antes de ver os números (TOLERANCIAS).
3. Confirmar que o vento fica para a segunda parte, depois do G04.

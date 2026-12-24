## 24/12/2026 — PRE.6d: a viga pré-moldada é calculada com a seção real e a capa

**O que mudou**
- A peça I, T, L, calha ou retangular entra no pórtico e na grelha com a área, as inércias e a torção dela, no lugar do retângulo b × h, e com o fck da peça (D-2920). O pilar pré-moldado também usa o fck e o cobrimento da peça.
- A viga solidarizada ganha a capa, com a largura reduzida pela razão dos módulos e por κ = 2 (critério novo `pre_moldados_kapa_capa`). A não solidarizada trabalha só com a peça.
- O peso próprio passa a ser o da peça de verdade, com o dente e a alma engrossada, mais o da capa, sem contar duas vezes o que já está no volume da laje (D-2921).
- Flexão, cortante, torção, armadura mínima, fissuração, flecha, ancoragem, furos, pórtico não linear e incêndio usam a alma, as mesas, a largura de cada face e os dois concretos (D-2922 e D-2923).
- A tarja «SEÇÃO NÃO CALCULADA» do detalhe por viga passa a «DETALHE NÃO EXECUTIVO»: a armadura agora sai da seção real, mas esse detalhe ainda desenha a caixa b × h. O aviso PRE-11 fica só para a peça com capa.
- Em edifício moldado no local nada muda.

**Oráculos** (`tests/test_secao_real_pre6d.py`): à mão. Área, inércia e centroide do I, do T invertido e da calha com e sem capa; largura equivalente de 27,67 cm do exemplo do TQS; peso da peça e da capa, com a laje no
mesmo nível, abaixo e acima; flexão, cortante e momento mínimo refeitos com a seção real; flecha fissurada, abertura de fissura, ancoragem na capa e furo.

**Oráculos que mudaram de dado:** em `tests/test_ligacao_pre6a.py`, o peso da viga passou de 3 para 3,25 kN/m, com a capa de 20 × 5 cm que o exemplo já tinha. Em `tests/test_consolo_global_p12e1c2.py`, o limite superior da reação
supunha a viga apoiada nos eixos; refeito à mão com o apoio no consolo (21,74 kN), porque a reação passou de 20,90 para 21,01 kN com o C40 das peças.

**Prova do moldado no local:** o global completo de três modelos de validação (35, 35 e 27 vigas), antes e depois, com todas as vigas e todas as pranchas idênticas, byte a byte.

**Revisão independente:** a 1ª rodada reprovou. Com a mesa de baixo (I, T invertido, calha), a flecha fissurada saía até 43 % menor que a real e a abertura de fissura, 63 % menor; a ancoragem do negativo dentro da capa usava o concreto da peça; o
pórtico não linear e os furos usavam a largura da caixa como alma; a capa deslocava o furo. Corrigidos, com testes, junto da aba da L sob capa estreita e da armadura mínima com trecho retangular. A 2ª rodada
achou o momento de fissuração antigo nos dois métodos de flecha que não são o padrão (até 27 % a menos de flecha); corrigido com o reparo indicado por ela e com teste, sem nova rodada.

**Pendências**
- PRE.11: a peça sozinha na montagem, a ligação com a capa, a armadura negativa da capa e as flechas por etapa.
- Conferir no EST-PRE-01 a torção da seção composta e o desconto da capa no lugar da laje.
- O carimbo da folha de armação, o quantitativo e o traspasse feito à mão no editor usam o fck do pavimento, não o da peça (já era assim).
- PRE.6c (calculadora do αR) e PRE.6e (articulação ao dividir e unir vigas).

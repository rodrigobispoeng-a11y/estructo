## 11/12/2026 — IU.F49 validação só do que mudou (MS.3)

- Terceira fatia do pedido do Eng. Rodrigo (11/12/2026): modelador sem travamentos nem atrasos. Empilhada no #1443
  (MS.2). Ordem decidida por ele: cortar contas repetidas antes de portar laços (Rust).
- Medido na OBRA-7 (`validar(projeto, False)`, 0,38–0,48 s por comando): consistência da planta 37 % (as seções dos
  pilares refeitas 110 vezes), lajes 23 % (cargas lineares), desenhos 10 %, onde cai cada carga pontual 7 %, RPUs 7 %,
  aberturas par a par e `_pontos_validos` dos contornos de nervurada.
- `modelo/assinaturas.py`: assinatura rasa do objeto (valores dos campos menos `revisao`, cópia rasa das listas), com a
  mesma premissa do `_retrato` do I4 (o `aplicar` grava cópia funda de cada campo alterado), e `MemoPeloValor`, que
  guarda os dois últimos valores de cada lugar (o desfazer acha a conta pronta). A comparação é pelo valor.
- Guardado pelo valor: a conferência de cada viga, laje, abertura e desenho (pelo objeto e caminho); a consistência de
  cada planta (`consistencia_planta.chave_da_planta`: modelo estrutural, campos simples das plantas, elementos da
  planta e os pilares que nascem, passam ou morrem nela com folga de uma planta; todos com nível auxiliar); C-02, C-06 e
  C-08 só pelas vigas, lajes e aberturas (mover pilar não as refaz); cargas pontuais e RPUs por planta; aberturas por
  lajes e aberturas. Dentro de uma validação, as seções da planta saem uma vez. Com ID repetido entre plantas a
  consistência refaz tudo (o nome no texto dependeria da ordem).
- `VALIDACAO_QUE_VALE_GUARDAR_S` 0,10 → 0,03 s: a validação ficou mais rápida que o limite e o retrato (~25 ms) ainda
  sai mais barato que validar de novo.
- Conferido: lista de problemas e marcadores iguais à validação do zero depois de cada comando, em 5 obras (OBRA-7,
  OBRA-1, OBRA-3, duas outras e o edifício-exemplo), ~150 comandos sorteados (mover pilar, viga, carga, RPU,
  abertura, apagar laje, desfazer), e no teste `test_validacao_pelo_valor_ms3.py`.
- OBRA-7: validação 0,48 → 0,07 s (mediana). Na janela (3D aberto): mover pilar 2,6 → 2,1 s, desfazer 1,1 → 0,65 s,
  mover viga 1,35 → 0,82 s, lançar pilar 1,5 → 0,73 s, grip 1,2 → 0,69 s, desfazer da viga 0,87 → 0,35 s.
- Sobra: pilar lançado ou movido refaz a consistência das plantas por onde passa (~0,2 s); 3D (MS.4), marcadores e
  estado do projeto ao desfazer.

## 22/11/2026 — P.15d1: conferência da armadura adotada × calculada (sapatas)

Escolha do Eng. Rodrigo na thread «Editor de armadura»: o primeiro entregável do editor é a conferência da armadura
editada contra a calculada, começando pelas sapatas.

O que mudou:
- `aplicacoes/conferencia_armadura.py` (novo, sem Qt): `exigencias_sapata` lê da análise do SapataCalc a maior área
  requerida (`req`) de cada malha e de cada faixa sob pilar (a que não é parcela da malha única), com a combinação;
  `conferir_sapata`/`conferir_documento` comparam com n·π·ø²/4 dos dados atuais; `avisos_de_detalhes` gera o ARM-01
  (erro) na Central, com o link para a sapata.
- `fundacoes/sapatas/motor.envoltoria` devolve `exigido`; `detalhar._sapatas` grava `doc.aplicacao["exigido"]`
  (grupo de iguais: a maior exigência dos membros); `sapata_desenho.refazer` mantém a exigência ao refazer.
- `avisos.FRENTES_DO_MODELO` ganha a origem `detalhes`; contrato em `docs/interface/CENTRAL-AVISOS.md`.
- Janela da sapata: seção «Conferência com o cálculo» (tabela comum `estructo_ui/janelas/conferencia_armadura.py`),
  faixa de aviso e texto do rodapé; «Gravar no projeto» pede confirmação com as posições abaixo do cálculo.
- Correção encontrada no caminho: o campo s (cm, 3 casas) relido arredondava o espaçamento do processamento
  (14,09375 → 14,094 cm) e qualquer edição de sapata processada era recusada («não cabem na base»); o campo não
  mexido guarda o espaçamento gravado.
- Teste novo `tests/test_conferencia_armadura.py` (oráculo à mão: As,mín 0,0015·120·60 = 10,80 cm², 9 ø12,5 =
  11,04 cm², 8 ø12,5 = 9,82 cm²). Testes de sapatas, Detalhar, Igualar e Central: passaram (só os do item).
- Capturas `docs/capturas/ARM-conf-1-atende.png` e `ARM-conf-2-abaixo.png`.

Pendências: P.15d2 (blocos) e P.15d3 (pilares e vigas); conferência dentro do editor gráfico do documento.

## 24/11/2026 13h30 — T.5N2c: conferência lado a lado da armadura do TQS com a do Estructo

**O que mudou**
- `tqs/conferencia.py` (sem Qt): os detalhes são gerados com a armadura do TQS e numa cópia do edifício sem ela;
  para cada elemento importado (viga, pilar, bloco, planta de lajes por face), o peso de aço por aço e bitola dos
  ferros dos dois lados, sem perdas; os detalhes do mesmo elemento são somados (o pilar que o TQS desenha em duas
  folhas e o Estructo numa). `tqs/trava.elemento_do_detalhe` dá o elemento de qualquer detalhe.
- Ribbon BIM › TQS › «Conferir com o Estructo» abre a tabela (elemento, TQS × Estructo, diferença; bitolas abaixo; total),
  com os processamentos que o global já fez.
- Correção: «Pilares nos cruzamentos de eixos» com as opções do lançamento usava `el` sem importar (erro na hora de
  lançar).

**Testes**: `tests/test_tqs_conferencia.py` (comparação por bitola à mão; B1 sintético com o peso do TQS à mão,
17,55 kg; o comando e a janela).

**Pendências**
- No Mod-Padrão sem o processamento global, pilares e blocos do Estructo saem com a armação de partida; as vigas
  (grelha resolvida) já comparam: V1 TQS 20,7 kg (ø10) × Estructo 48,4 kg (ø16). Lajes do Tipo: TQS 166 kg × Estructo
  18 kg na positiva; investigar a armação de lajes do Estructo nesse pavimento.

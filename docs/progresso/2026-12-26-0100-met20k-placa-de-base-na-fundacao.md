## 26/12/2026 — MET.20k: placa de base com chumbadores ligada à fundação lançada

- A placa de base das ligações do projeto lê a sapata, o bloco ou o tubulão sob o pilar: faces, altura e fck (D-3551). Pilar excêntrico entra com as distâncias reais.
- A barra «Pilar» e o montante de fechamento também ganham placa de base, com os esforços do pórtico no pé.
- O chumbador sugerido cabe na altura da fundação. «Ajustar até passar» não muda a fundação: diz o que teria de crescer.
- Fundação reduzida depois do cálculo deixa a ligação desatualizada, com o motivo.
- Na calculadora, os campos do bloco vêm travados quando há fundação; na avulsa, entram «fora do centro» nas duas direções.
- Sem fundação lançada nada muda, e as ligações já guardadas continuam valendo.

Testes: `tests/test_base_na_fundacao_met20k.py`, com geometria e cone contados à mão.

Capturas: `docs/capturas/MET.20k-*.png`, por `tools/bench/capturar_met20k.py`.

Pendências: placa e chumbadores na prancha da sapata e do bloco; cones de bases vizinhas na mesma fundação.

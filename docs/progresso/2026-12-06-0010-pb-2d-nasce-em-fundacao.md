## 06/12/2026 — PB.2d: pilar nascendo em fundação sem fundação embaixo

Fila da ponte completa e sem perda (T.13). As rodadas PB.2d e PB.2d2 no TQS V26 foram feitas no notebook, em segundo
plano.
- Variantes com uma só sapata, só blocos, só sapatas sem viga etc. paravam no FXEXTME da Fundação.
- Causa: pilares marcados para nascer em fundação sem fundação embaixo, marca herdada da ida completa pelas variantes.
- Com as idas gravadas pelo próprio Estructo (pilares sem fundação vinculados no solo), só a S1 e só os blocos passam.

O que mudou:
- `tools/tqs_ponte/montar_no_tqs.py`: o pilar da planta mais baixa marcado para nascer em fundação, sem sapata ou
  bloco embaixo, vai vinculado no solo, com aviso. Isso protege o pacote antigo ou editado à mão.
- D-1116 confirmada; ROADMAP PB.2d.
- Testes: `tests/test_tqs_ponte_pb2d.py`.

Pendência: as caixas do FCARPIL/PESPLER («Processo não criado» de um EXE auxiliar gravado na pasta de trabalho) são
do TQS e não param o lote; a vigia as fecha.

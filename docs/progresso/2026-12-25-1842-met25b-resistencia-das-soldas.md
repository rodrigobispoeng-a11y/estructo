## 25/12/2026 — MET.25b: resistência, símbolo e IFC das soldas dos conjuntos

- **Resistência:** «Peças e conjuntos», aba «Soldas», verifica cada solda lançada com os esforços do pórtico (NBR 8800:2024, 6.2.5; método elástico vetorial). A
  tabela traz a situação e o aproveitamento; a solda escolhida abre a conta, a combinação e o cordão. A aba já abre verificada quando o pórtico está na memória.
- **Símbolo:** cada marca soldada leva um símbolo AWS A2.4 na folha do conjunto, na vista e no canto com mais espaço; a que se repete leva «TÍP.». As notas
  «SOLDA DE FILETE…» só saem para a peça sem símbolo.
- **IFC:** um `IfcElementAssembly` por conjunto, com a marca da fabricação e as peças dentro dele, sem mudar o lugar de nenhuma.
- **Erro corrigido:** a folha da metálica não saía quando o modelo tinha a macro de placa de base (o corte do chumbador, em mm, era lido como polegada).
- Hipóteses em D-3410 a D-3412; D-3200 atualizada.

Testes: `tests/test_soldas_do_modelo_met25b.py`, com contas à mão. Capturas: `tools/bench/capturar_met25b.py`.

Pendências: MET.25c (verificação no global e na Central de avisos; força da mesa nos enrijecedores).

AGUARDA VALIDAÇÃO: ok visual da aba «Soldas» e dos símbolos nas folhas dos conjuntos.

VALIDADO por Eng. Rodrigo em 25/12/2026: aba «Soldas» e símbolos de solda aprovados; as notas repetidas saem.

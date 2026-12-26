## 16/12/2026 — RR.27 2ª volta do pórtico sem refazer o que não muda

Frente RR (thread «Cortar o tempo do processamento global (4)»).

- O D-2335 (VI.11z11) resolve o pórtico duas vezes quando há pilar que nasce em viga: a 2ª volta refaz a transferência
  com a normal do 1º pórtico. Na OBRA-7 (`tools/bench/portico_voltas.py`, grelhas prontas) a 2ª volta levava 52 s:
  montagem e carga do pórtico ~5 s, hiperestático das grelhas 6 s, giros da laje 9 s (21 resoluções iguais às da 1ª
  volta), pilares em laje 3 s, transferir 19 s, extras 3,5 s.
- Só a carga dos pilares que nascem em viga muda entre as voltas. Agora a 2ª volta parte do pórtico carregado e com o
  hiperestático da 1ª (`pilares_do_modelo._portico_resolvido(carregado=)`, com os avisos até ali) e, dentro de
  `grelha.mesas_guardadas()`, a transferência guarda pelo hash do pórtico e das grelhas o hiperestático e os giros
  (`transferencia._guardado`) e as cargas de cada grelha transferida (caminho `isolar`); `esquecer_grelhas` os solta.
- OBRA-7: 2ª volta 52 → 26 s (as 21 resoluções que ficam são das 5 grelhas que a normal muda); pórtico 7dea8e64… igual.
  Global (nuvem, 3 processos, sem pilares) sobre o #1713: 400 → 360 s; processo do pórtico 119 → 92 s; vigas
  4a67100de594 e documentos 9143ba07197b iguais.
- Testes: `tests/test_rr27_segunda_volta_do_portico.py` (no contexto do global, carga do pórtico, giros e hiperestático
  das grelhas uma vez só; pórtico e avisos iguais aos de fora do contexto) e os do D-2335, RR.23, RR.25 e RR.26.

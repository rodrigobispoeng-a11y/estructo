## 26/12/2026 — MET.29g: raio do canto do recorte da viga no 3D, na prancha e no CNC

- O canto de dentro do recorte sai arredondado no 3D, na prancha e no CNC, com o raio da ligação calculada (D-3263). A regra da sugestão é uma só, em `geometria/canto_do_recorte.py`: 20 mm ou o que couber até a mesa.
- Macro «Chapa simples na alma»: campo «Raio do canto». Vazio, a sugestão; zero, canto vivo; o que não cabe se recusa, com o maior que cabe.
- O recorte típico, montado pelos critérios, leva o mesmo raio sugerido.
- Prancha: cada recorte ganha a chamada com comprimento, altura e raio, que a folha do conjunto não trazia. As marcas de corte e as linhas de interrupção passam a contar como lugar ocupado para as chamadas.
- CNC: o contorno da alma sai com o arco no raio certo, sem o furo de canto vivo.
- `LigacaoMetalica.recortes` tem o raio (m) como sexto item; o projeto gravado antes abre com o canto vivo, até a ligação ser refeita.
- Revisão: a exportação CNC parava com a viga Ue recortada (`_com_arcos` lia além do fim da lista quando o arco cruza o início do contorno); corrigido com teste. Tubo não leva raio.
- Testes em `test_canto_do_recorte_met29g.py`, com medidas à mão: volume que o arco deixa na alma, distância ao centro, contorno do CNC e malha fechada.
- Capturas: `docs/capturas/met29g-*.png` (`tools/bench/capturar_met29g.py`).
- Pendências: no 3D, a barra metálica (fora dos pavimentos) ainda não mostra recorte nenhum; o #2454 traz isso e tem de levar o raio ao juntar. Seguem na fila o nó de treliça com macro no 3D e a viga em U.

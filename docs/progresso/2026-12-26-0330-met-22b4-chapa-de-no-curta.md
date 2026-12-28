## 26/12/2026 — MET.22b4: chapa de nó do contraventamento mais curta e verificada

- **Mais curta:** a diagonal que chega por baixo da viga aponta para o eixo dela. No galpão com tubos, a maior chapa passa de 879 para 594 mm e a do mezanino, de 691 para 472 mm. D-3403.
- **Verificada:** no processamento global, cada chapa típica leva tração e flambagem na seção de Whitmore, rasgamento, solda da barra, seção rasgada do tubo ou parafusos, e a solda nos perfis. D-3404.
- **Central de avisos:** MET-04, erro, para a chapa que não atende. Relatório «Perfis de aço» com o quadro das chapas e a conta na página da barra.
- **Detalhe:** as diagonais de cima e de baixo saem no mesmo «DET.», cada uma com o seu eixo e as suas cotas.
- **Testes:** `tests/test_chapa_de_no_met22b4.py`, com cada resistência conferida à mão.
- **Capturas:** `docs/capturas/met22b4-*.png`, por `tools/bench/capturar_met22b.py` (`tubo`) e `tools/bench/capturar_met22b4.py`.

**Pendências:** a chapa soldada só no banzo, com a solda fora do eixo da barra, é a que esgota primeiro: aumentar o pé dela quando a solda não atender. Alma do perfil que recebe a chapa. MET.22b3.

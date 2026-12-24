## 23/12/2026 — P.12f2: esquema em 3D nas protendidas, na alavanca e na seção oblíqua

- **O que mudou:** as calculadoras de viga e de laje protendidas e a janela da viga alavanca ganham o esquema em 3D cotado no alto dos
  campos; a seção oblíqua, o botão «3D» ao lado da seção (abre na seção, que numera as barras); a viga protendida com cabos, o botão
  «3D» na barra, que troca a área gráfica pela viga inteira em escala, com os apoios e os cabos.
- **Como:** cenas novas em `janelas/cenas_calculadoras.py`; nenhum cálculo muda.
- **Hipóteses do desenho:** a laje mostra a faixa de 1 m com os feixes no espaçamento informado (acima de 80 cm a figura alarga); os pilares
  da viga com cabos saem com a largura da viga, porque o dado não existe; na alavanca, as bases das duas sapatas no mesmo nível, como no
  detalhe. A sapata do P2 trapezoidal, que só vem de arquivo, sai com a altura h inteira.
- **Testes:** `tests/test_esquema_3d_calculadoras_p12f2.py`: cada cota mede o que o texto diz; feixes, cabos e a ordem viga/sapata.
- **Capturas:** `docs/capturas/P.12f2-*.png`.
- **Pendências:** P.12f3, o consolo, com a P.12e1.
